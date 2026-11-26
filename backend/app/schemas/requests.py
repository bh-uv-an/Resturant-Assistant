from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.models.documents import Ingredient, Nutrition


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=80)
    phone: str | None = Field(None, max_length=20)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    phone: str | None = Field(None, max_length=20)
    default_address: str | None = Field(None, max_length=300)


class CartItemAdd(BaseModel):
    menu_item_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(1, ge=1, le=20)
    notes: str = Field("", max_length=200)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=0, le=20)


class CouponRequest(BaseModel):
    code: str | None = Field(None, max_length=30)


class PlaceOrderRequest(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=100)
    delivery_address: str | None = Field(None, max_length=300)
    phone: str | None = Field(None, max_length=20)
    notes: str = Field("", max_length=300)
    source: Literal["web", "agent"] = "web"


class CancelRequest(BaseModel):
    reason: str = Field("", max_length=200)


class StatusUpdate(BaseModel):
    status: Literal["CONFIRMED", "PREPARING", "READY", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED"]
    note: str = Field("", max_length=200)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = Field(None, max_length=64)


class MenuItemCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    category_id: str
    description: str = Field(min_length=5, max_length=1000)
    price: float = Field(gt=0, le=10000)
    image_url: str | None = Field(None, max_length=500)
    is_vegetarian: bool = False
    is_vegan: bool = False
    dietary_tags: list[str] = []
    spice_level: int = Field(1, ge=0, le=3)
    ingredients: list[Ingredient] = []
    allergens: list[str] = []
    allergen_info_verified: bool = False
    nutrition: Nutrition | None = None
    preparation: str = Field("", max_length=1000)
    serving_size: str = Field("", max_length=60)
    prep_time_minutes: int = Field(20, ge=1, le=180)
    tags: list[str] = []
    is_available: bool = True
    is_featured: bool = False


class MenuItemUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=100)
    category_id: str | None = None
    description: str | None = Field(None, min_length=5, max_length=1000)
    price: float | None = Field(None, gt=0, le=10000)
    image_url: str | None = Field(None, max_length=500)
    is_vegetarian: bool | None = None
    is_vegan: bool | None = None
    dietary_tags: list[str] | None = None
    spice_level: int | None = Field(None, ge=0, le=3)
    ingredients: list[Ingredient] | None = None
    allergens: list[str] | None = None
    allergen_info_verified: bool | None = None
    nutrition: Nutrition | None = None
    preparation: str | None = Field(None, max_length=1000)
    serving_size: str | None = Field(None, max_length=60)
    prep_time_minutes: int | None = Field(None, ge=1, le=180)
    tags: list[str] | None = None
    is_available: bool | None = None
    is_featured: bool | None = None


class AvailabilityUpdate(BaseModel):
    is_available: bool


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    description: str = Field("", max_length=300)
    sort_order: int = Field(0, ge=0, le=999)


class CategoryUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=60)
    description: str | None = Field(None, max_length=300)
    sort_order: int | None = Field(None, ge=0, le=999)
    is_active: bool | None = None
