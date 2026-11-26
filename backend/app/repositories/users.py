from app.database.connection import get_db
from app.models.documents import User, utcnow
from app.repositories.base import oid


async def get_by_id(user_id: str) -> User | None:
    _id = oid(user_id)
    return User.from_mongo(await get_db().users.find_one({"_id": _id})) if _id else None


async def get_by_email(email: str) -> User | None:
    return User.from_mongo(await get_db().users.find_one({"email": email.lower()}))


async def create(user: User) -> User:
    result = await get_db().users.insert_one(user.to_mongo())
    user.id = str(result.inserted_id)
    return user


async def update_profile(user_id: str, fields: dict) -> None:
    fields["updated_at"] = utcnow()
    await get_db().users.update_one({"_id": oid(user_id)}, {"$set": fields})


async def count_by_role() -> dict:
    rows = await get_db().users.aggregate([{"$group": {"_id": "$role", "n": {"$sum": 1}}}]).to_list(None)
    return {r["_id"]: r["n"] for r in rows}
