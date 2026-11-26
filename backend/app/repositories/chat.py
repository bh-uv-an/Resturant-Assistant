from datetime import datetime, timedelta

from pymongo import ReturnDocument

from app.database.connection import get_db
from app.models.documents import ChatMessage, ChatSession, PendingConfirmation, utcnow
from app.repositories.base import oid


async def create_session(user_id: str, title: str) -> ChatSession:
    session = ChatSession(user_id=user_id, title=title[:80] or "New conversation")
    res = await get_db().chat_sessions.insert_one(session.to_mongo())
    session.id = str(res.inserted_id)
    return session


async def get_session(session_id: str, user_id: str) -> ChatSession | None:
    _id = oid(session_id)
    if not _id:
        return None
    return ChatSession.from_mongo(await get_db().chat_sessions.find_one(
        {"_id": _id, "user_id": user_id, "deleted_at": None}))


async def list_sessions(user_id: str, limit: int = 30) -> list[ChatSession]:
    docs = await get_db().chat_sessions.find({"user_id": user_id, "deleted_at": None}) \
        .sort("last_message_at", -1).to_list(limit)
    return [ChatSession.from_mongo(d) for d in docs]


async def soft_delete_session(session_id: str, user_id: str) -> bool:
    res = await get_db().chat_sessions.update_one({"_id": oid(session_id), "user_id": user_id},
                                                  {"$set": {"deleted_at": utcnow()}})
    return res.modified_count == 1


async def acquire_lock(session_id: str, seconds: int = 120) -> bool:
    now = utcnow()
    doc = await get_db().chat_sessions.find_one_and_update(
        {"_id": oid(session_id), "$or": [{"locked_until": None}, {"locked_until": {"$lt": now}}]},
        {"$set": {"locked_until": now + timedelta(seconds=seconds)}}, return_document=ReturnDocument.AFTER)
    return doc is not None


async def release_lock(session_id: str) -> None:
    await get_db().chat_sessions.update_one({"_id": oid(session_id)}, {"$set": {"locked_until": None}})


async def set_pending_confirmation(session_id: str, pending: PendingConfirmation | None) -> None:
    await get_db().chat_sessions.update_one(
        {"_id": oid(session_id)}, {"$set": {"pending_confirmation": pending.model_dump() if pending else None}})


async def find_pending_by_token(user_id: str, token: str) -> dict | None:
    doc = await get_db().chat_sessions.find_one({"user_id": user_id, "pending_confirmation.token": token},
                                                {"pending_confirmation": 1})
    return doc["pending_confirmation"] if doc else None


async def clear_pending_by_token(user_id: str, token: str) -> None:
    await get_db().chat_sessions.update_many({"user_id": user_id, "pending_confirmation.token": token},
                                             {"$set": {"pending_confirmation": None}})


async def add_message(message: ChatMessage) -> ChatMessage:
    db = get_db()
    res = await db.chat_messages.insert_one(message.to_mongo())
    message.id = str(res.inserted_id)
    await db.chat_sessions.update_one({"_id": oid(message.session_id)},
                                      {"$inc": {"message_count": 1},
                                       "$set": {"last_message_at": message.created_at, "updated_at": utcnow()}})
    return message


async def recent_messages(session_id: str, limit: int) -> list[ChatMessage]:
    docs = await get_db().chat_messages.find({"session_id": session_id}).sort("created_at", -1).to_list(limit)
    return [ChatMessage.from_mongo(d) for d in reversed(docs)]


async def all_messages(session_id: str, limit: int = 200) -> list[ChatMessage]:
    docs = await get_db().chat_messages.find({"session_id": session_id}).sort("created_at", 1).to_list(limit)
    return [ChatMessage.from_mongo(d) for d in docs]


def older_than(dt: datetime) -> dict:
    return {"created_at": {"$lt": dt}}
