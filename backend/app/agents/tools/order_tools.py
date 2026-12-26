import uuid

from pydantic import BaseModel, Field

from app.agents import ui
from app.agents.tool_registry import ToolContext, ToolResult, registry
from app.core.error import AppError
from app.models.documents import PendingConfirmation
from app.repositories import chat as chat_repo
from app.repositories import orders as orders_repo
from app.services import cart_service, order_service
from app.services.menu_service import resolve_dish

CUSTOMER = {"customer", "admin"}
ALL = {"customer", "staff", "admin"}


class NoArgs(BaseModel):
    pass


class AddArgs(BaseModel):
    dish: str = Field(description="Dish name")
    quantity: int = Field(1, ge=1, le=20)
    notes: str = Field("", max_length=200, description="Optional cooking note, e.g. 'less spicy'")


class DishOnly(BaseModel):
    dish: str = Field(description="Dish name in the cart")


class QtyArgs(BaseModel):
    dish: str = Field(description="Dish name in the cart")
    quantity: int = Field(ge=0, le=20, description="New quantity; 0 removes the dish")


class TotalArgs(BaseModel):
    coupon_code: str | None = Field(None, max_length=30, description="Optional coupon code to apply")


class ConfirmArgs(BaseModel):
    customer_confirmed: bool = Field(description="true ONLY if the customer explicitly confirmed the summary shown earlier")
    delivery_address: str | None = Field(None, max_length=300)
    phone: str | None = Field(None, max_length=20)
    notes: str | None = Field(None, max_length=300)


class OrderRef(BaseModel):
    order_number: str = Field(description="Order number like ORD-100001")


class CancelArgs(OrderRef):
    reason: str = Field("", max_length=200)


class HistoryArgs(BaseModel):
    limit: int = Field(5, ge=1, le=20)


async def _resolve(dish: str):
    item, suggestions = await resolve_dish(dish)
    if not item:
        raise AppError(f"No dish matching '{dish}'." + (f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""))
    return item


def _cart_for_llm(cart: dict) -> dict:
    return {"items": [{"dish": l["name"], "qty": l["quantity"], "unit_price_inr": l["unit_price"],
                       "line_total_inr": l["line_total"], "available": l["is_available"]} for l in cart["items"]],
            "subtotal": cart["subtotal"], "discount": cart["discount"], "gst": cart["tax"],
            "delivery_fee": cart["delivery_fee"], "total": cart["total"], "coupon": cart["coupon_code"],
            "coupon_message": cart["coupon_message"], "unavailable": cart["unavailable"]}


def _cart_result(cart: dict, extra: dict | None = None) -> ToolResult:
    return ToolResult(True, {**_cart_for_llm(cart), **(extra or {})}, ui=[ui.cart_block(cart)])


@registry.register("create_order", "Start a fresh order by emptying the current cart.", NoArgs, CUSTOMER, "Starting a new order")
async def create_order(ctx: ToolContext, _: NoArgs) -> ToolResult:
    return _cart_result(await cart_service.clear(ctx.user.id, dine_in=ctx.user.is_guest),
                        {"message": "Started a new, empty order"})


@registry.register("add_item_to_order", "Add a dish (with quantity) to the customer's cart.", AddArgs, CUSTOMER, "Adding to cart")
async def add_item_to_order(ctx, args: AddArgs) -> ToolResult:
    item = await _resolve(args.dish)
    cart = await cart_service.add_item(ctx.user.id, item.id, args.quantity, args.notes, dine_in=ctx.user.is_guest)
    return _cart_result(cart, {"added": f"{args.quantity} x {item.name}"})


@registry.register("remove_item_from_order", "Remove a dish from the cart.", DishOnly, CUSTOMER, "Removing from cart")
async def remove_item_from_order(ctx, args: DishOnly) -> ToolResult:
    item = await _resolve(args.dish)
    return _cart_result(await cart_service.remove_item(ctx.user.id, item.id, dine_in=ctx.user.is_guest))


@registry.register("update_item_quantity", "Set the quantity of a dish already in the cart.", QtyArgs, CUSTOMER, "Updating quantity")
async def update_item_quantity(ctx, args: QtyArgs) -> ToolResult:
    item = await _resolve(args.dish)
    return _cart_result(await cart_service.update_quantity(ctx.user.id, item.id, args.quantity, dine_in=ctx.user.is_guest))


@registry.register("get_current_cart", "Show the customer's current cart with server-calculated totals.", NoArgs, CUSTOMER, "Opening cart")
async def get_current_cart(ctx, _: NoArgs) -> ToolResult:
    return _cart_result(await cart_service.get_cart(ctx.user.id, dine_in=ctx.user.is_guest))


@registry.register("calculate_order_total", "Calculate subtotal, discount, GST, delivery and total; optionally apply a coupon.",
                   TotalArgs, CUSTOMER, "Calculating total")
async def calculate_order_total(ctx, args: TotalArgs) -> ToolResult:
    cart = await (cart_service.apply_coupon(ctx.user.id, args.coupon_code) if args.coupon_code
                  else cart_service.get_cart(ctx.user.id, dine_in=ctx.user.is_guest))
    return _cart_result(cart)


@registry.register("confirm_order",
                   "Two-step order placement. First call with customer_confirmed=false to present the summary; after the "
                   "customer explicitly agrees in a later message, call with customer_confirmed=true to place the order.",
                   ConfirmArgs, CUSTOMER, "Preparing your order")
async def confirm_order(ctx, args: ConfirmArgs) -> ToolResult:
    session = await chat_repo.get_session(ctx.session_id, ctx.user.id)
    cart = await cart_service.get_cart(ctx.user.id, dine_in=ctx.user.is_guest)
    if not cart["items"]:
        return ToolResult(False, error="The cart is empty. Add dishes before placing an order.")
    if cart["unavailable"]:
        return ToolResult(False, error="Some cart items are unavailable: " + ", ".join(u["name"] for u in cart["unavailable"]))
    pending = session.pending_confirmation if session else None
    address = args.delivery_address or (pending.delivery_address if pending else None) or ctx.user.default_address
    phone = args.phone or (pending.phone if pending else None) or ctx.user.phone
    can_place = (args.customer_confirmed and pending and pending.turn_id != ctx.turn_id
                 and pending.cart_hash == cart["cart_hash"])
    if not can_place or ctx.user.is_guest:
        token = uuid.uuid4().hex
        await chat_repo.set_pending_confirmation(ctx.session_id, PendingConfirmation(
            token=token, cart_hash=cart["cart_hash"], turn_id=ctx.turn_id, total=cart["total"],
            delivery_address=address, phone=phone))
        missing = [] if ctx.user.is_guest else [
            n for n, v in (("delivery address", address), ("phone number", phone)) if not v
        ]
        return ToolResult(True, {"status": "awaiting_customer_confirmation", **_cart_for_llm(cart),
                                 "missing_details": missing,
                                 "instruction": "Show the summary and ask the customer to confirm (they can also tap Confirm)."},
                          ui=[ui.confirmation_block(cart, token, address, phone,
                                                    dine_in=ctx.user.is_guest)])
    order, _ = await order_service.place_order(ctx.user, pending.token, address, phone, args.notes or "", source="agent")
    await chat_repo.set_pending_confirmation(ctx.session_id, None)
    data = order_service.order_public(order)
    return ToolResult(True, {"status": "order_placed", "order_number": order.order_number, "total": order.total,
                             "order_status": order.status}, ui=[ui.order_block(data)])


@registry.register("get_order_details", "Get the full details of one of the customer's orders.", OrderRef, ALL, "Fetching order")
async def get_order_details(ctx, args: OrderRef) -> ToolResult:
    order = await order_service.get_order_for(ctx.user, args.order_number)
    data = order_service.order_public(order)
    return ToolResult(True, {k: data[k] for k in ("order_number", "status", "items", "subtotal", "discount", "tax",
                                                  "delivery_fee", "total", "created_at")}, ui=[ui.order_block(data)])


@registry.register("get_order_status", "Get the current status of an order.", OrderRef, ALL, "Tracking order")
async def get_order_status(ctx, args: OrderRef) -> ToolResult:
    order = await order_service.get_order_for(ctx.user, args.order_number)
    data = order_service.order_public(order)
    return ToolResult(True, {"order_number": order.order_number, "status": order.status,
                             "updated_at": data["updated_at"]}, ui=[ui.order_block(data)])


@registry.register("get_customer_order_history", "List the customer's own recent orders.", HistoryArgs, CUSTOMER, "Loading order history")
async def get_customer_order_history(ctx, args: HistoryArgs) -> ToolResult:
    orders = [order_service.order_public(o) for o in await orders_repo.list_for_user(ctx.user.id, args.limit)]
    data = [{"order_number": o["order_number"], "status": o["status"], "total": o["total"],
             "items": [f"{i['quantity']} x {i['name']}" for i in o["items"]], "placed_at": o["created_at"]} for o in orders]
    return ToolResult(True, data or "No previous orders", ui=[ui.orders_list_block(orders)] if orders else [])


@registry.register("cancel_order", "Cancel one of the customer's orders (only while PENDING or CONFIRMED).", CancelArgs,
                   ALL, "Cancelling order")
async def cancel_order(ctx, args: CancelArgs) -> ToolResult:
    order = await order_service.cancel_order(ctx.user, args.order_number, args.reason)
    data = order_service.order_public(order)
    return ToolResult(True, {"order_number": order.order_number, "status": order.status}, ui=[ui.order_block(data)])
