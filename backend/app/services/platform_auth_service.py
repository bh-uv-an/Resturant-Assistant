from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.error import UnauthorizedError
from app.core.platform_security import create_platform_access_token
from app.core.security import hash_password, verify_password
from app.database.connection import get_platform_db
from app.models.platform_admin import PlatformAdmin


async def ensure_platform_admin() -> None:
    email = settings.platform_admin_email
    password = settings.platform_admin_password
    if not email and not password:
        return
    if not email or not password:
        raise RuntimeError("Set both PLATFORM_ADMIN_EMAIL and PLATFORM_ADMIN_PASSWORD to bootstrap platform access")

    admins = get_platform_db().platform_admins
    await admins.create_index("email", unique=True, name="platform_admin_email_unique")
    email = email.lower()
    if await admins.find_one({"email": email}):
        return
    if len(password) < 16:
        raise RuntimeError("PLATFORM_ADMIN_PASSWORD must be at least 16 characters")
    admin = PlatformAdmin(
        email=email,
        name="Platform Administrator",
        password_hash=await hash_password(password),
    )
    try:
        await admins.insert_one(admin.model_dump(by_alias=True, exclude={"id"}))
    except DuplicateKeyError:
        return


async def login(email: str, password: str) -> dict:
    admin = PlatformAdmin.from_mongo(
        await get_platform_db().platform_admins.find_one({"email": email.lower().strip()})
    )
    if not admin or not admin.is_active or not await verify_password(password, admin.password_hash):
        raise UnauthorizedError("Invalid platform administrator email or password")
    return {
        "access_token": create_platform_access_token(admin.id),
        "token_type": "bearer",
        "admin": admin.public(),
    }
