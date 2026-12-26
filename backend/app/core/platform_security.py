from datetime import datetime, timedelta, timezone

import jwt
from bson import ObjectId
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core.error import UnauthorizedError
from app.core.security import JWT_ALGORITHM
from app.database.connection import get_platform_db
from app.models.platform_admin import PlatformAdmin

PLATFORM_TOKEN_TYPE = "platform_access"
PLATFORM_TOKEN_AUDIENCE = "restaurant-platform-admin"
platform_bearer = HTTPBearer(auto_error=False)


def create_platform_access_token(admin_id: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": admin_id,
        "type": PLATFORM_TOKEN_TYPE,
        "aud": PLATFORM_TOKEN_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)


async def get_current_platform_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(platform_bearer),
) -> PlatformAdmin:
    if not credentials:
        raise UnauthorizedError("Platform administrator sign-in required")
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[JWT_ALGORITHM],
            audience=PLATFORM_TOKEN_AUDIENCE,
        )
        if payload.get("type") != PLATFORM_TOKEN_TYPE:
            raise jwt.InvalidTokenError("Invalid platform token type")
        admin_id = ObjectId(payload["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise UnauthorizedError("Invalid platform administrator session")

    admin = PlatformAdmin.from_mongo(
        await get_platform_db().platform_admins.find_one({"_id": admin_id, "is_active": True})
    )
    if not admin:
        raise UnauthorizedError("Platform administrator account is inactive")
    return admin
