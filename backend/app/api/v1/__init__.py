from fastapi import APIRouter

from app.api.v1 import admin, auth, cart, chat, menu, orders, payments, platform, resturant, tables, tenants

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(menu.router)
api_router.include_router(cart.router)
api_router.include_router(orders.router)
api_router.include_router(chat.router)
api_router.include_router(admin.router)
api_router.include_router(resturant.router)
api_router.include_router(tables.router)
api_router.include_router(payments.router)
api_router.include_router(tenants.router)
api_router.include_router(platform.router)