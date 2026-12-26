"""Server-built UI blocks for the chat widget. Values come from the database, never from the LLM."""


def dish_cards(items: list[dict], title: str | None = None) -> dict:
    keys = ("id", "name", "price", "image_url", "description", "is_vegetarian", "is_vegan", "spice_label",
            "is_available", "category")
    return {"type": "dish_cards", "title": title, "items": [{k: i.get(k) for k in keys} for i in items[:8]]}


def cart_block(cart: dict) -> dict:
    keys = ("items", "subtotal", "discount", "tax", "tax_rate_percent", "delivery_fee", "total", "coupon_code",
            "item_count", "unavailable")
    return {"type": "cart", "cart": {k: cart.get(k) for k in keys}}


def order_block(order: dict) -> dict:
    keys = ("id", "order_number", "status", "total", "subtotal", "tax", "discount", "delivery_fee", "items",
            "created_at", "status_history")
    return {"type": "order", "order": {k: order.get(k) for k in keys}}


def confirmation_block(cart: dict, token: str, address: str | None, phone: str | None,
                       dine_in: bool = False) -> dict:
    return {"type": "order_confirmation", "token": token, "cart": cart_block(cart)["cart"],
            "delivery_address": address, "phone": phone, "dine_in": dine_in}


def orders_list_block(orders: list[dict]) -> dict:
    return {"type": "orders", "orders": [{k: o.get(k) for k in ("order_number", "status", "total", "created_at")}
                                         for o in orders[:10]]}
