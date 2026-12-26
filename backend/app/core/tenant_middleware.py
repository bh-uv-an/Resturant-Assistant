import re

from starlette.responses import JSONResponse

from app.core.tenant_context import reset_tenant_context, set_tenant_context
from app.database.connection import get_client, get_platform_db
from app.models.tenant import Tenant

_WEBHOOK_PATH = re.compile(r"^/api/v1/tenants/([a-z0-9-]+)/payments/razorpay/webhook$")


class TenantDatabaseMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope["path"]
        method = scope["method"]
        if (method == "OPTIONS" or not path.startswith("/api/v1/")
                or path.startswith("/api/v1/tenants/") and not _WEBHOOK_PATH.fullmatch(path)
                or path.startswith("/api/v1/platform/")):
            await self.app(scope, receive, send)
            return

        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        header_slug = headers.get(b"x-restaurant-slug", b"").decode("latin-1").strip().lower()
        webhook = _WEBHOOK_PATH.fullmatch(path)
        path_slug = webhook.group(1) if webhook else None
        if path_slug and header_slug and path_slug != header_slug:
            response = JSONResponse({"detail": "Restaurant slug does not match request path"}, status_code=400)
            await response(scope, receive, send)
            return
        slug = path_slug or header_slug
        if not slug:
            response = JSONResponse({"detail": "X-Restaurant-Slug header is required"}, status_code=400)
            await response(scope, receive, send)
            return

        tenant = Tenant.from_mongo(await get_platform_db().tenants.find_one({"slug": slug, "is_active": True}))
        if not tenant:
            response = JSONResponse({"detail": "Restaurant not found"}, status_code=404)
            await response(scope, receive, send)
            return

        token = set_tenant_context(tenant, get_client()[tenant.database_name])
        try:
            await self.app(scope, receive, send)
        finally:
            reset_tenant_context(token)
