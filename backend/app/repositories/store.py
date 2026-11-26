from app.database.connection import get_db
from app.models.documents import Coupon, utcnow


async def get_coupon(code: str) -> Coupon | None:
    return Coupon.from_mongo(await get_db().coupons.find_one({"code": code.strip().upper()}))


async def active_coupons() -> list[Coupon]:
    now = utcnow()
    docs = await get_db().coupons.find(
        {"is_active": True, "$or": [{"valid_until": None}, {"valid_until": {"$gte": now}}]}).to_list(50)
    return [Coupon.from_mongo(d) for d in docs]


async def increment_coupon_usage(code: str, session=None) -> None:
    await get_db().coupons.update_one({"code": code}, {"$inc": {"usage_count": 1}}, session=session)


async def get_restaurant_settings() -> dict:
    doc = await get_db().restaurant_settings.find_one({"_id": "main"}) or {}
    doc.pop("_id", None)
    return doc
