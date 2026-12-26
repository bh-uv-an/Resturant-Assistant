from datetime import datetime
from typing import Annotated, Any, Optional

from bson import ObjectId
from pydantic import BaseModel, BeforeValidator, Field

from app.models.documents import utcnow


def _object_id_to_str(value: Any) -> Any:
    return str(value) if isinstance(value, ObjectId) else value


class PlatformAdmin(BaseModel):
    id: Optional[Annotated[str, BeforeValidator(_object_id_to_str)]] = Field(default=None, alias="_id")
    email: str
    name: str
    password_hash: str
    is_active: bool = True
    created_at: datetime = Field(default_factory=utcnow)

    model_config = {"populate_by_name": True}

    @classmethod
    def from_mongo(cls, doc: dict | None):
        return cls.model_validate(doc) if doc else None

    def public(self) -> dict:
        return {"id": self.id, "email": self.email, "name": self.name}
