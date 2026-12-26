from pymongo import ReturnDocument

from app.database.connection import get_db
from app.models.documents import RestaurantTable
from app.repositories.base import oid


async def create(table: RestaurantTable) -> RestaurantTable:
    result = await get_db().tables.insert_one(table.to_mongo())
    table.id = str(result.inserted_id)
    return table


async def get(table_id: str) -> RestaurantTable | None:
    _id = oid(table_id)
    if not _id:
        return None
    return RestaurantTable.from_mongo(await get_db().tables.find_one({"_id": _id}))


async def list_all() -> list[RestaurantTable]:
    docs = await get_db().tables.find({}).sort("table_number", 1).to_list(500)
    return [RestaurantTable.from_mongo(doc) for doc in docs]


async def set_active(table_id: str, is_active: bool) -> RestaurantTable | None:
    _id = oid(table_id)
    if not _id:
        return None
    doc = await get_db().tables.find_one_and_update(
        {"_id": _id}, {"$set": {"is_active": is_active}}, return_document=ReturnDocument.AFTER)
    return RestaurantTable.from_mongo(doc)


async def rotate_qr(table_id: str) -> RestaurantTable | None:
    _id = oid(table_id)
    if not _id:
        return None
    doc = await get_db().tables.find_one_and_update(
        {"_id": _id}, {"$inc": {"qr_version": 1}}, return_document=ReturnDocument.AFTER)
    return RestaurantTable.from_mongo(doc)
