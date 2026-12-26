import hashlib
import hmac

from app.core.config import settings
from app.core.tenant_context import current_tenant
from app.models.documents import RestaurantTable
from app.repositories import tables as tables_repo


def qr_token(table_id: str, version: int) -> str:
    tenant = current_tenant()
    if not tenant or not tenant.id:
        payload = f"{table_id}:{version}"
        signature = hmac.new(settings.jwt_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
        return f"{table_id}.{version}.{signature}"
    tenant_id = tenant.id
    payload = f"{tenant_id}:{table_id}:{version}"
    signature = hmac.new(settings.jwt_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{table_id}.{version}.{tenant_id}.{signature}"


async def resolve_qr_token(token: str) -> RestaurantTable | None:
    try:
        parts = token.split(".")
        if len(parts) == 3:
            table_id, version_text, signature = parts
            tenant = current_tenant()
            if tenant and tenant.slug != settings.default_tenant_slug:
                return None
            payload = f"{table_id}:{int(version_text)}"
        elif len(parts) == 4:
            table_id, version_text, token_tenant_id, signature = parts
            tenant = current_tenant()
            if not tenant or not tenant.id or token_tenant_id != tenant.id:
                return None
            payload = f"{token_tenant_id}:{table_id}:{int(version_text)}"
        else:
            return None
        version = int(version_text)
    except (ValueError, AttributeError):
        return None
    expected = hmac.new(settings.jwt_secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    table = await tables_repo.get(table_id)
    if not table or not table.is_active or table.qr_version != version:
        return None
    return table


def admin_table_payload(table: RestaurantTable) -> dict:
    tenant = current_tenant()
    tenant_prefix = f"/r/{tenant.slug}" if tenant else ""
    return {
        "id": table.id,
        "table_number": table.table_number,
        "is_active": table.is_active,
        "qr_url": f"{tenant_prefix}/dine-in/{qr_token(table.id, table.qr_version)}",
    }
