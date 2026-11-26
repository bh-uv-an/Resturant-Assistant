from datetime import datetime

from pymongo import ReturnDocument

from app.database.connection import get_db
from app.models.documents import Order, Payment, StatusEvent, utcnow
from app.repositories.base import oid


async def next_order_number(session=None) -> str:
    doc = await get_db().counters.find_one_and_update(
        {"_id": "order_number"}, {"$inc": {"seq": 1}}, upsert=True,
        return_document=ReturnDocument.AFTER, session=session)
    return f"ORD-{100000 + doc['seq']}"


async def insert(order: Order, session=None) -> Order:
    res = await get_db().orders.insert_one(order.to_mongo(), session=session)
    order.id = str(res.inserted_id)
    return order


async def insert_payment(payment: Payment, session=None) -> None:
    await get_db().payments.insert_one(payment.to_mongo(), session=session)


async def get_by_idempotency(user_id: str, key: str) -> Order | None:
    return Order.from_mongo(await get_db().orders.find_one({"user_id": user_id, "idempotency_key": key}))


async def get(value: str) -> Order | None:
    _id = oid(value)
    query = {"_id": _id} if _id else {"order_number": value.strip().upper()}
    return Order.from_mongo(await get_db().orders.find_one(query))


async def list_for_user(user_id: str, limit: int = 50, skip: int = 0) -> list[Order]:
    docs = await get_db().orders.find({"user_id": user_id}).sort("created_at", -1).skip(skip).to_list(limit)
    return [Order.from_mongo(d) for d in docs]


async def list_all(status: str | None = None, source: str | None = None, search: str | None = None,
                   limit: int = 50, skip: int = 0) -> tuple[list[Order], int]:
    query: dict = {}
    if status:
        query["status"] = status
    if source:
        query["source"] = source
    if search:
        query["order_number"] = search.strip().upper()
    coll = get_db().orders
    docs = await coll.find(query).sort("created_at", -1).skip(skip).to_list(limit)
    return [Order.from_mongo(d) for d in docs], await coll.count_documents(query)


async def transition_status(order_id: str, expected: list[str], new_status: str, by: str, note: str = "",
                            extra: dict | None = None) -> Order | None:
    """Compare-and-set status change; returns None if the order was not in an expected state."""
    event = StatusEvent(status=new_status, by=by, note=note).model_dump()
    fields = {"status": new_status, "updated_at": utcnow(), **(extra or {})}
    doc = await get_db().orders.find_one_and_update(
        {"_id": oid(order_id), "status": {"$in": expected}},
        {"$set": fields, "$push": {"status_history": event}}, return_document=ReturnDocument.AFTER)
    return Order.from_mongo(doc)


async def update_payment_status(order_id: str, status: str) -> None:
    await get_db().payments.update_one({"order_id": order_id}, {"$set": {"status": status, "updated_at": utcnow()}})


async def aggregate(pipeline: list[dict]) -> list[dict]:
    return await get_db().orders.aggregate(pipeline).to_list(None)


async def count(query: dict) -> int:
    return await get_db().orders.count_documents(query)


async def item_frequency_for_user(user_id: str, limit: int = 5) -> list[dict]:
    return await aggregate([
        {"$match": {"user_id": user_id, "status": {"$ne": "CANCELLED"}}},
        {"$unwind": "$items"},
        {"$group": {"_id": "$items.menu_item_id", "name": {"$first": "$items.name"}, "qty": {"$sum": "$items.quantity"}}},
        {"$sort": {"qty": -1}}, {"$limit": limit}])


def since_filter(start: datetime) -> dict:
    return {"created_at": {"$gte": start}}
