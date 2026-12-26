import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.core.config import settings
from app.core.error import register_exception_handlers
from app.core.logging import RequestContextMiddleware, setup_logging
from app.core.tenant_middleware import TenantDatabaseMiddleware
from app.database.connection import close_db, detect_transaction_support, init_db, ping
from app.database.migrations import run_migrations, seed_admin
from app.rag.pipeline import get_rag_pipeline
from app.services.platform_auth_service import ensure_platform_admin
from app.services.tenant_service import ensure_default_tenant

setup_logging()
logger = logging.getLogger("app")


async def _startup_tasks() -> None:
    try:
        await run_migrations()
        await seed_admin()
        await get_rag_pipeline().ingest()
    except Exception as exc:
        logger.exception("startup task failed: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    await ensure_default_tenant()
    await ensure_platform_admin()
    try:
        await detect_transaction_support()
    except Exception as exc:
        logger.warning("could not detect transaction support: %s", exc)
    app.state.startup_task = asyncio.create_task(_startup_tasks())
    yield
    app.state.startup_task.cancel()
    close_db()


app = FastAPI(title=f"{settings.app_name} API", version="1.0.0", lifespan=lifespan,
              docs_url="/api/docs", redoc_url="/api/redoc", openapi_url="/api/openapi.json")
register_exception_handlers(app)
app.add_middleware(TenantDatabaseMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"], allow_headers=["*"])
app.add_middleware(RequestContextMiddleware)
app.include_router(api_router)


@app.get("/api/health", tags=["health"])
async def health():
    rag = get_rag_pipeline()
    return {"status": "ok" if await ping() else "degraded", "database": await ping(),
            "llm_provider": settings.llm_provider, "llm_configured": bool(
                {"gemini": settings.gemini_api_key, "openai": settings.openai_api_key,
                 "anthropic": settings.anthropic_api_key, "ollama": settings.ollama_base_url}.get(settings.llm_provider)),
            "embedding": rag.embedder.identity, "rag_index": rag.last_ingest}
