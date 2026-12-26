from contextvars import ContextVar, Token
from dataclasses import dataclass

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.tenant import Tenant


@dataclass(frozen=True)
class TenantContext:
    tenant: Tenant
    database: AsyncIOMotorDatabase


_current: ContextVar[TenantContext | None] = ContextVar("tenant_context", default=None)


def current_tenant() -> Tenant | None:
    context = _current.get()
    return context.tenant if context else None


def set_tenant_context(tenant: Tenant, database: AsyncIOMotorDatabase) -> Token:
    return _current.set(TenantContext(tenant=tenant, database=database))


def reset_tenant_context(token: Token) -> None:
    _current.reset(token)


def current_database() -> AsyncIOMotorDatabase | None:
    context = _current.get()
    return context.database if context else None
