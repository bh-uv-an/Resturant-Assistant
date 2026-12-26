import asyncio

from bson import ObjectId
from pymongo import DESCENDING

from app.core.error import NotFoundError, ValidationFailed
from app.core.security import hash_password
from app.database.connection import get_client, get_platform_db
from app.models.documents import Order, User, utcnow
from app.models.tenant import Tenant
from app.services import tenant_service


async def list_tenants(limit: int, skip: int) -> dict:
    registry = get_platform_db().tenants
    total = await registry.count_documents({})
    cursor = registry.find({}).sort("created_at", DESCENDING).skip(skip).limit(limit)
    tenants = [Tenant.from_mongo(doc) async for doc in cursor]

    async def usage_for(tenant: Tenant) -> dict:
        db = get_client()[tenant.database_name]
        users, orders, tables, menu_items = await asyncio.gather(
            db.users.count_documents({
                "role": "customer", "is_guest": {"$ne": True}, "deleted_at": None,
            }),
            db.orders.count_documents({}),
            db.tables.count_documents({}),
            db.menu_items.count_documents({}),
        )
        return {
            "customers": users,
            "orders": orders,
            "tables": tables,
            "menu_items": menu_items,
        }

    usage = await asyncio.gather(*(usage_for(tenant) for tenant in tenants))
    return {
        "items": [tenant.to_admin(tenant_usage) for tenant, tenant_usage in zip(tenants, usage)],
        "total": total,
        "limit": limit,
        "skip": skip,
    }


async def update_tenant(slug: str, fields: dict) -> Tenant:
    tenant = await tenant_service.get_tenant(slug)
    if not tenant:
        raise NotFoundError("Restaurant not found")
    if not fields:
        raise ValidationFailed("Provide at least one tenant setting to update")
    if "name" in fields:
        fields["name"] = fields["name"].strip()
        if not fields["name"]:
            raise ValidationFailed("Restaurant name is required")
    await get_platform_db().tenants.update_one({"_id": ObjectId(tenant.id)}, {"$set": fields})
    if "name" in fields:
        await get_client()[tenant.database_name].restaurant_settings.update_one(
            {"_id": "main"}, {"$set": {"name": fields["name"]}}, upsert=True)
    return await tenant_service.get_tenant(slug)


async def reset_tenant_admin(slug: str, email: str, name: str, password: str) -> dict:
    tenant = await tenant_service.get_tenant(slug)
    if not tenant:
        raise NotFoundError("Restaurant not found")
    if not name.strip():
        raise ValidationFailed("Hotel admin name is required")

    users = get_client()[tenant.database_name].users
    current_admin = None
    if tenant.primary_admin_email:
        current_admin = await users.find_one({
            "email": tenant.primary_admin_email,
            "role": "admin",
        })
    if not current_admin:
        current_admin = await users.find_one({"role": "admin"})

    email = email.lower().strip()
    existing_email = await users.find_one({"email": email})
    if existing_email and (not current_admin or existing_email["_id"] != current_admin["_id"]):
        raise ValidationFailed("That email already belongs to another account in this hotel")

    password_hash = await hash_password(password)
    if current_admin:
        await users.update_one(
            {"_id": current_admin["_id"]},
            {"$set": {
                "email": email,
                "name": name.strip(),
                "password_hash": password_hash,
                "role": "admin",
                "is_active": True,
                "deleted_at": None,
            }},
        )
    else:
        await users.insert_one(User(
            email=email,
            name=name.strip(),
            password_hash=password_hash,
            role="admin",
        ).to_mongo())

    await get_platform_db().tenants.update_one(
        {"_id": ObjectId(tenant.id)},
        {"$set": {"primary_admin_email": email}},
    )
    return {"email": email, "name": name.strip()}


async def list_tenant_orders(slug: str, limit: int, skip: int) -> dict:
    tenant = await tenant_service.get_tenant(slug)
    if not tenant:
        raise NotFoundError("Restaurant not found")
    orders = get_client()[tenant.database_name].orders
    total = await orders.count_documents({})
    cursor = orders.find({}).sort("created_at", DESCENDING).skip(skip).limit(limit)
    items = [Order.from_mongo(doc).to_api() async for doc in cursor]
    return {"items": items, "total": total, "limit": limit, "skip": skip}


async def list_tenant_customers(slug: str, limit: int, skip: int) -> dict:
    tenant = await tenant_service.get_tenant(slug)
    if not tenant:
        raise NotFoundError("Restaurant not found")
    users = get_client()[tenant.database_name].users
    query = {"role": "customer", "is_guest": {"$ne": True}, "deleted_at": None}
    total = await users.count_documents(query)
    cursor = users.find(query).sort("created_at", DESCENDING).skip(skip).limit(limit)
    items = [User.from_mongo(doc).public() async for doc in cursor]
    return {"items": items, "total": total, "limit": limit, "skip": skip}


async def record_activity(admin_id: str, admin_email: str, action: str,
                          tenant_slug: str | None = None, details: dict | None = None) -> None:
    await get_platform_db().platform_audit_logs.insert_one({
        "admin_id": admin_id,
        "admin_email": admin_email,
        "action": action,
        "tenant_slug": tenant_slug,
        "details": details or {},
        "created_at": utcnow(),
    })


async def list_activity(limit: int) -> list[dict]:
    cursor = get_platform_db().platform_audit_logs.find({}).sort(
        "created_at", DESCENDING).limit(limit)
    return [
        {
            "id": str(row["_id"]),
            "admin_email": row["admin_email"],
            "action": row["action"],
            "tenant_slug": row.get("tenant_slug"),
            "details": row.get("details", {}),
            "created_at": row["created_at"],
        }
        async for row in cursor
    ]
