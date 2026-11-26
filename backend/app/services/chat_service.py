import json
import logging
import uuid
from typing import AsyncIterator

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from app.agents.orchestrator import FALLBACK, AgentOrchestrator
from app.agents.tool_registry import ToolContext
from app.core.config import settings
from app.core.error import ConflictError, NotFoundError
from app.llm.factory import LLMConfigurationError, get_chat_model
from app.models.documents import ChatMessage, User
from app.repositories import chat as chat_repo

logger = logging.getLogger(__name__)


def sse(event: dict) -> str:
    return f"data: {json.dumps(event, default=str)}\n\n"


def _history(messages: list[ChatMessage]) -> list[BaseMessage]:
    out = []
    for m in messages:
        if m.error or not m.content.strip():
            continue
        content = m.content
        if m.role == "assistant" and m.tool_calls:
            content += "\n(Assistant used: " + ", ".join(t.get("label", "tools") for t in m.tool_calls) + ")"
        out.append(HumanMessage(content=content) if m.role == "user" else AIMessage(content=content))
    return out


async def stream_reply(user: User, text: str, session_id: str | None) -> AsyncIterator[str]:
    if session_id:
        session = await chat_repo.get_session(session_id, user.id)
        if not session:
            raise NotFoundError("Chat session not found")
    else:
        session = await chat_repo.create_session(user.id, text.strip()[:60])
    if not await chat_repo.acquire_lock(session.id):
        raise ConflictError("The assistant is still answering your previous message")
    return _generate(user, text, session.id)


async def _generate(user: User, text: str, session_id: str) -> AsyncIterator[str]:
    reply, blocks, tools, failed, labels = [], [], [], False, {}
    try:
        yield sse({"type": "session", "session_id": session_id})
        history = _history(await chat_repo.recent_messages(session_id, settings.chat_history_limit))
        await chat_repo.add_message(ChatMessage(session_id=session_id, user_id=user.id, role="user", content=text))
        try:
            orchestrator = AgentOrchestrator(
                get_chat_model(), provider=settings.llm_provider, max_steps=settings.agent_max_steps
            )
        except LLMConfigurationError as exc:
            logger.error("LLM not configured: %s", exc)
            failed = True
            msg = "The AI assistant isn't configured yet. Please browse the menu directly for now."
            reply.append(msg)
            yield sse({"type": "error", "message": msg})
            return
        ctx = ToolContext(user=user, session_id=session_id, turn_id=uuid.uuid4().hex, user_message=text)
        async for event in orchestrator.run(ctx, history, text):
            if event["type"] == "tool_start":
                labels[event["id"]] = event["label"]
            elif event["type"] == "token":
                reply.append(event["text"])
            elif event["type"] == "ui":
                blocks.append(event["block"])
            elif event["type"] == "tool_end":
                tools.append({"name": event["name"], "ok": event["ok"], "label": labels.get(event["id"], "Working")})
            elif event["type"] == "error":
                failed = True
                reply.append(event["message"])
            yield sse(event)
    except Exception:
        logger.exception("chat stream failed")
        failed = True
        reply.append(FALLBACK)
        yield sse({"type": "error", "message": FALLBACK})
    finally:
        try:
            await chat_repo.add_message(ChatMessage(session_id=session_id, user_id=user.id, role="assistant",
                                                    content="".join(reply).strip(), ui_blocks=_dedupe(blocks),
                                                    tool_calls=tools, error=failed))
        finally:
            await chat_repo.release_lock(session_id)


def _dedupe(blocks: list[dict]) -> list[dict]:
    """Keep only the latest cart block; keep everything else in order."""
    last_cart = max((i for i, b in enumerate(blocks) if b["type"] == "cart"), default=None)
    return [b for i, b in enumerate(blocks) if b["type"] != "cart" or i == last_cart][-6:]
