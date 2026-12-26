import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from anyio import to_thread

from app.core.config import settings
from app.core.tenant_context import current_tenant

JWT_ALGORITHM = "HS256"

ROLE_CUSTOMER = "customer"
ROLE_STAFF = "staff"
ROLE_ADMIN = "admin"
STAFF_ROLES = {ROLE_STAFF, ROLE_ADMIN}

ROLE_PERMISSIONS: dict[str, set[str]] = {
    ROLE_CUSTOMER: {"menu:read", "cart:write", "orders:own", "chat:use"},
    ROLE_STAFF: {"menu:read", "chat:use", "orders:manage", "menu:availability", "reports:view"},
    ROLE_ADMIN: {"menu:read", "cart:write", "orders:own", "chat:use", "orders:manage",
                     "menu:availability", "menu:manage", "reports:view", "logs:view", "tables:manage",
                     "tenant:manage"},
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
    tenant = current_tenant()
    if tenant:
        payload["tenant_id"] = tenant.id
    return jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def create_guest_access_token(guest_id: str, table_id: str, table_version: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": guest_id,
        "role": ROLE_CUSTOMER,
        "type": "access",
        "guest": True,
        "table_id": table_id,
        "table_version": table_version,
        "iat": now,
        "exp": now + timedelta(hours=6),
        "jti": uuid.uuid4().hex,
    }
    tenant = current_tenant()
    if tenant:
        payload["tenant_id"] = tenant.id
    return jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[JWT_ALGORITHM])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())
