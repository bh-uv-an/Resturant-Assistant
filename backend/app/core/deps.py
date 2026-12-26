import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.error import ForbiddenError, UnauthorizedError
from app.core.security import ROLE_CUSTOMER, decode_access_token, has_permission
from app.core.tenant_context import current_tenant
from app.models.documents import RestaurantTable, User
from app.repositories import tables as tables_repo
from app.repositories import users as users_repo

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> User:
    if not creds:
        raise UnauthorizedError("Not authenticated")
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Session expired, please sign in again", code="token_expired")
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid token")
    tenant = current_tenant()
    if not tenant or payload.get("tenant_id") != tenant.id:
        raise UnauthorizedError("This session belongs to a different restaurant. Sign in again.")
    if payload.get("guest") is True:
        table = await tables_repo.get(payload.get("table_id", ""))
        if (not table or not table.is_active or
                table.qr_version != payload.get("table_version")):
            raise UnauthorizedError("This table session is no longer active. Scan the table QR code again.")
        return User(
            id=payload["sub"],
            email=f"{payload['sub']}@guest.invalid",
            name="Dine-in Guest",
            password_hash="",
            role=ROLE_CUSTOMER,
            is_guest=True,
            dine_in_table_id=table.id,
            dine_in_table_number=table.table_number,
        )
    user = await users_repo.get_by_id(payload["sub"])
    if not user or not user.is_active or user.deleted_at:
        raise UnauthorizedError("Account not found or disabled")
    return user


def require_permission(permission: str):
    async def dependency(user: User = Depends(get_current_user)) -> User:
        if not has_permission(user.role, permission):
            raise ForbiddenError("You do not have permission to perform this action")
        return user
    return dependency
