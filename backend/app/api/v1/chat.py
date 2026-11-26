from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.core.config import settings
from app.core.deps import require_permission
from app.core.error import NotFoundError
from app.core.rate_limit import rate_limit
from app.models.documents import User
from app.repositories import chat as chat_repo
from app.schemas.requests import ChatRequest
from app.services import chat_service

router = APIRouter(prefix="/chat", tags=["chat"])
chat_user = require_permission("chat:use")


@router.post("/message", summary="Send a message; streams Server-Sent Events",
             dependencies=[Depends(rate_limit("chat", settings.chat_rate_limit_per_minute))],
             response_description="text/event-stream of {type: session|token|tool_start|tool_end|ui|error|done}")
async def message(body: ChatRequest, user: User = Depends(chat_user)):
    stream = await chat_service.stream_reply(user, body.message.strip(), body.session_id)
    return StreamingResponse(stream, media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/sessions", summary="List own chat sessions")
async def sessions(user: User = Depends(chat_user)):
    return [s.to_api(include={"id", "title", "message_count", "last_message_at", "created_at"})
            for s in await chat_repo.list_sessions(user.id)]


@router.get("/sessions/{session_id}", summary="Session with messages")
async def session_detail(session_id: str, user: User = Depends(chat_user)):
    session = await chat_repo.get_session(session_id, user.id)
    if not session:
        raise NotFoundError("Chat session not found")
    messages = await chat_repo.all_messages(session.id)
    return {**session.to_api(include={"id", "title", "message_count", "last_message_at", "created_at"}),
            "messages": [m.to_api(include={"id", "role", "content", "ui_blocks", "tool_calls", "error", "created_at"})
                         for m in messages]}


@router.delete("/sessions/{session_id}", summary="Delete (soft) a chat session")
async def delete_session(session_id: str, user: User = Depends(chat_user)):
    if not await chat_repo.soft_delete_session(session_id, user.id):
        raise NotFoundError("Chat session not found")
    return {"ok": True}
