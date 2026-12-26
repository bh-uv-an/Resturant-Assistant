from typing import Literal

from pydantic import BaseModel, Field

from app.agents import ui
from app.agents.tool_registry import ToolContext, ToolResult, registry
from app.core.error import AppError
from app.rag.pipeline import schedule_reindex
from app.repositories import logs as logs_repo
from app.repositories import orders as orders_repo
from app.services import menu_service, order_service, restaurant_service

STAFF = {"staff", "admin"}
ADMIN = {"admin"}


class AllOrdersArgs(BaseModel):
    status: Literal["PENDING", "CONFIRMED", "PREPARING", "READY", "OUT_FOR_DELIVERY", "DELIVERED", "SERVED", "CANCELLED"] | None = None
    limit: int = Field(10, ge=1, le=50)


class StatusArgs(BaseModel):
    order_number: str
    new_status: Literal["CONFIRMED", "PREPARING", "READY", "OUT_FOR_DELIVERY", "DELIVERED", "SERVED", "CANCELLED"]
    note: str = Field("", max_length=200)


class ReportArgs(BaseModel):
    days: int = Field(7, ge=1, le=90)


class AvailabilityArgs(BaseModel):
    dish: str
    is_available: bool


class MenuUpdateArgs(BaseModel):
    dish: str
    price: float | None = Field(None, gt=0, le=10000, description="New price in INR")
    description: str | None = Field(None, max_length=500)
    is_featured: bool | None = None


@registry.register("get_all_orders", "STAFF ONLY: list recent orders across all customers.", AllOrdersArgs, STAFF,
                   "Loading all orders")
async def get_all_orders(ctx: ToolContext, args: AllOrdersArgs) -> ToolResult:
    orders, total = await orders_repo.list_all(status=args.status, limit=args.limit)
    data = [order_service.order_public(o) for o in orders]
    return ToolResult(True, {"total_matching": total, "orders": [
        {"order_number": o["order_number"], "customer": o["customer_name"], "status": o["status"], "total": o["total"],
         "source": o["source"], "placed_at": o["created_at"]} for o in data]}, ui=[ui.orders_list_block(data)])


@registry.register("update_order_status", "STAFF ONLY: move an order to its next status.", StatusArgs, STAFF,
                   "Updating order status")
async def update_order_status(ctx, args: StatusArgs) -> ToolResult:
    order = await order_service.update_status(ctx.user, args.order_number, args.new_status, args.note)
    return ToolResult(True, {"order_number": order.order_number, "status": order.status},
                      ui=[ui.order_block(order_service.order_public(order))])


@registry.register("get_sales_report", "STAFF ONLY: sales totals, top dishes and category split for N days.", ReportArgs,
                   STAFF, "Compiling sales report")
async def get_sales_report(ctx, args: ReportArgs) -> ToolResult:
    report = await restaurant_service.sales_report(args.days)
    report.pop("series", None)
    return ToolResult(True, report)


@registry.register("update_dish_availability", "STAFF ONLY: mark a dish available or sold out.", AvailabilityArgs, STAFF,
                   "Updating availability")
async def update_dish_availability(ctx, args: AvailabilityArgs) -> ToolResult:
    item, _ = await menu_service.resolve_dish(args.dish)
    if not item:
        raise AppError(f"No dish matching '{args.dish}'")
    item = await menu_service.update_item(item.id, {"is_available": args.is_available})
    await logs_repo.add_audit(ctx.user.id, ctx.user.role, "menu.availability", "menu_item", item.id,
                              {"is_available": args.is_available, "via": "agent"})
    return ToolResult(True, {"dish": item.name, "is_available": item.is_available})


@registry.register("manage_menu_item", "ADMIN ONLY: update a dish's price, description or featured flag.", MenuUpdateArgs,
                   ADMIN, "Updating menu item")
async def manage_menu_item(ctx, args: MenuUpdateArgs) -> ToolResult:
    item, _ = await menu_service.resolve_dish(args.dish)
    if not item:
        raise AppError(f"No dish matching '{args.dish}'")
    changes = {k: v for k, v in args.model_dump(exclude={"dish"}).items() if v is not None}
    if not changes:
        raise AppError("Nothing to update")
    item = await menu_service.update_item(item.id, changes)
    await logs_repo.add_audit(ctx.user.id, ctx.user.role, "menu.update", "menu_item", item.id, {**changes, "via": "agent"})
    schedule_reindex()
    return ToolResult(True, {"dish": item.name, "price": item.price, "is_featured": item.is_featured})
