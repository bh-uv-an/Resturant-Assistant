from fastapi import APIRouter

from app.api.v1 import admin, auth, cart, chat, menu, orders, resturant

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(menu.router)
api_router.include_router(cart.router)
api_router.include_router(orders.router)
api_router.include_router(chat.router)
api_router.include_router(admin.router)
api_router.include_router(resturant.router)