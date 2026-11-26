import asyncio
import os

from bson import ObjectId

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "agent_tests")
os.environ.setdefault("JWT_SECRET", "test-only-secret")

from app.repositories import carts as carts_repo


class FakeCartsCollection:
    async def find_one_and_update(self, query, update, **kwargs):
        self.query = query
        self.update = update
        self.options = kwargs
        return {"_id": ObjectId(), **update["$setOnInsert"]}


class FakeDatabase:
    def __init__(self):
        self.carts = FakeCartsCollection()


def test_get_or_create_atomically_creates_user_cart(monkeypatch):
    database = FakeDatabase()
    monkeypatch.setattr(carts_repo, "get_db", lambda: database)
    user_id = str(ObjectId())

    cart = asyncio.run(carts_repo.get_or_create(user_id))

    assert cart.user_id == user_id
    assert cart.items == []
    assert database.carts.query == {"user_id": user_id}
    assert database.carts.options["upsert"] is True
