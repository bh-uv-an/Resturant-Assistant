from fastapi import APIRouter, Depends, Query
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.error import AppError, ValidationFailed
from app.core.platform_security import get_current_platform_admin
from app.core.rate_limit import rate_limit
from app.models.platform_admin import PlatformAdmin
from app.schemas.requests import (
    PlatformLoginRequest,
    PlatformTenantUpdate,
    TenantAdminReset,
    TenantCreate,
)
from app.services import platform_auth_service, platform_service, tenant_service

router = APIRouter(prefix="/platform", tags=["platform administration"])
platform_auth_limit = Depends(rate_limit("platform_auth", settings.auth_rate_limit_per_minute))
require_platform_admin = Depends(get_current_platform_admin)


@router.post("/auth/login", dependencies=[platform_auth_limit])
async def login(body: PlatformLoginRequest):
    return await platform_auth_service.login(str(body.email), body.password)


@router.get("/auth/me")
async def current_admin(admin: PlatformAdmin = require_platform_admin):
    return admin.public()


@router.get("/tenants")
async def list_tenants(
    limit: int = Query(100, ge=1, le=100),
    skip: int = Query(0, ge=0),
    _: PlatformAdmin = require_platform_admin,
):
    return await platform_service.list_tenants(limit, skip)


@router.post("/tenants", status_code=201)
async def create_tenant(
    body: TenantCreate,
    admin: PlatformAdmin = require_platform_admin,
):
    try:
        tenant = await tenant_service.create_tenant(body.slug.lower(), body.name, str(body.admin_email))
    except ValueError as exc:
        raise ValidationFailed(str(exc)) from exc
    except DuplicateKeyError as exc:
        raise AppError("A hotel with that slug already exists", status_code=409, code="tenant_exists") from exc

    await tenant_service.initialize_tenant(
        tenant, str(body.admin_email), body.admin_password, body.admin_name)
    await platform_service.record_activity(
        admin.id, admin.email, "tenant.created", tenant.slug,
        {"name": tenant.name, "admin_email": str(body.admin_email)},
    )
    return tenant.to_admin()


@router.patch("/tenants/{slug}")
async def update_tenant(
    slug: str,
    body: PlatformTenantUpdate,
    admin: PlatformAdmin = require_platform_admin,
):
    fields = body.model_dump(exclude_unset=True)
    tenant = await platform_service.update_tenant(slug, fields)
    await platform_service.record_activity(
        admin.id, admin.email, "tenant.updated", slug, fields)
    return tenant.to_admin()


@router.patch("/tenants/{slug}/admin-account")
async def reset_tenant_admin(
    slug: str,
    body: TenantAdminReset,
    admin: PlatformAdmin = require_platform_admin,
):
    result = await platform_service.reset_tenant_admin(
        slug, str(body.email), body.name, body.password)
    await platform_service.record_activity(
        admin.id, admin.email, "tenant.admin_reset", slug, {"email": result["email"]})
    return result


@router.get("/tenants/{slug}/orders")
async def tenant_orders(
    slug: str,
    limit: int = Query(50, ge=1, le=100),
    skip: int = Query(0, ge=0),
    admin: PlatformAdmin = require_platform_admin,
):
    result = await platform_service.list_tenant_orders(slug, limit, skip)
    await platform_service.record_activity(
        admin.id, admin.email, "tenant.orders_viewed", slug, {"limit": limit, "skip": skip})
    return result


@router.get("/tenants/{slug}/customers")
async def tenant_customers(
    slug: str,
    limit: int = Query(50, ge=1, le=100),
    skip: int = Query(0, ge=0),
    admin: PlatformAdmin = require_platform_admin,
):
    result = await platform_service.list_tenant_customers(slug, limit, skip)
    await platform_service.record_activity(
        admin.id, admin.email, "tenant.customers_viewed", slug, {"limit": limit, "skip": skip})
    return result


@router.get("/activity")
async def platform_activity(
    limit: int = Query(50, ge=1, le=200),
    _: PlatformAdmin = require_platform_admin,
):
    return await platform_service.list_activity(limit)
