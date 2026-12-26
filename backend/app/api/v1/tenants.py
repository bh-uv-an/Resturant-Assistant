from fastapi import APIRouter, Depends

from app.core.error import AppError, NotFoundError, ValidationFailed
from app.core.deps import require_permission
from app.core.tenant_context import current_tenant
from app.models.documents import User
from app.schemas.requests import TenantSettingsUpdate
from app.services import tenant_service

router = APIRouter(tags=["tenants"])
manage_tenant = require_permission("tenant:manage")


@router.get("/tenants/{slug}", summary="Public hotel identity by URL slug")
async def tenant_info(slug: str):
    tenant = await tenant_service.get_tenant(slug)
    if not tenant or not tenant.is_active:
        raise NotFoundError("Restaurant not found")
    return tenant.to_public()


@router.put("/admin/tenant/settings", summary="Update this hotel's name and pricing settings")
async def update_tenant_settings(body: TenantSettingsUpdate, _: User = Depends(manage_tenant)):
    tenant = current_tenant()
    if not tenant:
        raise AppError("Restaurant context is missing", status_code=400, code="tenant_required")
    try:
        fields = await tenant_service.update_tenant_settings(
            tenant, body.model_dump(exclude_none=True))
    except ValueError as exc:
        raise ValidationFailed(str(exc)) from exc
    return {"ok": True, **fields}
