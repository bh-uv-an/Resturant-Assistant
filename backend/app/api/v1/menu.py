from fastapi import APIRouter, Query

from app.repositories import menu as menu_repo
from app.services import menu_service

router = APIRouter(prefix="/menu", tags=["menu"])


@router.get("", summary="List menu items with optional filters")
async def list_menu(category: str | None = Query(None, max_length=60), search: str | None = Query(None, max_length=100),
                    dietary: str | None = Query(None, max_length=30), max_price: float | None = Query(None, ge=0),
                    min_price: float | None = Query(None, ge=0), available_only: bool = False):
    return await menu_service.list_menu(category=category, search=search, dietary=dietary, max_price=max_price,
                                        min_price=min_price, available_only=available_only)


@router.get("/categories", summary="List active categories")
async def categories():
    return [c.to_api(exclude={"deleted_at"}) for c in await menu_repo.list_categories()]


@router.get("/search", summary="Keyword search")
async def search(q: str = Query(min_length=1, max_length=100)):
    return await menu_service.list_menu(search=q)


@router.get("/{item_id}", summary="Dish details (ingredients, allergens, verified nutrition)")
async def detail(item_id: str):
    item = await menu_service.get_dish_or_404(item_id)
    return menu_service.item_detail(item, await menu_service.category_map())
