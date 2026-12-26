import uuid

from fastapi import APIRouter, Depends
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.deps import require_permission
from app.core.error import ConflictError, NotFoundError, UnauthorizedError, ValidationFailed
from app.core.rate_limit import rate_limit
from app.core.security import ROLE_CUSTOMER, create_guest_access_token
from app.models.documents import RestaurantTable, User
from app.repositories import tables as tables_repo
from app.schemas.requests import GuestSessionRequest, TableActiveUpdate, TableCreate
from app.services import table_service

router = APIRouter(tags=["tables"])
manage_tables = require_permission("tables:manage")


@router.post("/dine-in/session", summary="Start an anonymous guest session from a table QR code",
             dependencies=[Depends(rate_limit("guest", settings.auth_rate_limit_per_minute))])
async def create_guest_session(body: GuestSessionRequest):
    table = await table_service.resolve_qr_token(body.qr_token)
    if not table:
        raise UnauthorizedError("This table QR code is invalid or inactive. Ask staff for help.")
    guest_id = f"guest_{uuid.uuid4().hex}"
    token = create_guest_access_token(guest_id, table.id, table.qr_version)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": guest_id, "name": "Dine-in Guest", "role": ROLE_CUSTOMER, "is_guest": True,
                 "dine_in_table_id": table.id, "dine_in_table_number": table.table_number},
        "table": {"id": table.id, "table_number": table.table_number},
    }


@router.get("/admin/tables", summary="List tables and their QR URLs")
async def list_tables(_: User = Depends(manage_tables)):
    return [table_service.admin_table_payload(table) for table in await tables_repo.list_all()]


@router.post("/admin/tables", status_code=201, summary="Create a table and its QR URL")
async def create_table(body: TableCreate, _: User = Depends(manage_tables)):
    table_number = body.table_number.strip().upper()
    if not table_number:
        raise ValidationFailed("Table number is required")
    try:
        table = await tables_repo.create(RestaurantTable(table_number=table_number))
    except DuplicateKeyError:
        raise ConflictError("A table with that number already exists")
    return table_service.admin_table_payload(table)


@router.patch("/admin/tables/{table_id}", summary="Activate or deactivate a table QR code")
async def set_table_active(table_id: str, body: TableActiveUpdate, _: User = Depends(manage_tables)):
    table = await tables_repo.set_active(table_id, body.is_active)
    if not table:
        raise NotFoundError("Table not found")
    return table_service.admin_table_payload(table)


@router.post("/admin/tables/{table_id}/rotate-qr", summary="Invalidate and regenerate a table QR code")
async def rotate_table_qr(table_id: str, _: User = Depends(manage_tables)):
    table = await tables_repo.rotate_qr(table_id)
    if not table:
        raise NotFoundError("Table not found")
    return table_service.admin_table_payload(table)
