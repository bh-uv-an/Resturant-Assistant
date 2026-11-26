from datetime import timedelta

from pymongo.errors import DuplicateKeyError

from app.core.error import ConflictError, RateLimitedError, UnauthorizedError
from app.core.security import ROLE_CUSTOMER, create_access_token, hash_password, verify_password
from app.database.connection import get_db
from app.models.documents import User, utcnow
from app.repositories import logs as logs_repo
from app.repositories import users as users_repo

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def _auth_payload(user: User) -> dict:
    return {"access_token": create_access_token(user.id, user.role), "token_type": "bearer", "user": user.public()}


async def register(email: str, password: str, name: str, phone: str | None = None) -> dict:
    email = email.lower().strip()
    if await users_repo.get_by_email(email):
        raise ConflictError("An account with this email already exists")
    user = User(email=email, name=name.strip(), phone=phone, role=ROLE_CUSTOMER,
                password_hash=await hash_password(password))
    try:
        user = await users_repo.create(user)
    except DuplicateKeyError:
        raise ConflictError("An account with this email already exists")
    await logs_repo.add_audit(user.id, user.role, "user.register", "user", user.id)
    return _auth_payload(user)


async def login(email: str, password: str, ip: str) -> dict:
    email = email.lower().strip()
    identifier = f"{ip}:{email}"
    attempts = get_db().login_attempts
    record = await attempts.find_one({"_id": identifier})
    if record and record.get("count", 0) >= MAX_FAILED_ATTEMPTS and record.get("locked_until") and record["locked_until"] > utcnow():
        raise RateLimitedError("Too many failed attempts. Try again in 15 minutes.")
    user = await users_repo.get_by_email(email)
    if not user or not user.is_active or user.deleted_at or not await verify_password(password, user.password_hash):
        expires = utcnow() + timedelta(minutes=LOCKOUT_MINUTES)
        await attempts.update_one({"_id": identifier},
                                  {"$inc": {"count": 1}, "$set": {"locked_until": expires, "expires_at": expires}},
                                  upsert=True)
        raise UnauthorizedError("Invalid email or password")
    await attempts.delete_one({"_id": identifier})
    await logs_repo.add_audit(user.id, user.role, "user.login", "user", user.id)
    return _auth_payload(user)
