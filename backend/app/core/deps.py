import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.error import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token, has_permission
from app.models.documents import User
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
