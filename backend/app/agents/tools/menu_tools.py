from pydantic import BaseModel, Field

from app.agents import ui
from app.agents.tool_registry import ToolContext, ToolResult, registry
from app.services import menu_service

ALL = {"customer", "staff", "admin"}


class NoArgs(BaseModel):
    pass


class CategoryArgs(BaseModel):
    category: str = Field(description="Category name, e.g. 'Starters', 'Main Course', 'Biryani & Rice', 'Breads', 'Desserts', 'Beverages'")


class DishArgs(BaseModel):
    dish: str = Field(description="Dish name as the customer said it, e.g. 'paneer butter masala'")


class SearchArgs(BaseModel):
    query: str = Field(description="Keywords to search in dish names, descriptions, tags and ingredients", max_length=100)


class RecommendArgs(BaseModel):
    dietary: str | None = Field(None, description="vegetarian, vegan, non_vegetarian or gluten_free")
    max_spice_level: int | None = Field(None, ge=0, le=3, description="0 not spicy, 1 mild, 2 medium, 3 hot")
    max_price: float | None = Field(None, ge=0, description="Maximum price per dish in INR")
    exclude_allergens: list[str] | None = Field(None, description="Allergens/ingredients to avoid, e.g. ['peanuts','dairy']")
    category: str | None = Field(None, description="Optional category name")
    limit: int = Field(5, ge=1, le=8)


class PriceArgs(BaseModel):
    min_price: float = Field(0, ge=0, description="Minimum price in INR")
    max_price: float = Field(description="Maximum price in INR", ge=0)


class DietArgs(BaseModel):
    preference: str = Field(description="vegetarian, vegan, non_vegetarian or gluten_free")


def _brief(items: list[dict]) -> list[dict]:
    return [{"id": i["id"], "name": i["name"], "price_inr": i["price"], "category": i["category"],
             "veg": i["is_vegetarian"], "vegan": i["is_vegan"], "spice": i["spice_label"],
             "available": i["is_available"]} for i in items]


async def _not_found(dish: str, suggestions: list[str]) -> ToolResult:
    return ToolResult(False, error=f"No dish matching '{dish}'." + (f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""))


@registry.register("get_complete_menu", "Get the complete restaurant menu grouped by category with live prices.",
                   NoArgs, ALL, "Fetching the full menu")
async def get_complete_menu(ctx: ToolContext, _: NoArgs) -> ToolResult:
    groups = await menu_service.grouped_menu()
    data = [{"category": g["category"], "dishes": [f"{i['name']} ₹{i['price']:g}" + ("" if i["is_available"] else " (unavailable)")
                                                   for i in g["items"]]} for g in groups]
    all_items = [i for g in groups for i in g["items"]]
    return ToolResult(True, data, ui=[ui.dish_cards(all_items[:8], "From our menu")])


@registry.register("get_menu_by_category", "List dishes in one menu category.", CategoryArgs, ALL, "Browsing category")
async def get_menu_by_category(ctx, args: CategoryArgs) -> ToolResult:
    items = await menu_service.list_menu(category=args.category)
    if not items:
        cats = [g["category"] for g in await menu_service.grouped_menu()]
        return ToolResult(False, error=f"Unknown category '{args.category}'. Categories: {', '.join(cats)}")
    return ToolResult(True, _brief(items), ui=[ui.dish_cards(items, args.category)])


@registry.register("get_dish_details", "Get full details of one dish: description, price, dietary info, spice, availability.",
                   DishArgs, ALL, "Looking up dish details")
async def get_dish_details(ctx, args: DishArgs) -> ToolResult:
    item, suggestions = await menu_service.resolve_dish(args.dish)
    if not item:
        return await _not_found(args.dish, suggestions)
    cats = await menu_service.category_map()
    detail = menu_service.item_detail(item, cats)
    return ToolResult(True, detail, ui=[ui.dish_cards([detail])])


@registry.register("search_dishes", "Keyword search across dishes.", SearchArgs, ALL, "Searching dishes")
async def search_dishes(ctx, args: SearchArgs) -> ToolResult:
    items = await menu_service.list_menu(search=args.query)
    if not items:
        for word in args.query.split():
            if len(word) > 3:
                items = await menu_service.list_menu(search=word)
                if items:
                    break
    return ToolResult(True, _brief(items) or "No matching dishes", ui=[ui.dish_cards(items)] if items else [])


@registry.register("check_item_availability", "Check whether a dish is currently available to order.",
                   DishArgs, ALL, "Checking availability")
async def check_item_availability(ctx, args: DishArgs) -> ToolResult:
    item, suggestions = await menu_service.resolve_dish(args.dish)
    if not item:
        return await _not_found(args.dish, suggestions)
    return ToolResult(True, {"dish": item.name, "available": item.is_available, "price_inr": item.price})


@registry.register("get_recommended_dishes",
                   "Recommend available dishes matching preferences (diet, spice, budget, allergens to avoid, category).",
                   RecommendArgs, ALL, "Finding recommendations")
async def get_recommended_dishes(ctx, args: RecommendArgs) -> ToolResult:
    items = await menu_service.recommend(**args.model_dump())
    note = "Allergen filtering only includes dishes with verified allergen data." if args.exclude_allergens else None
    return ToolResult(True, {"dishes": _brief(items), "note": note}, ui=[ui.dish_cards(items, "Recommended for you")] if items else [])


@registry.register("get_dishes_by_price_range", "Find dishes priced within a budget range (INR).", PriceArgs, ALL,
                   "Filtering by budget")
async def get_dishes_by_price_range(ctx, args: PriceArgs) -> ToolResult:
    items = await menu_service.list_menu(min_price=args.min_price, max_price=args.max_price)
    return ToolResult(True, _brief(items) or "No dishes in that range", ui=[ui.dish_cards(items)] if items else [])


@registry.register("get_dishes_by_dietary_preference", "Find vegetarian, vegan, non-vegetarian or gluten-free dishes.",
                   DietArgs, ALL, "Filtering by diet")
async def get_dishes_by_dietary_preference(ctx, args: DietArgs) -> ToolResult:
    items = await menu_service.list_menu(dietary=args.preference)
    return ToolResult(True, _brief(items), ui=[ui.dish_cards(items, args.preference.replace("_", " ").title())] if items else [])
