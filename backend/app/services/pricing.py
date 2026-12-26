"""Server-side pricing. The LLM never computes or modifies money values."""
from decimal import ROUND_HALF_UP, Decimal

from app.core.config import settings
from app.models.documents import CartItem, utcnow
from app.repositories import menu as menu_repo
from app.repositories import store as store_repo


def to_paise(amount: float) -> int:
    return int((Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def to_rupees(paise: int) -> float:
    return float(Decimal(paise) / 100)


async def evaluate_coupon(code: str | None, subtotal_p: int) -> tuple[int, str | None, str | None]:
    """Returns (discount_paise, applied_code, message)."""
    if not code:
        return 0, None, None
    coupon = await store_repo.get_coupon(code)
    if not coupon or not coupon.is_active or (coupon.valid_until and coupon.valid_until < utcnow()):
        return 0, None, f"Coupon {code} is not valid"
    if subtotal_p < to_paise(coupon.min_subtotal):
        return 0, None, f"Coupon {coupon.code} needs a minimum order of ₹{coupon.min_subtotal:.0f}"
    if coupon.kind == "percent":
        discount = (subtotal_p * Decimal(str(coupon.value)) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        discount = int(discount)
        if coupon.max_discount is not None:
            discount = min(discount, to_paise(coupon.max_discount))
    else:
        discount = to_paise(coupon.value)
    return min(discount, subtotal_p), coupon.code, f"{coupon.code} applied"


async def build_quote(items: list[CartItem], coupon_code: str | None = None, dine_in: bool = False) -> dict:
    restaurant_settings = await store_repo.get_restaurant_settings()
    tax_rate = restaurant_settings.get("tax_rate_percent", settings.tax_rate_percent)
    delivery_fee = restaurant_settings.get("delivery_fee", settings.delivery_fee)
    free_delivery_threshold = restaurant_settings.get("free_delivery_threshold", settings.free_delivery_threshold)
    currency = restaurant_settings.get("currency", settings.currency)
    menu = await menu_repo.get_items_by_ids([i.menu_item_id for i in items])
    lines, unavailable = [], []
    subtotal_p = 0
    for ci in items:
        mi = menu.get(ci.menu_item_id)
        if not mi or mi.deleted_at:
            unavailable.append({"menu_item_id": ci.menu_item_id, "name": "Removed dish", "reason": "no longer on the menu"})
            continue
        line_p = to_paise(mi.price) * ci.quantity
        available = mi.is_available
        if available:
            subtotal_p += line_p
        else:
            unavailable.append({"menu_item_id": mi.id, "name": mi.name, "reason": "currently unavailable"})
        lines.append({"menu_item_id": mi.id, "name": mi.name, "description": mi.description,
                      "category_id": mi.category_id, "image_url": mi.image_url, "is_vegetarian": mi.is_vegetarian,
                      "unit_price": mi.price, "quantity": ci.quantity, "line_total": to_rupees(line_p),
                      "notes": ci.notes, "is_available": available})
    discount_p, applied, coupon_msg = await evaluate_coupon(coupon_code, subtotal_p)
    taxable_p = subtotal_p - discount_p
    tax_p = int((Decimal(taxable_p) * Decimal(str(tax_rate)) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    delivery_p = (0 if dine_in or subtotal_p == 0 or subtotal_p >= to_paise(free_delivery_threshold)
                  else to_paise(delivery_fee))
    total_p = taxable_p + tax_p + delivery_p
    return {
        "items": lines, "unavailable": unavailable, "item_count": sum(l["quantity"] for l in lines if l["is_available"]),
        "subtotal": to_rupees(subtotal_p), "discount": to_rupees(discount_p), "tax": to_rupees(tax_p),
        "tax_rate_percent": tax_rate, "delivery_fee": to_rupees(delivery_p), "total": to_rupees(total_p),
        "currency": currency, "coupon_code": applied, "coupon_message": coupon_msg,
        "free_delivery_threshold": free_delivery_threshold,
    }
