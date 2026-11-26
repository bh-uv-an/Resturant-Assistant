import logging

from pymongo.errors import DuplicateKeyError

from app.core.error import ConflictError, ForbiddenError, NotFoundError, ValidationFailed
from app.core.security import STAFF_ROLES
from app.database.connection import transaction
from app.models.documents import (CUSTOMER_CANCELLABLE, ORDER_TRANSITIONS, Order, OrderItem, Payment, StatusEvent,
                                  User)
from app.repositories import carts as carts_repo
from app.repositories import logs as logs_repo
from app.repositories import orders as orders_repo
from app.repositories import store as store_repo
from app.repositories import users as users_repo
from app.services.menu_service import category_map
from app.services.pricing import build_quote

logger = logging.getLogger(__name__)


def order_public(order: Order) -> dict:
    data = order.to_api(exclude={"idempotency_key"})
    return data


async def place_order(user: User, idempotency_key: str, delivery_address: str | None, phone: str | None,
                      notes: str = "", source: str = "web") -> tuple[Order, bool]:
    """Creates an order from the server-side cart. Returns (order, created). Replays are idempotent."""
    if not idempotency_key or len(idempotency_key) > 100:
        raise ValidationFailed("A valid idempotency key is required")
    existing = await orders_repo.get_by_idempotency(user.id, idempotency_key)
    if existing:
        return existing, False
    address = (delivery_address or user.default_address or "").strip()
    phone = (phone or user.phone or "").strip()
    if len(address) < 5:
        raise ValidationFailed("A delivery address is required", code="missing_address")
    if len(phone) < 7:
        raise ValidationFailed("A contact phone number is required", code="missing_phone")
    cart = await carts_repo.get_or_create(user.id)
    if not cart.items:
        raise ValidationFailed("Your cart is empty", code="empty_cart")
    quote = await build_quote(cart.items, cart.coupon_code)
    if quote["unavailable"]:
        names = ", ".join(u["name"] for u in quote["unavailable"])
        raise ConflictError(f"Please remove unavailable items before ordering: {names}", code="items_unavailable")
    cats = await category_map()
    items = [OrderItem(menu_item_id=l["menu_item_id"], name=l["name"], description=l["description"][:300],
                       category_name=cats[l["category_id"]].name if l["category_id"] in cats else "",
                       is_vegetarian=l["is_vegetarian"], unit_price=l["unit_price"], quantity=l["quantity"],
                       line_total=l["line_total"], notes=l["notes"]) for l in quote["items"]]
    async with transaction() as session:
        order = Order(
            order_number=await orders_repo.next_order_number(session), user_id=user.id, customer_name=user.name,
            items=items, subtotal=quote["subtotal"], discount=quote["discount"], tax=quote["tax"],
            tax_rate_percent=quote["tax_rate_percent"], delivery_fee=quote["delivery_fee"], total=quote["total"],
            coupon_code=quote["coupon_code"], status="PENDING", source=source, idempotency_key=idempotency_key,
            status_history=[StatusEvent(status="PENDING", by=user.id, note=f"Placed via {source}")],
            delivery_address=address[:300], phone=phone[:20], notes=(notes or "")[:300])
        try:
            order = await orders_repo.insert(order, session)
        except DuplicateKeyError:
            existing = await orders_repo.get_by_idempotency(user.id, idempotency_key)
            if existing:
                return existing, False
            raise
        await orders_repo.insert_payment(Payment(order_id=order.id, order_number=order.order_number, user_id=user.id,
                                                 amount=order.total), session)
        if order.coupon_code:
            await store_repo.increment_coupon_usage(order.coupon_code, session)
        await carts_repo.clear(user.id, [i.menu_item_id for i in items], session)
    if not user.default_address or not user.phone:
        await users_repo.update_profile(user.id, {"default_address": address, "phone": phone})
    await logs_repo.add_audit(user.id, user.role, "order.create", "order", order.id,
                              {"order_number": order.order_number, "total": order.total, "source": source})
    logger.info("order placed %s total=%s", order.order_number, order.total)
    return order, True


async def get_order_for(user: User, ref: str) -> Order:
    order = await orders_repo.get(ref)
    if not order:
        raise NotFoundError("Order not found")
    if order.user_id != user.id and user.role not in STAFF_ROLES:
        raise NotFoundError("Order not found")
    return order


async def cancel_order(user: User, ref: str, reason: str = "") -> Order:
    order = await get_order_for(user, ref)
    is_staff = user.role in STAFF_ROLES and order.user_id != user.id
    allowed = [s for s, nxt in ORDER_TRANSITIONS.items() if "CANCELLED" in nxt] if is_staff else list(CUSTOMER_CANCELLABLE)
    if order.status not in allowed:
        raise ConflictError(f"Order {order.order_number} can no longer be cancelled (status: {order.status})")
    updated = await orders_repo.transition_status(order.id, allowed, "CANCELLED", user.id, reason[:200],
                                                  {"cancel_reason": reason[:200] or None, "payment_status": "void"})
    if not updated:
        raise ConflictError("Order status changed, please refresh and try again")
    await orders_repo.update_payment_status(order.id, "void")
    await logs_repo.add_audit(user.id, user.role, "order.cancel", "order", order.id, {"reason": reason[:200]})
    return updated


async def update_status(actor: User, ref: str, new_status: str, note: str = "") -> Order:
    if actor.role not in STAFF_ROLES:
        raise ForbiddenError("Only staff can update order status")
    order = await orders_repo.get(ref)
    if not order:
        raise NotFoundError("Order not found")
    if new_status not in ORDER_TRANSITIONS.get(order.status, set()):
        allowed = sorted(ORDER_TRANSITIONS.get(order.status, set()))
        raise ConflictError(f"Cannot move {order.status} → {new_status}. Allowed: {', '.join(allowed) or 'none'}")
    extra = {"payment_status": "paid"} if new_status == "DELIVERED" else {}
    if new_status == "CANCELLED":
        extra = {"payment_status": "void", "cancel_reason": note[:200] or "Cancelled by restaurant"}
    updated = await orders_repo.transition_status(order.id, [order.status], new_status, actor.id, note[:200], extra)
    if not updated:
        raise ConflictError("Order status changed concurrently, please refresh")
    if extra.get("payment_status"):
        await orders_repo.update_payment_status(order.id, extra["payment_status"])
    await logs_repo.add_audit(actor.id, actor.role, "order.status", "order", order.id,
                              {"from": order.status, "to": new_status})
    return updated
