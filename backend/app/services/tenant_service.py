import re

from cryptography.fernet import Fernet
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.tenant_context import reset_tenant_context, set_tenant_context
from app.database.connection import get_client, get_db, get_platform_db
from app.models.documents import User, utcnow
from app.models.tenant import Tenant
from app.core.security import ROLE_ADMIN, hash_password

SLUG_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def upi_qr_content_type(image: bytes) -> str | None:
    if image.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(image) >= 12 and image[:4] == b"RIFF" and image[8:12] == b"WEBP":
        return "image/webp"
    return None


async def get_tenant(slug: str) -> Tenant | None:
    return Tenant.from_mongo(await get_platform_db().tenants.find_one({"slug": slug}))


async def ensure_default_tenant() -> Tenant:
    db = get_platform_db()
    await db.tenants.create_index("slug", unique=True, name="slug_unique")
    slug = settings.default_tenant_slug
    if not SLUG_PATTERN.fullmatch(slug):
        raise RuntimeError("DEFAULT_TENANT_SLUG must be a lowercase URL-safe slug")
    doc = await db.tenants.find_one({"slug": slug})
    if not doc:
        tenant = Tenant(
            slug=slug, name=settings.restaurant_name, database_name=settings.db_name,
            primary_admin_email=settings.admin_email.lower() if settings.admin_email else None,
            tax_rate_percent=settings.tax_rate_percent, currency=settings.currency)
        try:
            result = await db.tenants.insert_one(tenant.model_dump(by_alias=True, exclude={"id"}))
            tenant.id = str(result.inserted_id)
            return tenant
        except DuplicateKeyError:
            doc = await db.tenants.find_one({"slug": slug})
            if not doc:
                raise

    tenant = Tenant.from_mongo(doc)
    if tenant.database_name != settings.db_name:
        raise RuntimeError("Default tenant database does not match DB_NAME")
    if not tenant.primary_admin_email and settings.admin_email:
        tenant.primary_admin_email = settings.admin_email.lower()
        await db.tenants.update_one(
            {"slug": slug},
            {"$set": {"primary_admin_email": tenant.primary_admin_email}},
        )
    if "tax_rate_percent" not in doc:
        tenant.tax_rate_percent = settings.tax_rate_percent
    if "currency" not in doc:
        tenant.currency = settings.currency
    return tenant


async def create_tenant(slug: str, name: str, admin_email: str) -> Tenant:
    if not SLUG_PATTERN.fullmatch(slug):
        raise ValueError("Slug must contain lowercase letters, digits, or hyphens")
    if not name.strip():
        raise ValueError("Restaurant name is required")
    database_name = f"{settings.db_name}_{slug.replace('-', '_')}"
    if database_name == settings.platform_db_name or len(database_name) > 63:
        raise ValueError("This slug is reserved")
    tenant = Tenant(
        slug=slug, name=name.strip(), database_name=database_name,
        primary_admin_email=admin_email.lower().strip(),
        tax_rate_percent=settings.tax_rate_percent, currency=settings.currency)
    result = await get_platform_db().tenants.insert_one(
        tenant.model_dump(by_alias=True, exclude={"id"}))
    tenant.id = str(result.inserted_id)
    return tenant


async def initialize_tenant(tenant: Tenant, admin_email: str, admin_password: str, admin_name: str) -> None:
    from app.database.migrations import run_migrations
    from app.rag.pipeline import get_rag_pipeline

    token = set_tenant_context(tenant, get_client()[tenant.database_name])
    try:
        await run_migrations()
        db = get_client()[tenant.database_name]
        await db.restaurant_settings.update_one(
            {"_id": "main"}, {"$set": {
                "name": tenant.name,
                "tax_rate_percent": settings.tax_rate_percent,
                "delivery_fee": settings.delivery_fee,
                "free_delivery_threshold": settings.free_delivery_threshold,
                "currency": settings.currency,
            }}, upsert=True)
        admin = User(email=admin_email.lower(), name=admin_name.strip(), role=ROLE_ADMIN,
                     password_hash=await hash_password(admin_password))
        await db.users.update_one(
            {"email": admin.email}, {"$setOnInsert": admin.to_mongo()}, upsert=True)
        await get_rag_pipeline().ingest()
    except Exception:
        await get_platform_db().tenants.delete_one({"_id": tenant.id})
        raise
    finally:
        reset_tenant_context(token)


async def update_tenant_settings(tenant: Tenant, fields: dict) -> dict:
    if not fields:
        raise ValueError("Provide at least one setting to update")
    if "name" in fields:
        fields["name"] = fields["name"].strip()
        if not fields["name"]:
            raise ValueError("Restaurant name is required")
    if "name" in fields:
        result = await get_platform_db().tenants.update_one(
            {"_id": tenant.id, "is_active": True}, {"$set": {"name": fields["name"]}})
        if result.matched_count != 1:
            raise ValueError("Restaurant tenant is no longer active")
        tenant.name = fields["name"]
    registry_fields = {key: value for key, value in fields.items()
                       if key in {"tax_rate_percent", "currency"}}
    if registry_fields:
        await get_platform_db().tenants.update_one(
            {"_id": tenant.id, "is_active": True}, {"$set": registry_fields})
        for key, value in registry_fields.items():
            setattr(tenant, key, value)
    await get_client()[tenant.database_name].restaurant_settings.update_one(
        {"_id": "main"}, {"$set": fields}, upsert=True)
    return fields


async def set_upi_qr(tenant: Tenant, image: bytes, content_type: str) -> None:
    await get_client()[tenant.database_name].payment_qrs.replace_one(
        {"_id": "upi"},
        {"_id": "upi", "image": image, "content_type": content_type, "updated_at": utcnow()},
        upsert=True,
    )


async def get_upi_qr() -> dict | None:
    return await get_db().payment_qrs.find_one({"_id": "upi"})


async def has_upi_qr() -> bool:
    return await get_db().payment_qrs.find_one({"_id": "upi"}, {"_id": 1}) is not None


async def delete_upi_qr(tenant: Tenant) -> None:
    await get_client()[tenant.database_name].payment_qrs.delete_one({"_id": "upi"})


def _fernet() -> Fernet:
    if not settings.tenant_secrets_key:
        raise RuntimeError("TENANT_SECRETS_KEY is not configured")
    try:
        return Fernet(settings.tenant_secrets_key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise RuntimeError("TENANT_SECRETS_KEY must be a valid Fernet key") from exc


async def set_razorpay_credentials(tenant: Tenant, key_id: str, key_secret: str,
                                   webhook_secret: str) -> None:
    if not tenant.id:
        raise RuntimeError("Tenant identity is missing")
    cipher = _fernet()
    encrypted_key_secret = cipher.encrypt(key_secret.encode()).decode()
    encrypted_webhook_secret = cipher.encrypt(webhook_secret.encode()).decode()
    await get_platform_db().tenants.update_one(
        {"_id": tenant.id, "is_active": True},
        {"$set": {
            "razorpay_key_id": key_id.strip(),
            "razorpay_key_secret_encrypted": encrypted_key_secret,
            "razorpay_webhook_secret_encrypted": encrypted_webhook_secret,
        }})
    tenant.razorpay_key_id = key_id.strip()
    tenant.razorpay_key_secret_encrypted = encrypted_key_secret
    tenant.razorpay_webhook_secret_encrypted = encrypted_webhook_secret


def razorpay_credentials(tenant: Tenant, webhook: bool = False) -> tuple[str, str]:
    if not tenant.razorpay_key_id or not tenant.razorpay_key_secret_encrypted:
        if tenant.slug == settings.default_tenant_slug and settings.razorpay_key_id:
            secret = settings.razorpay_webhook_secret if webhook else settings.razorpay_key_secret
            if secret:
                return settings.razorpay_key_id, secret
        raise RuntimeError("This restaurant has not configured Razorpay")
    cipher = _fernet()
    encrypted_secret = tenant.razorpay_webhook_secret_encrypted if webhook else tenant.razorpay_key_secret_encrypted
    if not encrypted_secret:
        raise RuntimeError("Razorpay webhook credentials are not configured")
    return tenant.razorpay_key_id, cipher.decrypt(encrypted_secret.encode()).decode()
