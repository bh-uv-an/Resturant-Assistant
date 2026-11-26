from fastapi import APIRouter, Depends, Query

from app.core.deps import require_permission
from app.core.error import NotFoundError
from app.models.documents import ORDER_STATUSES, User
from app.rag.pipeline import get_rag_pipeline, schedule_reindex
from app.repositories import logs as logs_repo
from app.repositories import menu as menu_repo
from app.repositories import orders as orders_repo
from app.schemas.requests import (AvailabilityUpdate, CategoryCreate, CategoryUpdate, MenuItemCreate, MenuItemUpdate,
                                  StatusUpdate)
from app.services import menu_service, order_service, restaurant_service

router = APIRouter(prefix="/admin", tags=["admin"])
orders_staff = require_permission("orders:manage")
menu_admin = require_permission("menu:manage")
availability_staff = require_permission("menu:availability")
reports_staff = require_permission("reports:view")
logs_admin = require_permission("logs:view")


@router.get("/stats", summary="Dashboard KPIs")
async def stats(_: User = Depends(reports_staff)):
    summary = await restaurant_service.dashboard_summary()
    recent, _total = await orders_repo.list_all(limit=8)
    return {**summary, "recent_orders": [order_service.order_public(o) for o in recent]}


@router.get("/orders", summary="All orders with filters")
async def all_orders(status: str | None = Query(None), source: str | None = Query(None),
                     search: str | None = Query(None, max_length=20), limit: int = Query(25, ge=1, le=100),
                     skip: int = Query(0, ge=0), _: User = Depends(orders_staff)):
    if status and status not in ORDER_STATUSES:
        status = None
    orders, total = await orders_repo.list_all(status, source if source in ("web", "agent") else None, search, limit, skip)
    return {"total": total, "items": [order_service.order_public(o) for o in orders]}


@router.patch("/orders/{order_id}/status", summary="Advance order status")
async def update_status(order_id: str, body: StatusUpdate, user: User = Depends(orders_staff)):
    return order_service.order_public(await order_service.update_status(user, order_id, body.status, body.note))


@router.get("/menu", summary="All menu items including unavailable")
async def admin_menu(_: User = Depends(availability_staff)):
    return await menu_service.list_menu()


@router.post("/menu", status_code=201, summary="Create dish")
async def create_item(body: MenuItemCreate, user: User = Depends(menu_admin)):
    item = await menu_service.create_item(body.model_dump())
    await logs_repo.add_audit(user.id, user.role, "menu.create", "menu_item", item.id, {"name": item.name})
    schedule_reindex()
    return menu_service.item_detail(item, await menu_service.category_map())


@router.patch("/menu/{item_id}", summary="Update dish")
async def update_item(item_id: str, body: MenuItemUpdate, user: User = Depends(menu_admin)):
    changes = body.model_dump(exclude_unset=True)
    item = await menu_service.update_item(item_id, changes)
    await logs_repo.add_audit(user.id, user.role, "menu.update", "menu_item", item_id, {"fields": list(changes)})
    schedule_reindex()
    return menu_service.item_detail(item, await menu_service.category_map())


@router.patch("/menu/{item_id}/availability", summary="Toggle availability")
async def availability(item_id: str, body: AvailabilityUpdate, user: User = Depends(availability_staff)):
    item = await menu_service.update_item(item_id, {"is_available": body.is_available})
    await logs_repo.add_audit(user.id, user.role, "menu.availability", "menu_item", item_id, body.model_dump())
    return menu_service.item_summary(item, await menu_service.category_map())


@router.delete("/menu/{item_id}", summary="Soft-delete dish")
async def delete_item(item_id: str, user: User = Depends(menu_admin)):
    if not await menu_repo.soft_delete_item(item_id):
        raise NotFoundError("Dish not found")
    await logs_repo.add_audit(user.id, user.role, "menu.delete", "menu_item", item_id)
    schedule_reindex()
    return {"ok": True}


@router.get("/categories", summary="All categories")
async def categories(_: User = Depends(availability_staff)):
    return [c.to_api(exclude={"deleted_at"}) for c in await menu_repo.list_categories(include_inactive=True)]


@router.post("/categories", status_code=201, summary="Create category")
async def create_category(body: CategoryCreate, user: User = Depends(menu_admin)):
    cat = await menu_service.create_category(body.name, body.description, body.sort_order)
    await logs_repo.add_audit(user.id, user.role, "category.create", "category", cat.id, {"name": cat.name})
    return cat.to_api(exclude={"deleted_at"})


@router.patch("/categories/{cat_id}", summary="Update category")
async def update_category(cat_id: str, body: CategoryUpdate, user: User = Depends(menu_admin)):
    cat = await menu_repo.update_category(cat_id, body.model_dump(exclude_unset=True))
    if not cat:
        raise NotFoundError("Category not found")
    await logs_repo.add_audit(user.id, user.role, "category.update", "category", cat_id)
    schedule_reindex()
    return cat.to_api(exclude={"deleted_at"})


@router.delete("/categories/{cat_id}", summary="Soft-delete category")
async def delete_category(cat_id: str, user: User = Depends(menu_admin)):
    if await menu_repo.list_items(category_id=cat_id, limit=1):
        from app.core.error import ConflictError
        raise ConflictError("Move or delete the dishes in this category first")
    if not await menu_repo.soft_delete_category(cat_id):
        raise NotFoundError("Category not found")
    await logs_repo.add_audit(user.id, user.role, "category.delete", "category", cat_id)
    return {"ok": True}


@router.get("/reports/sales", summary="Sales report")
async def sales(days: int = Query(7, ge=1, le=90), _: User = Depends(reports_staff)):
    return await restaurant_service.sales_report(days)


@router.get("/tool-logs", summary="Agent tool execution logs")
async def tool_logs(tool_name: str | None = Query(None, max_length=60), status: str | None = Query(None, max_length=10),
                    limit: int = Query(50, ge=1, le=200), skip: int = Query(0, ge=0), _: User = Depends(logs_admin)):
    logs, total = await logs_repo.list_tool_logs(tool_name, status, limit, skip)
    return {"total": total, "items": [l.to_api() for l in logs], "stats": await logs_repo.tool_stats()}


@router.get("/audit-logs", summary="Audit trail")
async def audit_logs(limit: int = Query(100, ge=1, le=500), _: User = Depends(logs_admin)):
    return [a.to_api() for a in await logs_repo.list_audit(limit)]


@router.post("/rag/reindex", summary="Rebuild the RAG knowledge base")
async def reindex(_: User = Depends(menu_admin)):
    return await get_rag_pipeline().ingest()
