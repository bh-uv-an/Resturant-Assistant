from contextlib import asynccontextmanager

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings
from app.core.tenant_context import current_database

_client: AsyncIOMotorClient | None = None
_db: AsyncIOMotorDatabase | None = None
_platform_db: AsyncIOMotorDatabase | None = None
_supports_transactions = False


def init_db(db_name: str | None = None) -> AsyncIOMotorDatabase:
    global _client, _db, _platform_db
    _client = AsyncIOMotorClient(
        settings.mongo_url, tz_aware=True, maxPoolSize=settings.db_max_pool_size,
        minPoolSize=settings.db_min_pool_size, serverSelectionTimeoutMS=5000, retryWrites=True)
    _db = _client[db_name or settings.db_name]
    _platform_db = _client[settings.platform_db_name]
    return _db


def get_db() -> AsyncIOMotorDatabase:
    tenant_db = current_database()
    if tenant_db is not None:
        return tenant_db
    if _db is None:
        raise RuntimeError("Database not initialised")
    return _db


def get_platform_db() -> AsyncIOMotorDatabase:
    if _platform_db is None:
        raise RuntimeError("Database not initialised")
    return _platform_db


def get_client() -> AsyncIOMotorClient:
    if _client is None:
        raise RuntimeError("Client not initialised")
    return _client

async def detect_transaction_support() -> bool:
    global _supports_transactions
    hello = await get_db().command("hello")
    _supports_transactions = bool(hello.get("setName") or hello.get("msg") == "isdbgrid")
    return _supports_transactions


@asynccontextmanager
async def transaction():
    """Multi-document transaction when the deployment supports it (replica set); otherwise a no-op."""
    if not _supports_transactions:
        yield None
        return
    async with await _client.start_session() as session:
        async with session.start_transaction():
            yield session


async def ping() -> bool:
    try:
        await get_db().command("ping")
        return True
    except Exception:
        return False


def close_db() -> None:
    if _client:
        _client.close()
