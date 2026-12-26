from fastapi import APIRouter, Response

from app.core.error import NotFoundError
from app.services import tenant_service
from app.services import restaurant_service

router = APIRouter(prefix="/restaurant", tags=["restaurant"])


@router.get("", summary="Restaurant info, hours and open status")
async def info():
    return await restaurant_service.restaurant_info()


@router.get("/upi-qr", summary="Get this hotel's customer-facing UPI QR image")
async def upi_qr():
    qr = await tenant_service.get_upi_qr()
    if not qr:
        raise NotFoundError("This restaurant has not configured a UPI QR code")
    return Response(
        content=qr["image"],
        media_type=qr["content_type"],
        headers={"Cache-Control": "no-store"},
    )


@router.get("/offers", summary="Active offers")
async def offers():
    return await restaurant_service.active_offers()


@router.get("/delivery", summary="Delivery information")
async def delivery():
    return await restaurant_service.delivery_info()
