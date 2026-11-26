"""LangGraph-based agent loop with LangChain tools and streamed UI events."""
import logging
import uuid
from typing import Annotated, AsyncIterator, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.config import get_stream_writer
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages
from pydantic import ValidationError

import app.agents.tools  # noqa: F401  (registers tools)
from app.agents.prompts import system_prompt
from app.agents.tool_registry import ToolContext, ToolRegistry, registry
from app.llm.factory import LLMConfigurationError

logger = logging.getLogger(__name__)
FALLBACK = "I couldn't complete that just now. You can browse the menu directly, or try asking again in a moment."
QUOTA_MESSAGE = ("The AI waiter has reached its usage limit for now. You can still browse the menu, "
                 "use the cart and place orders directly.")
EMPTY_RESPONSE = "Sorry, I didn't catch that. Could you rephrase?"


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    steps: int


def _text_from_content(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    return ""


def _is_quota_error(exc: Exception) -> bool:
    status_code = getattr(exc, "status_code", None)
    error_code = str(getattr(exc, "code", "")).lower()
    message = str(exc).lower()
    return status_code == 429 or any(term in error_code or term in message for term in (
        "quota", "rate limit", "resource_exhausted", "too many requests"
    ))


class AgentOrchestrator:
    def __init__(self, llm: BaseChatModel, provider: str, tools: ToolRegistry = registry, max_steps: int = 6):
        self.llm = llm
        self.provider = provider
        self.tools = tools
        self.max_steps = max_steps

    async def run(
        self, ctx: ToolContext, history: list[BaseMessage], user_text: str
    ) -> AsyncIterator[dict]:
        ctx.provider = self.provider
        if self.max_steps <= 0:
            yield {"type": "token", "text": FALLBACK}
            yield {"type": "done"}
            return

        try:
            langchain_tools = self.tools.langchain_tools(ctx)
            tools_by_name = {tool.name: tool for tool in langchain_tools}
            model = self.llm.bind_tools(langchain_tools)
            prompt = SystemMessage(content=system_prompt(ctx.user.name, ctx.user.role))

            async def call_model(state: AgentState) -> dict:
                writer = get_stream_writer()
                response: AIMessageChunk | None = None
                async for chunk in model.astream([prompt, *state["messages"]]):
                    text = _text_from_content(chunk.content)
                    if text:
                        writer({"type": "token", "text": text})
                    response = chunk if response is None else response + chunk

                if response is None:
                    response = AIMessageChunk(content="")
                message = AIMessage(content=response.content, tool_calls=response.tool_calls)
                if not message.tool_calls and not _text_from_content(message.content):
                    writer({"type": "token", "text": EMPTY_RESPONSE})
                return {"messages": [message], "steps": state["steps"] + 1}

            async def execute_tools(state: AgentState) -> dict:
                writer = get_stream_writer()
                assistant_message = state["messages"][-1]
                tool_messages = []
                for call in assistant_message.tool_calls:
                    name = call["name"]
                    call_id = call.get("id") or uuid.uuid4().hex
                    spec = self.tools.get(name)
                    writer({
                        "type": "tool_start",
                        "id": call_id,
                        "name": name,
                        "label": spec.label if spec else "Working",
                    })

                    langchain_tool = tools_by_name.get(name)
                    if langchain_tool:
                        raw_args = call.get("args") or {}
                        try:
                            tool_message = await langchain_tool.ainvoke({
                                "name": name,
                                "args": raw_args,
                                "id": call_id,
                                "type": "tool_call",
                            })
                        except ValidationError:
                            result = await self.tools.execute(name, raw_args, ctx)
                            tool_message = ToolMessage(
                                content=result.for_llm(),
                                tool_call_id=call_id,
                                name=name,
                                artifact={"ok": result.ok, "ui": result.ui, "error": result.error},
                            )
                    else:
                        result = await self.tools.execute(name, call.get("args") or {}, ctx)
                        tool_message = ToolMessage(
                            content=result.for_llm(),
                            tool_call_id=call_id,
                            name=name,
                            artifact={"ok": result.ok, "ui": result.ui, "error": result.error},
                        )

                    artifact = tool_message.artifact if isinstance(tool_message.artifact, dict) else {}
                    ok = bool(artifact.get("ok", True))
                    writer({
                        "type": "tool_end",
                        "id": call_id,
                        "name": name,
                        "ok": ok,
                        "error": artifact.get("error"),
                    })
                    for block in artifact.get("ui", []):
                        writer({"type": "ui", "block": block})
                    tool_messages.append(tool_message)
                return {"messages": tool_messages}

            async def finish_after_limit(_state: AgentState) -> dict:
                get_stream_writer()({"type": "token", "text": (
                    "\n\nI've gathered what I could. Is there anything specific you'd like next?"
                )})
                return {}

            def after_model(state: AgentState) -> str:
                return "tools" if state["messages"][-1].tool_calls else END

            def after_tools(state: AgentState) -> str:
                return "limit" if state["steps"] >= self.max_steps else "agent"

            graph_builder = StateGraph(AgentState)
            graph_builder.add_node("agent", call_model)
            graph_builder.add_node("tools", execute_tools)
            graph_builder.add_node("limit", finish_after_limit)
            graph_builder.set_entry_point("agent")
            graph_builder.add_conditional_edges("agent", after_model, {"tools": "tools", END: END})
            graph_builder.add_conditional_edges("tools", after_tools, {"agent": "agent", "limit": "limit"})
            graph_builder.add_edge("limit", END)
            graph = graph_builder.compile()

            async for event in graph.astream(
                {"messages": [*history, HumanMessage(content=user_text)], "steps": 0},
                stream_mode="custom",
                config={"recursion_limit": self.max_steps * 2 + 5},
            ):
                yield event
        except LLMConfigurationError as exc:
            logger.error("LangChain model configuration failed: %s", exc)
            yield {"type": "error", "message": FALLBACK}
            return
        except Exception as exc:
            logger.exception("LangGraph agent failed: %s", exc)
            yield {"type": "error", "message": QUOTA_MESSAGE if _is_quota_error(exc) else FALLBACK}
            return
        yield {"type": "done"}
