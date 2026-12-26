from datetime import datetime, timezone
from typing import Annotated, Any, Literal, Optional

from bson import ObjectId
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _to_str(value: Any) -> Any:
    return str(value) if isinstance(value, ObjectId) else value


PyObjectId = Annotated[str, BeforeValidator(_to_str)]

OrderStatus = Literal["PENDING", "CONFIRMED", "PREPARING", "READY", "OUT_FOR_DELIVERY", "DELIVERED", "SERVED", "CANCELLED"]
ORDER_STATUSES = ["PENDING", "CONFIRMED", "PREPARING", "READY", "OUT_FOR_DELIVERY", "DELIVERED", "SERVED", "CANCELLED"]
ORDER_TRANSITIONS: dict[str, set[str]] = {
    "PENDING": {"CONFIRMED", "CANCELLED"},
    "CONFIRMED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"READY", "CANCELLED"},
    "READY": {"OUT_FOR_DELIVERY", "DELIVERED", "SERVED"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "DELIVERED": set(),
    "SERVED": set(),
    "CANCELLED": set(),
}
CUSTOMER_CANCELLABLE = {"PENDING", "CONFIRMED"}
ACTIVE_STATUSES = ["PENDING", "CONFIRMED", "PREPARING", "READY", "OUT_FOR_DELIVERY"]


class BaseDocument(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    id: Optional[PyObjectId] = Field(default=None, alias="_id")
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    @classmethod
    def from_mongo(cls, doc: dict | None):
        return cls.model_validate(doc) if doc else None

    def to_mongo(self) -> dict:
        data = self.model_dump(by_alias=True, exclude={"id"})
        if self.id:
            data["_id"] = ObjectId(self.id)
        return data

    def to_api(self, **kwargs) -> dict:
        return self.model_dump(mode="json", **kwargs)


class Role(BaseDocument):
    name: str
    description: str = ""
    permissions: list[str] = []


class User(BaseDocument):
    email: str
    name: str
    password_hash: str
    role: str = "customer"
    phone: Optional[str] = None
    default_address: Optional[str] = None
    is_active: bool = True
    deleted_at: Optional[datetime] = None
    is_guest: bool = False
    dine_in_table_id: Optional[str] = None
    dine_in_table_number: Optional[str] = None

    def public(self) -> dict:
        data = self.to_api(exclude={"password_hash", "deleted_at"})
        if self.is_guest:
            data.pop("email", None)
        return data


class RestaurantTable(BaseDocument):
    table_number: str
    qr_version: int = 1
    is_active: bool = True


class Category(BaseDocument):
    name: str
    slug: str
    description: str = ""
    sort_order: int = 0
    is_active: bool = True
    deleted_at: Optional[datetime] = None


class Ingredient(BaseModel):
    name: str
    is_allergen: bool = False


class Nutrition(BaseModel):
    calories_kcal: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    verified: bool = False


class MenuItem(BaseDocument):
    name: str
    slug: str
    category_id: PyObjectId
    description: str
    price: float
    image_url: Optional[str] = None
    is_vegetarian: bool = False
    is_vegan: bool = False
    dietary_tags: list[str] = []
    spice_level: int = 1
    ingredients: list[Ingredient] = []
    allergens: list[str] = []
    allergen_info_verified: bool = False
    nutrition: Optional[Nutrition] = None
    preparation: str = ""
    serving_size: str = ""
    prep_time_minutes: int = 20
    tags: list[str] = []
    is_available: bool = True
    is_featured: bool = False
    deleted_at: Optional[datetime] = None


class CartItem(BaseModel):
    menu_item_id: PyObjectId
    quantity: int
    notes: str = ""


class Cart(BaseDocument):
    user_id: PyObjectId
    items: list[CartItem] = []
    coupon_code: Optional[str] = None
    version: int = 0


class OrderItem(BaseModel):
    menu_item_id: PyObjectId
    name: str
    description: str = ""
    category_name: str = ""
    is_vegetarian: bool = False
    unit_price: float
    quantity: int
    line_total: float
    notes: str = ""


class StatusEvent(BaseModel):
    status: str
    at: datetime = Field(default_factory=utcnow)
    by: str = "system"
    note: str = ""


class Order(BaseDocument):
    order_number: str
    user_id: PyObjectId
    customer_name: str = ""
    items: list[OrderItem]
    subtotal: float
    discount: float = 0
    tax: float
    tax_rate_percent: float
    delivery_fee: float = 0
    total: float
    currency: str = "INR"
    coupon_code: Optional[str] = None
    fulfillment_type: Literal["delivery", "dine_in"] = "delivery"
    table_id: Optional[str] = None
    table_number: Optional[str] = None
    status: OrderStatus = "PENDING"
    status_history: list[StatusEvent] = []
    source: Literal["web", "agent"] = "web"
    idempotency_key: str
    delivery_address: str = ""
    phone: str = ""
    notes: str = ""
    payment_method: str = "cash_on_delivery"
    payment_status: str = "pending"
    cancel_reason: Optional[str] = None


class Payment(BaseDocument):
    order_id: PyObjectId
    order_number: str
    user_id: PyObjectId
    amount: float
    currency: str = "INR"
    method: str = "cash_on_delivery"
    status: str = "pending"
    provider: str = "manual"
    gateway_order_id: Optional[str] = None
    gateway_payment_id: Optional[str] = None

    def to_mongo(self) -> dict:
        data = super().to_mongo()
        if self.gateway_order_id is None:
            data.pop("gateway_order_id")
        if self.gateway_payment_id is None:
            data.pop("gateway_payment_id")
        return data


class Coupon(BaseDocument):
    code: str
    description: str
    kind: Literal["percent", "flat"]
    value: float
    max_discount: Optional[float] = None
    min_subtotal: float = 0
    is_active: bool = True
    valid_until: Optional[datetime] = None
    usage_count: int = 0


class PendingConfirmation(BaseModel):
    token: str
    cart_hash: str
    turn_id: str
    total: float
    delivery_address: Optional[str] = None
    phone: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow)


class ChatSession(BaseDocument):
    user_id: PyObjectId
    title: str = "New conversation"
    message_count: int = 0
    last_message_at: datetime = Field(default_factory=utcnow)
    pending_confirmation: Optional[PendingConfirmation] = None
    locked_until: Optional[datetime] = None
    deleted_at: Optional[datetime] = None


class ChatMessage(BaseDocument):
    session_id: PyObjectId
    user_id: PyObjectId
    role: Literal["user", "assistant"]
    content: str
    ui_blocks: list[dict] = []
    tool_calls: list[dict] = []
    error: bool = False


class ToolExecutionLog(BaseDocument):
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    user_role: Optional[str] = None
    tool_name: str
    arguments: dict = {}
    status: Literal["success", "error", "denied"]
    result_summary: str = ""
    error: Optional[str] = None
    latency_ms: float = 0
    provider: Optional[str] = None


class AuditLog(BaseDocument):
    actor_id: Optional[str] = None
    actor_role: Optional[str] = None
    action: str
    entity: str
    entity_id: Optional[str] = None
    details: dict = {}
