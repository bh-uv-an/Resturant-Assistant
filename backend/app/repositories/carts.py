from pymongo import ReturnDocument
from bson import ObjectId
from bson.errors import InvalidId

from app.database.connection import get_db
from app.models.documents import Cart, CartItem, utcnow


def oid(value) -> ObjectId | None:
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        return None


async def get_or_create(user_id: str) -> Cart:
    initial = Cart(user_id=user_id).to_mongo()
    document = await get_db().carts.find_one_and_update(
        {"user_id": user_id},
        {"$setOnInsert": initial},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    cart = Cart.from_mongo(document)
    if cart is None:
        raise RuntimeError("Cart upsert returned no document")
    return cart


async def add_item(user_id: str, menu_item_id: str, quantity: int, notes: str = "") -> None:
    await get_or_create(user_id)
    collection = get_db().carts
    result = await collection.update_one(
        {"user_id": user_id, "items.menu_item_id": menu_item_id},
        {
            "$inc": {"items.$.quantity": quantity, "version": 1},
            "$set": {"items.$.notes": notes, "updated_at": utcnow()},
        },
    )
    if result.matched_count == 0:
        await collection.update_one(
            {"user_id": user_id},
            {
                "$push": {"items": CartItem(menu_item_id=menu_item_id, quantity=quantity, notes=notes).model_dump()},
                "$inc": {"version": 1},
                "$set": {"updated_at": utcnow()},
            },
        )


async def clamp_quantity(user_id: str, menu_item_id: str, maximum: int) -> None:
    await get_db().carts.update_one(
        {"user_id": user_id, "items.menu_item_id": menu_item_id},
        {
            "$min": {"items.$.quantity": maximum},
            "$inc": {"version": 1},
            "$set": {"updated_at": utcnow()},
        },
    )


async def set_quantity(user_id: str, menu_item_id: str, quantity: int) -> bool:
    result = await get_db().carts.update_one(
        {"user_id": user_id, "items.menu_item_id": menu_item_id},
        {
            "$set": {"items.$.quantity": quantity, "updated_at": utcnow()},
            "$inc": {"version": 1},
        },
    )
    return result.matched_count == 1


async def remove_item(user_id: str, menu_item_id: str) -> bool:
    result = await get_db().carts.update_one(
        {"user_id": user_id, "items.menu_item_id": menu_item_id},
        {
            "$pull": {"items": {"menu_item_id": menu_item_id}},
            "$inc": {"version": 1},
            "$set": {"updated_at": utcnow()},
        },
    )
    return result.modified_count == 1


async def clear(user_id: str, menu_item_ids: list[str] | None = None, session=None) -> None:
    if menu_item_ids is not None:
        if not menu_item_ids:
            return
        update = {
            "$pull": {"items": {"menu_item_id": {"$in": menu_item_ids}}},
            "$inc": {"version": 1},
            "$set": {"updated_at": utcnow()},
        }
    else:
        update = {
            "$set": {"items": [], "coupon_code": None, "updated_at": utcnow()},
            "$inc": {"version": 1},
        }
    await get_db().carts.update_one({"user_id": user_id}, update, session=session)


async def set_coupon(user_id: str, code: str | None) -> None:
    await get_or_create(user_id)
    await get_db().carts.update_one(
        {"user_id": user_id},
        {
            "$set": {"coupon_code": code, "updated_at": utcnow()},
            "$inc": {"version": 1},
        },
    )
