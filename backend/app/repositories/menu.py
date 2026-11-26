import re

from app.database.connection import get_db
from app.models.documents import Category, MenuItem, utcnow
from app.repositories.base import oid

NOT_DELETED = {"deleted_at": None}


async def list_categories(include_inactive: bool = False) -> list[Category]:
    query = dict(NOT_DELETED)
    if not include_inactive:
        query["is_active"] = True
    docs = await get_db().categories.find(query).sort([("sort_order", 1), ("name", 1)]).to_list(200)
    return [Category.from_mongo(d) for d in docs]


async def get_category(value: str) -> Category | None:
    _id = oid(value)
    query = {"_id": _id} if _id else {"$or": [{"slug": value.lower()}, {"name": re.compile(f"^{re.escape(value)}$", re.I)}]}
    return Category.from_mongo(await get_db().categories.find_one({**query, **NOT_DELETED}))


async def create_category(cat: Category) -> Category:
    res = await get_db().categories.insert_one(cat.to_mongo())
    cat.id = str(res.inserted_id)
    return cat


async def update_category(cat_id: str, fields: dict) -> Category | None:
    fields["updated_at"] = utcnow()
    await get_db().categories.update_one({"_id": oid(cat_id), **NOT_DELETED}, {"$set": fields})
    return await get_category(cat_id)


async def soft_delete_category(cat_id: str) -> bool:
    res = await get_db().categories.update_one({"_id": oid(cat_id), **NOT_DELETED}, {"$set": {"deleted_at": utcnow()}})
    return res.modified_count == 1


async def list_items(*, category_id: str | None = None, available_only: bool = False, vegetarian: bool | None = None,
                     vegan: bool | None = None, min_price: float | None = None, max_price: float | None = None,
                     search: str | None = None, dietary_tag: str | None = None, max_spice: int | None = None,
                     limit: int = 200) -> list[MenuItem]:
    query: dict = dict(NOT_DELETED)
    if category_id:
        query["category_id"] = category_id
    if available_only:
        query["is_available"] = True
    if vegetarian is not None:
        query["is_vegetarian"] = vegetarian
    if vegan:
        query["is_vegan"] = True
    if dietary_tag:
        query["dietary_tags"] = dietary_tag
    if max_spice is not None:
        query["spice_level"] = {"$lte": max_spice}
    if min_price is not None or max_price is not None:
        query["price"] = {k: v for k, v in (("$gte", min_price), ("$lte", max_price)) if v is not None}
    if search:
        rx = re.compile(re.escape(search.strip()), re.I)
        query["$or"] = [{"name": rx}, {"description": rx}, {"tags": rx}, {"ingredients.name": rx}]
    docs = await get_db().menu_items.find(query).sort([("is_featured", -1), ("name", 1)]).to_list(limit)
    return [MenuItem.from_mongo(d) for d in docs]


async def get_item(value: str, include_deleted: bool = False) -> MenuItem | None:
    _id = oid(value)
    query = {"_id": _id} if _id else {"slug": value.lower()}
    if not include_deleted:
        query.update(NOT_DELETED)
    return MenuItem.from_mongo(await get_db().menu_items.find_one(query))


async def get_items_by_ids(ids: list[str]) -> dict[str, MenuItem]:
    oids = [o for o in (oid(i) for i in ids) if o]
    docs = await get_db().menu_items.find({"_id": {"$in": oids}}).to_list(len(oids) or 1)
    return {str(d["_id"]): MenuItem.from_mongo(d) for d in docs}


async def find_by_name(name: str) -> list[MenuItem]:
    rx = re.compile(re.escape(name.strip()), re.I)
    docs = await get_db().menu_items.find({"name": rx, **NOT_DELETED}).to_list(10)
    return [MenuItem.from_mongo(d) for d in docs]


async def all_names() -> list[tuple[str, str]]:
    docs = await get_db().menu_items.find(NOT_DELETED, {"name": 1}).to_list(1000)
    return [(str(d["_id"]), d["name"]) for d in docs]


async def create_item(item: MenuItem) -> MenuItem:
    res = await get_db().menu_items.insert_one(item.to_mongo())
    item.id = str(res.inserted_id)
    return item


async def update_item(item_id: str, fields: dict) -> MenuItem | None:
    fields["updated_at"] = utcnow()
    await get_db().menu_items.update_one({"_id": oid(item_id), **NOT_DELETED}, {"$set": fields})
    return await get_item(item_id)


async def soft_delete_item(item_id: str) -> bool:
    res = await get_db().menu_items.update_one(
        {"_id": oid(item_id), **NOT_DELETED}, {"$set": {"deleted_at": utcnow(), "is_available": False}})
    return res.modified_count == 1


async def count_items() -> int:
    return await get_db().menu_items.count_documents(NOT_DELETED)
