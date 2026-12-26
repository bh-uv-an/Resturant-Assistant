import asyncio
import os

import pytest
from fastapi.security import HTTPAuthorizationCredentials

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "platform_admin_tests")
os.environ.setdefault("JWT_SECRET", "test-only-platform-secret-with-32-bytes")

from app.core.error import UnauthorizedError
from app.core.platform_security import create_platform_access_token, get_current_platform_admin
from app.core.security import create_access_token
from app.core.tenant_middleware import TenantDatabaseMiddleware
from app.services import tenant_service


def test_platform_token_is_not_accepted_as_hotel_access_token():
    from app.core.deps import get_current_user

    token = create_platform_access_token("a" * 24)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(UnauthorizedError):
        asyncio.run(get_current_user(credentials))


def test_hotel_token_is_not_accepted_as_platform_access_token():
    token = create_access_token("a" * 24, "admin")
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(UnauthorizedError):
        asyncio.run(get_current_platform_admin(credentials))


def test_platform_api_paths_do_not_require_a_hotel_slug():
    called = []

    async def app(scope, receive, send):
        called.append(scope["path"])

    middleware = TenantDatabaseMiddleware(app)
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/v1/platform/tenants",
        "headers": [],
    }

    asyncio.run(middleware(scope, None, None))

    assert called == ["/api/v1/platform/tenants"]


def test_default_tenant_startup_handles_concurrent_worker_insert(monkeypatch):
    class FakeTenants:
        def __init__(self):
            self.lookup_count = 0

        async def create_index(self, *_args, **_kwargs):
            return None

        async def find_one(self, _query):
            self.lookup_count += 1
            if self.lookup_count == 1:
                return None
            return {
                "_id": "0123456789abcdef01234567",
                "slug": "default",
                "name": "Demo",
                "database_name": "platform_admin_tests",
            }

        async def insert_one(self, _doc):
            from pymongo.errors import DuplicateKeyError

            raise DuplicateKeyError("another worker inserted the default tenant")

    class FakePlatformDatabase:
        tenants = FakeTenants()

    monkeypatch.setattr(tenant_service, "get_platform_db", lambda: FakePlatformDatabase())
    monkeypatch.setattr(tenant_service.settings, "default_tenant_slug", "default")
    monkeypatch.setattr(tenant_service.settings, "db_name", "platform_admin_tests")
    monkeypatch.setattr(tenant_service.settings, "admin_email", None)

    tenant = asyncio.run(tenant_service.ensure_default_tenant())

    assert tenant.id == "0123456789abcdef01234567"
