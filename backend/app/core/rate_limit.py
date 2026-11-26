import time
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Request
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.core.error import RateLimitedError
from app.core.security import decode_access_token
from app.database.connection import get_db


def client_identity(request: Request) -> str:
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        try:
            return f"user:{decode_access_token(auth[7:])['sub']}"
        except jwt.PyJWTError:
            pass
    forwarded = request.headers.get("X-Forwarded-For", "")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
    return f"ip:{ip}"


async def hit(key: str, limit: int, window_seconds: int = 60) -> None:
    """Fixed-window counter stored in MongoDB so limits hold across all instances."""
    bucket = int(time.time() // window_seconds)
    doc_id = f"{key}:{bucket}"
    expires = datetime.now(timezone.utc) + timedelta(seconds=window_seconds * 2)
    db = get_db()
    for _ in range(2):
        try:
            doc = await db.rate_limits.find_one_and_update(
                {"_id": doc_id},
                {"$inc": {"count": 1}, "$setOnInsert": {"expires_at": expires}},
                upsert=True, return_document=ReturnDocument.AFTER)
            break
        except DuplicateKeyError:
            continue
    else:
        return
    if doc["count"] > limit:
        raise RateLimitedError("Too many requests. Please slow down and try again shortly.")


def rate_limit(scope: str, limit: int, window_seconds: int = 60):
    async def dependency(request: Request) -> None:
        await hit(f"{scope}:{client_identity(request)}", limit, window_seconds)
    return dependency
