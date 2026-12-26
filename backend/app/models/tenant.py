from datetime import datetime
from typing import Literal, Optional

from bson import ObjectId
from pydantic import BaseModel, BeforeValidator, Field
from typing import Annotated, Any

from app.models.documents import utcnow


def _object_id_to_str(value: Any) -> Any:
    return str(value) if isinstance(value, ObjectId) else value


class Tenant(BaseModel):
    id: Optional[Annotated[str, BeforeValidator(_object_id_to_str)]] = Field(default=None, alias="_id")
    slug: str
    name: str
    database_name: str
    primary_admin_email: Optional[str] = None
    is_active: bool = True
    plan: Literal["starter", "growth", "enterprise"] = "starter"
    subscription_status: Literal["trial", "active", "past_due", "cancelled"] = "trial"
    subscription_ends_at: Optional[datetime] = None
    tax_rate_percent: float = 5
    currency: str = "INR"
    razorpay_key_id: Optional[str] = None
    razorpay_key_secret_encrypted: Optional[str] = None
    razorpay_webhook_secret_encrypted: Optional[str] = None
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}

    @classmethod
    def from_mongo(cls, doc: dict | None):
        return cls.model_validate(doc) if doc else None

    def to_public(self) -> dict:
        return {"slug": self.slug, "name": self.name}

    def to_admin(self, usage: dict | None = None) -> dict:
        return {
            "slug": self.slug,
            "name": self.name,
            "primary_admin_email": self.primary_admin_email,
            "is_active": self.is_active,
            "plan": self.plan,
            "subscription_status": self.subscription_status,
            "subscription_ends_at": self.subscription_ends_at,
            "created_at": self.created_at,
            "usage": usage or {},
        }
