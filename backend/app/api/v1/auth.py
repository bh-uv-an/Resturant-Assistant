from fastapi import APIRouter, Depends, Request

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.error import ForbiddenError
from app.core.rate_limit import client_identity, rate_limit
from app.models.documents import User
from app.repositories import users as users_repo
from app.schemas.requests import LoginRequest, ProfileUpdate, RegisterRequest
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
auth_limit = Depends(rate_limit("auth", settings.auth_rate_limit_per_minute))


@router.post("/register", status_code=201, dependencies=[auth_limit], summary="Create a customer account")
async def register(body: RegisterRequest):
    return await auth_service.register(body.email, body.password, body.name, body.phone)


@router.post("/login", dependencies=[auth_limit], summary="Sign in and receive a JWT access token")
async def login(body: LoginRequest, request: Request):
    return await auth_service.login(body.email, body.password, client_identity(request))


@router.get("/me", summary="Current user profile")
async def me(user: User = Depends(get_current_user)):
    return user.public()


@router.patch("/me", summary="Update own profile")
async def update_me(body: ProfileUpdate, user: User = Depends(get_current_user)):
    if user.is_guest:
        raise ForbiddenError("Guest sessions do not have customer profiles")
    fields = body.model_dump(exclude_none=True)
    if fields:
        await users_repo.update_profile(user.id, fields)
    return (await users_repo.get_by_id(user.id)).public()
