import asyncio
import hashlib
import hmac
import os
from contextlib import asynccontextmanager

from bson import ObjectId
import pytest

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "agent_tests")
os.environ.setdefault("JWT_SECRET", "test-only-secret")

from app.core.error import ConflictError
from app.models.documents import Cart, CartItem, MenuItem, Payment, RestaurantTable, User
from app.models.tenant import Tenant
from app.services import order_service, payment_service, pricing, table_service
from app.services import tenant_service


def test_tenant_registry_uses_database_id_but_public_payload_hides_it():
    tenant_id = ObjectId()
    tenant = Tenant.from_mongo({
        "_id": tenant_id,
        "slug": "harbor-cafe",
        "name": "Harbor Cafe",
        "database_name": "agentic_restaurant_harbor_cafe",
        "razorpay_key_secret_encrypted": "not-public",
    })

    assert tenant.id == str(tenant_id)
    assert tenant.to_public() == {"slug": "harbor-cafe", "name": "Harbor Cafe"}


def test_table_qr_token_requires_valid_signature_and_active_version(monkeypatch):
    table = RestaurantTable(id=str(ObjectId()), table_number="A1")

    async def get_table(table_id):
        return table if table_id == table.id else None

    monkeypatch.setattr(table_service.tables_repo, "get", get_table)
    token = table_service.qr_token(table.id, table.qr_version)

    assert asyncio.run(table_service.resolve_qr_token(token)) == table
    assert asyncio.run(table_service.resolve_qr_token(token + "bad")) is None

    table.qr_version += 1
    assert asyncio.run(table_service.resolve_qr_token(token)) is None


def test_tenant_scoped_table_qr_cannot_be_replayed_for_another_hotel(monkeypatch):
    table = RestaurantTable(id=str(ObjectId()), table_number="A1")
    tenant_a = Tenant(id="a" * 24, slug="hotel-a", name="Hotel A", database_name="hotel_a")
    tenant_b = Tenant(id="b" * 24, slug="hotel-b", name="Hotel B", database_name="hotel_b")
    active_tenant = [tenant_a]

    async def get_table(_table_id):
        return table

    monkeypatch.setattr(table_service, "current_tenant", lambda: active_tenant[0])
    monkeypatch.setattr(table_service.tables_repo, "get", get_table)
    token = table_service.qr_token(table.id, table.qr_version)

    assert asyncio.run(table_service.resolve_qr_token(token)) == table
    active_tenant[0] = tenant_b
    assert asyncio.run(table_service.resolve_qr_token(token)) is None


def test_dine_in_quote_omits_delivery_fee(monkeypatch):
    item = MenuItem(
        id=str(ObjectId()), name="Test dish", slug="test-dish", category_id=str(ObjectId()),
        description="A test dish", price=100, is_available=True)

    async def get_items(_ids):
        return {item.id: item}

    async def get_settings():
        return {}

    monkeypatch.setattr(pricing.menu_repo, "get_items_by_ids", get_items)
    monkeypatch.setattr(pricing.store_repo, "get_restaurant_settings", get_settings)
    monkeypatch.setattr(pricing.settings, "delivery_fee", 40)
    monkeypatch.setattr(pricing.settings, "free_delivery_threshold", 499)
    cart_item = CartItem(menu_item_id=item.id, quantity=1)

    delivery = asyncio.run(pricing.build_quote([cart_item]))
    dine_in = asyncio.run(pricing.build_quote([cart_item], dine_in=True))

    assert delivery["delivery_fee"] == 40
    assert dine_in["delivery_fee"] == 0
    assert dine_in["total"] == 105


def test_razorpay_verification_rejects_bad_signature(monkeypatch):
    user_id = "guest_test_user"
    order = type("Order", (), {
        "id": str(ObjectId()),
        "user_id": user_id,
        "order_number": "ORD-100001",
        "total": 100,
        "currency": "INR",
        "payment_method": "razorpay",
        "fulfillment_type": "dine_in",
        "payment_status": "pending",
        "status": "PENDING",
    })()
    payment = Payment(
        order_id=order.id, order_number=order.order_number, user_id=user_id, amount=100,
        method="razorpay", gateway_order_id="order_gateway")
    user = User(id=user_id, email="guest@guest.invalid", name="Guest", password_hash="", is_guest=True)

    async def get_order_for(_user, _number):
        return order

    async def get_payment(_order_id):
        return payment

    async def mark_paid(*_args):
        raise AssertionError("Invalid signatures must not mark payment as paid")

    monkeypatch.setattr(payment_service.settings, "razorpay_key_id", "key")
    monkeypatch.setattr(payment_service.settings, "razorpay_key_secret", "secret")
    monkeypatch.setattr(payment_service, "get_order_for", get_order_for)
    monkeypatch.setattr(payment_service.orders_repo, "payment_for_order", get_payment)
    monkeypatch.setattr(payment_service.orders_repo, "mark_payment_paid", mark_paid)

    with pytest.raises(ConflictError, match="signature verification failed"):
        asyncio.run(payment_service.verify_razorpay_payment(
            user, order.order_number, "order_gateway", "payment_gateway", "invalid"))


def test_razorpay_verification_marks_matching_payment_paid(monkeypatch):
    user_id = "guest_test_user"
    order = type("Order", (), {
        "id": str(ObjectId()),
        "user_id": user_id,
        "order_number": "ORD-100002",
        "total": 100,
        "currency": "INR",
        "payment_method": "razorpay",
        "fulfillment_type": "dine_in",
        "payment_status": "pending",
        "status": "PENDING",
    })()
    payment = Payment(
        order_id=order.id, order_number=order.order_number, user_id=user_id, amount=100,
        method="razorpay", gateway_order_id="order_gateway")
    user = User(id=user_id, email="guest@guest.invalid", name="Guest", password_hash="", is_guest=True)
    marked = []

    async def get_order_for(_user, _number):
        return order

    async def get_payment(_order_id):
        return payment

    async def mark_paid(order_id, gateway_order_id, payment_id):
        marked.append((order_id, gateway_order_id, payment_id))
        return True

    class GatewayResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"order_id": "order_gateway", "amount": 10000, "currency": "INR", "status": "captured"}

    class GatewayClient:
        def __init__(self, timeout):
            assert timeout == 15

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, _url, auth):
            assert auth == ("key", "secret")
            return GatewayResponse()

    monkeypatch.setattr(payment_service.settings, "razorpay_key_id", "key")
    monkeypatch.setattr(payment_service.settings, "razorpay_key_secret", "secret")
    monkeypatch.setattr(payment_service, "get_order_for", get_order_for)
    monkeypatch.setattr(payment_service.orders_repo, "payment_for_order", get_payment)
    monkeypatch.setattr(payment_service.orders_repo, "mark_payment_paid", mark_paid)
    monkeypatch.setattr(payment_service.httpx, "AsyncClient", GatewayClient)
    signature = hmac.new(b"secret", b"order_gateway|payment_gateway", hashlib.sha256).hexdigest()

    result = asyncio.run(payment_service.verify_razorpay_payment(
        user, order.order_number, "order_gateway", "payment_gateway", signature))

    assert result == {"ok": True, "payment_status": "paid"}
    assert marked == [(order.id, "order_gateway", "payment_gateway")]


def test_upi_qr_storage_is_isolated_by_tenant_database(monkeypatch):
    class Collection:
        def __init__(self):
            self.document = None

        async def replace_one(self, _query, document, upsert):
            assert upsert
            self.document = document

    class Database:
        def __init__(self):
            self.payment_qrs = Collection()

    databases = {"hotel_a": Database(), "hotel_b": Database()}

    monkeypatch.setattr(tenant_service, "get_client", lambda: databases)
    tenant_a = Tenant(slug="hotel-a", name="Hotel A", database_name="hotel_a")
    tenant_b = Tenant(slug="hotel-b", name="Hotel B", database_name="hotel_b")

    asyncio.run(tenant_service.set_upi_qr(tenant_a, b"hotel-a-image", "image/png"))

    assert databases["hotel_a"].payment_qrs.document["image"] == b"hotel-a-image"
    assert databases["hotel_b"].payment_qrs.document is None


def test_upi_qr_upload_accepts_only_supported_raster_signatures():
    assert tenant_service.upi_qr_content_type(b"\x89PNG\r\n\x1a\nimage") == "image/png"
    assert tenant_service.upi_qr_content_type(b"\xff\xd8\xffimage") == "image/jpeg"
    assert tenant_service.upi_qr_content_type(b"RIFF1234WEBPimage") == "image/webp"
    assert tenant_service.upi_qr_content_type(b"<svg></svg>") is None


def test_payment_document_omits_unset_gateway_ids_for_sparse_unique_index():
    payment = Payment(
        order_id=str(ObjectId()), order_number="ORD-100005", user_id=str(ObjectId()), amount=100)

    document = payment.to_mongo()

    assert "gateway_order_id" not in document
    assert "gateway_payment_id" not in document


def test_staff_confirmation_marks_upi_payment_paid(monkeypatch):
    order = type("Order", (), {
        "id": str(ObjectId()),
        "order_number": "ORD-100003",
        "payment_method": "upi_qr",
        "fulfillment_type": "dine_in",
        "status": "PENDING",
        "payment_status": "pending",
    })()
    actor = User(
        id=str(ObjectId()), email="staff@example.com", name="Staff",
        password_hash="", role="admin")
    changes = []

    async def get_order(_order_number):
        return order

    async def update_payment_status(order_id, status):
        changes.append(("payment", order_id, status))

    async def update_order_payment_status(order_id, status):
        changes.append(("order", order_id, status))

    async def add_audit(_actor_id, _actor_role, _action, _entity, _entity_id, details):
        changes.append(("audit", details["method"]))

    monkeypatch.setattr(payment_service.orders_repo, "get", get_order)
    monkeypatch.setattr(payment_service.orders_repo, "update_payment_status", update_payment_status)
    monkeypatch.setattr(payment_service.orders_repo, "update_order_payment_status", update_order_payment_status)
    monkeypatch.setattr(payment_service.logs_repo, "add_audit", add_audit)

    result = asyncio.run(payment_service.mark_staff_payment_received(actor, order.order_number))

    assert result == {"ok": True, "payment_status": "paid"}
    assert ("payment", order.id, "paid") in changes
    assert ("order", order.id, "paid") in changes
    assert ("audit", "upi_qr") in changes


def test_new_upi_order_stays_pending_until_staff_confirms(monkeypatch):
    user_id = "guest_upi_test"
    table = RestaurantTable(id=str(ObjectId()), table_number="A1")
    item_id = str(ObjectId())
    cart = Cart(user_id=user_id, items=[CartItem(menu_item_id=item_id, quantity=1)])
    user = User(
        id=user_id, email="guest@guest.invalid", name="Guest", password_hash="",
        is_guest=True, dine_in_table_id=table.id, dine_in_table_number=table.table_number)
    quote = {
        "unavailable": [],
        "items": [{
            "menu_item_id": item_id, "name": "Test dish", "description": "Test",
            "category_id": str(ObjectId()), "is_vegetarian": True, "unit_price": 100,
            "quantity": 1, "line_total": 100, "notes": "",
        }],
        "subtotal": 100, "discount": 0, "tax": 5, "tax_rate_percent": 5,
        "delivery_fee": 0, "total": 105, "coupon_code": None,
    }
    saved = {}

    async def no_existing_order(_user_id, _key):
        return None

    async def get_table(_table_id):
        return table

    async def has_qr():
        return True

    async def get_cart(_user_id):
        return cart

    async def build_quote(*_args, **_kwargs):
        return quote

    async def insert_order(order, _session):
        order.id = str(ObjectId())
        saved["order"] = order
        return order

    async def insert_payment(payment, _session):
        saved["payment"] = payment

    async def noop(*_args, **_kwargs):
        return None

    async def next_order_number(_session):
        return "ORD-100004"

    async def get_categories():
        return {}

    @asynccontextmanager
    async def no_transaction():
        yield None

    monkeypatch.setattr(order_service.orders_repo, "get_by_idempotency", no_existing_order)
    monkeypatch.setattr(order_service.tables_repo, "get", get_table)
    monkeypatch.setattr(order_service.tenant_service, "has_upi_qr", has_qr)
    monkeypatch.setattr(order_service.carts_repo, "get_or_create", get_cart)
    monkeypatch.setattr(order_service, "build_quote", build_quote)
    monkeypatch.setattr(order_service, "category_map", get_categories)
    monkeypatch.setattr(order_service.orders_repo, "next_order_number", next_order_number)
    monkeypatch.setattr(order_service.orders_repo, "insert", insert_order)
    monkeypatch.setattr(order_service.orders_repo, "insert_payment", insert_payment)
    monkeypatch.setattr(order_service.carts_repo, "clear", noop)
    monkeypatch.setattr(order_service.logs_repo, "add_audit", noop)
    monkeypatch.setattr(order_service, "transaction", no_transaction)

    order, created = asyncio.run(order_service.place_order(
        user, "upi-order-key-001", None, None, payment_method="upi_qr"))

    assert created is True
    assert order.payment_status == "pending"
    assert saved["payment"].status == "pending"
