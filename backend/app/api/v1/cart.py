from fastapi import APIRouter, Depends

from app.core.deps import require_permission
from app.models.documents import User
from app.schemas.requests import CartItemAdd, CartItemUpdate, CouponRequest
from app.services import cart_service

router = APIRouter(prefix="/cart", tags=["cart"])
cart_user = require_permission("cart:write")


@router.get("", summary="Current cart with server-calculated totals")
async def get_cart(user: User = Depends(cart_user)):
    return await cart_service.get_cart(user.id, dine_in=user.is_guest)


@router.post("/items", summary="Add a dish to the cart")
async def add_item(body: CartItemAdd, user: User = Depends(cart_user)):
    return await cart_service.add_item(user.id, body.menu_item_id, body.quantity, body.notes, dine_in=user.is_guest)


@router.patch("/items/{item_id}", summary="Set quantity (0 removes)")
async def update_item(item_id: str, body: CartItemUpdate, user: User = Depends(cart_user)):
    return await cart_service.update_quantity(user.id, item_id, body.quantity, dine_in=user.is_guest)


@router.delete("/items/{item_id}", summary="Remove a dish from the cart")
async def remove_item(item_id: str, user: User = Depends(cart_user)):
    return await cart_service.remove_item(user.id, item_id, dine_in=user.is_guest)


@router.delete("", summary="Empty the cart")
async def clear(user: User = Depends(cart_user)):
    return await cart_service.clear(user.id, dine_in=user.is_guest)


@router.post("/coupon", summary="Apply or remove (null code) a coupon")
async def coupon(body: CouponRequest, user: User = Depends(cart_user)):
    return await cart_service.apply_coupon(user.id, body.code, dine_in=user.is_guest)
