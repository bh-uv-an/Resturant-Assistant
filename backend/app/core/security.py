import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from anyio import to_thread

from app.core.config import settings

JWT_ALGORITHM = "HS256"

ROLE_CUSTOMER = "customer"
ROLE_STAFF = "staff"
ROLE_ADMIN = "admin"
STAFF_ROLES = {ROLE_STAFF, ROLE_ADMIN}

ROLE_PERMISSIONS: dict[str, set[str]] = {
    ROLE_CUSTOMER: {"menu:read", "cart:write", "orders:own", "chat:use"},
    ROLE_STAFF: {"menu:read", "chat:use", "orders:manage", "menu:availability", "reports:view"},
    ROLE_ADMIN: {"menu:read", "cart:write", "orders:own", "chat:use", "orders:manage",
                 "menu:availability", "menu:manage", "reports:view", "logs:view"},
}


def _hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


async def hash_password(password: str) -> str:
    return await to_thread.run_sync(_hash, password)


async def verify_password(password: str, hashed: str) -> bool:
    return await to_thread.run_sync(_verify, password, hashed)


def create_access_token(user_id: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[JWT_ALGORITHM])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())
