from fastapi import APIRouter

from app.services import restaurant_service

router = APIRouter(prefix="/restaurant", tags=["restaurant"])


@router.get("", summary="Restaurant info, hours and open status")
async def info():
    return await restaurant_service.restaurant_info()


@router.get("/offers", summary="Active offers")
async def offers():
    return await restaurant_service.active_offers()


@router.get("/delivery", summary="Delivery information")
async def delivery():
    return await restaurant_service.delivery_info()
