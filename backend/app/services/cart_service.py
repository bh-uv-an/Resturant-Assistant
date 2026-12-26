import hashlib
import json

from app.core.error import NotFoundError, ValidationFailed
from app.repositories import carts as carts_repo
from app.repositories import menu as menu_repo
from app.services.pricing import build_quote, evaluate_coupon, to_paise

MAX_LINE_QTY = 20
MAX_LINES = 30


async def get_cart(user_id: str, dine_in: bool = False) -> dict:
    cart = await carts_repo.get_or_create(user_id)
    quote = await build_quote(cart.items, cart.coupon_code, dine_in=dine_in)
    quote["cart_hash"] = cart_hash(cart.items, cart.coupon_code)
    return quote


def cart_hash(items, coupon_code) -> str:
    payload = sorted((i.menu_item_id, i.quantity) for i in items)
    return hashlib.sha256(json.dumps([payload, coupon_code]).encode()).hexdigest()[:24]


async def add_item(user_id: str, menu_item_id: str, quantity: int = 1, notes: str = "", dine_in: bool = False) -> dict:
    if quantity < 1 or quantity > MAX_LINE_QTY:
        raise ValidationFailed(f"Quantity must be between 1 and {MAX_LINE_QTY}")
    item = await menu_repo.get_item(menu_item_id)
    if not item:
        raise NotFoundError("Dish not found")
    if not item.is_available:
        raise ValidationFailed(f"{item.name} is currently unavailable")
    cart = await carts_repo.get_or_create(user_id)
    if len(cart.items) >= MAX_LINES and all(i.menu_item_id != item.id for i in cart.items):
        raise ValidationFailed("Your cart has too many different dishes")
    await carts_repo.add_item(user_id, item.id, quantity, notes[:200])
    await carts_repo.clamp_quantity(user_id, item.id, MAX_LINE_QTY)
    return await get_cart(user_id, dine_in)


async def update_quantity(user_id: str, menu_item_id: str, quantity: int, dine_in: bool = False) -> dict:
    if quantity < 0 or quantity > MAX_LINE_QTY:
        raise ValidationFailed(f"Quantity must be between 0 and {MAX_LINE_QTY}")
    if quantity == 0:
        return await remove_item(user_id, menu_item_id, dine_in)
    if not await carts_repo.set_quantity(user_id, menu_item_id, quantity):
        raise NotFoundError("That dish is not in your cart")
    return await get_cart(user_id, dine_in)


async def remove_item(user_id: str, menu_item_id: str, dine_in: bool = False) -> dict:
    if not await carts_repo.remove_item(user_id, menu_item_id):
        raise NotFoundError("That dish is not in your cart")
    return await get_cart(user_id, dine_in)


async def clear(user_id: str, dine_in: bool = False) -> dict:
    await carts_repo.get_or_create(user_id)
    await carts_repo.clear(user_id)
    return await get_cart(user_id, dine_in)


async def apply_coupon(user_id: str, code: str | None, dine_in: bool = False) -> dict:
    if code:
        cart = await get_cart(user_id, dine_in)
        _, applied, message = await evaluate_coupon(code, to_paise(cart["subtotal"]))
        if not applied:
            raise ValidationFailed(message or "Invalid coupon")
        code = applied
    await carts_repo.set_coupon(user_id, code)
    return await get_cart(user_id, dine_in)
