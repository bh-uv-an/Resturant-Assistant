"""Versioned, idempotent schema migrations (MongoDB equivalent of Alembic revisions)."""
import logging

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.security import ROLE_ADMIN, ROLE_PERMISSIONS, hash_password
from app.database import seed_data
from app.database.connection import get_db
from app.models.documents import Category, Coupon, MenuItem, Role, User, utcnow

logger = logging.getLogger(__name__)

INDEXES: dict[str, list[IndexModel]] = {
    "users": [IndexModel([("email", ASCENDING)], unique=True, name="email_unique"),
              IndexModel([("role", ASCENDING)], name="role")],
    "roles": [IndexModel([("name", ASCENDING)], unique=True, name="name_unique")],
    "tables": [IndexModel([("table_number", ASCENDING)], unique=True, name="table_number_unique")],
    "categories": [IndexModel([("slug", ASCENDING)], unique=True, name="slug_unique"),
                   IndexModel([("sort_order", ASCENDING)], name="sort")],
    "menu_items": [IndexModel([("slug", ASCENDING)], unique=True, name="slug_unique"),
                   IndexModel([("category_id", ASCENDING), ("is_available", ASCENDING)], name="category_avail"),
                   IndexModel([("price", ASCENDING)], name="price"),
                   IndexModel([("deleted_at", ASCENDING)], name="deleted")],
    "carts": [IndexModel([("user_id", ASCENDING)], unique=True, name="user_unique")],
    "orders": [IndexModel([("order_number", ASCENDING)], unique=True, name="order_number_unique"),
               IndexModel([("user_id", ASCENDING), ("idempotency_key", ASCENDING)], unique=True, name="idempotency_unique"),
               IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_created"),
               IndexModel([("status", ASCENDING), ("created_at", DESCENDING)], name="status_created"),
               IndexModel([("created_at", DESCENDING)], name="created")],
    "payments": [IndexModel([("order_id", ASCENDING)], unique=True, name="order_unique"),
                 IndexModel([("gateway_order_id", ASCENDING)], unique=True, sparse=True,
                            name="gateway_order_unique")],
    "coupons": [IndexModel([("code", ASCENDING)], unique=True, name="code_unique")],
    "chat_sessions": [IndexModel([("user_id", ASCENDING), ("last_message_at", DESCENDING)], name="user_recent")],
    "chat_messages": [IndexModel([("session_id", ASCENDING), ("created_at", ASCENDING)], name="session_created")],
    "tool_execution_logs": [IndexModel([("created_at", DESCENDING)], name="created"),
                            IndexModel([("tool_name", ASCENDING), ("status", ASCENDING)], name="tool_status")],
    "audit_logs": [IndexModel([("created_at", DESCENDING)], name="created")],
    "rate_limits": [IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")],
    "login_attempts": [IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl")],
    "rag_chunks": [IndexModel([("doc_id", ASCENDING)], name="doc")],
}


async def ensure_indexes() -> None:
    db = get_db()
    for coll, models in INDEXES.items():
        for model in models:
            try:
                await db[coll].create_indexes([model])
            except Exception as exc:
                logger.error("index %s.%s failed: %s", coll, model.document["name"], exc)


async def _seed_roles() -> None:
    for name, desc in seed_data.ROLES:
        role = Role(name=name, description=desc, permissions=sorted(ROLE_PERMISSIONS[name]))
        await get_db().roles.update_one({"name": name}, {"$setOnInsert": role.to_mongo()}, upsert=True)


async def _seed_menu() -> None:
    db = get_db()
    cat_ids = {}
    for name, slug, desc, order in seed_data.CATEGORIES:
        cat = Category(name=name, slug=slug, description=desc, sort_order=order)
        await db.categories.update_one({"slug": slug}, {"$setOnInsert": cat.to_mongo()}, upsert=True)
        cat_ids[slug] = str((await db.categories.find_one({"slug": slug}))["_id"])
    for raw in seed_data.MENU_ITEMS:
        data = dict(raw)
        data["category_id"] = cat_ids[data.pop("category")]
        item = MenuItem(**data)
        await db.menu_items.update_one({"slug": item.slug}, {"$setOnInsert": item.to_mongo()}, upsert=True)
    for raw in seed_data.COUPONS:
        coupon = Coupon(**raw)
        await db.coupons.update_one({"code": coupon.code}, {"$setOnInsert": coupon.to_mongo()}, upsert=True)
    await db.restaurant_settings.update_one({"_id": "main"}, {"$setOnInsert": seed_data.RESTAURANT_SETTINGS}, upsert=True)


MIGRATIONS = [
    (1, "create_indexes", ensure_indexes),
    (2, "seed_roles", _seed_roles),
    (3, "seed_sample_menu", _seed_menu),
    (4, "table_indexes", ensure_indexes),
]


async def run_migrations() -> None:
    db = get_db()
    await ensure_indexes()
    for version, name, fn in MIGRATIONS:
        try:
            await db.schema_migrations.insert_one({"_id": version, "name": name, "status": "applying", "at": utcnow()})
        except DuplicateKeyError:
            existing = await db.schema_migrations.find_one({"_id": version})
            if existing and existing.get("status") == "applied":
                continue
        await fn()
        await db.schema_migrations.update_one({"_id": version}, {"$set": {"status": "applied", "at": utcnow()}})
        logger.info("migration %s (%s) applied", version, name)


async def seed_admin() -> None:
    if not settings.admin_email or not settings.admin_password:
        return
    email = settings.admin_email.lower()
    if await get_db().users.find_one({"email": email}):
        return
    user = User(email=email, name="Restaurant Admin", role=ROLE_ADMIN,
                password_hash=await hash_password(settings.admin_password))
    try:
        await get_db().users.insert_one(user.to_mongo())
    except DuplicateKeyError:
        pass
