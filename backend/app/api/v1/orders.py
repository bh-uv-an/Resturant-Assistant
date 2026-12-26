from fastapi import APIRouter, Depends, Query, Response

from app.core.deps import require_permission
from app.core.error import ConflictError
from app.models.documents import User
from app.repositories import chat as chat_repo
from app.repositories import orders as orders_repo
from app.schemas.requests import CancelRequest, PlaceOrderRequest
from app.services import cart_service, order_service

router = APIRouter(prefix="/orders", tags=["orders"])
order_user = require_permission("orders:own")


@router.post("", status_code=201, summary="Place an order from the cart (idempotent)")
async def place_order(body: PlaceOrderRequest, response: Response, user: User = Depends(order_user)):
    if body.source == "agent":
        await _verify_agent_confirmation(user, body.idempotency_key)
    order, created = await order_service.place_order(user, body.idempotency_key, body.delivery_address, body.phone,
                                                     body.notes, body.source, body.payment_method)
    if not created:
        response.status_code = 200
    if body.source == "agent":
        await chat_repo.clear_pending_by_token(user.id, body.idempotency_key)
    return order_service.order_public(order)


async def _verify_agent_confirmation(user: User, token: str) -> None:
    """A chat confirmation card can only place the exact cart it summarised."""
    if await orders_repo.get_by_idempotency(user.id, token):
        return
    pending = await chat_repo.find_pending_by_token(user.id, token)
    if not pending:
        raise ConflictError("This confirmation has expired. Ask the assistant for a fresh summary.")
    cart = await cart_service.get_cart(user.id)
    if pending["cart_hash"] != cart["cart_hash"]:
        raise ConflictError("Your cart changed after this summary. Ask the assistant for an updated summary.")


@router.get("", summary="Own order history")
async def list_orders(limit: int = Query(20, ge=1, le=100), skip: int = Query(0, ge=0), user: User = Depends(order_user)):
    return [order_service.order_public(o) for o in await orders_repo.list_for_user(user.id, limit, skip)]


@router.get("/{order_id}", summary="Order details (own orders only)")
async def get_order(order_id: str, user: User = Depends(order_user)):
    return order_service.order_public(await order_service.get_order_for(user, order_id))


@router.post("/{order_id}/cancel", summary="Cancel an own order while PENDING/CONFIRMED")
async def cancel(order_id: str, body: CancelRequest, user: User = Depends(order_user)):
    return order_service.order_public(await order_service.cancel_order(user, order_id, body.reason))

