from pydantic import BaseModel, Field

from app.agents import ui
from app.agents.tool_registry import ToolContext, ToolResult, registry
from app.agents.tools.menu_tools import ALL, DishArgs
from app.rag.pipeline import get_rag_pipeline
from app.repositories import menu as menu_repo
from app.repositories import store as store_repo
from app.services import menu_service


class KnowledgeArgs(BaseModel):
    question: str = Field(description="The customer's question about dishes, ingredients, allergens, spice, diet or preparation",
                          max_length=400)


class AllergenArgs(DishArgs):
    allergen: str | None = Field(None, description="Specific allergen or ingredient to check, e.g. 'dairy', 'peanuts'")


class CompareArgs(BaseModel):
    dish_a: str = Field(description="First dish name")
    dish_b: str = Field(description="Second dish name")


@registry.register("search_dish_knowledge",
                   "Retrieve verified knowledge (ingredients, allergens, nutrition, preparation, spice, diet, restaurant "
                   "info) relevant to a question. Use for any question about what is in a dish or which dishes suit a need.",
                   KnowledgeArgs, ALL, "Searching dish knowledge")
async def search_dish_knowledge(ctx: ToolContext, args: KnowledgeArgs) -> ToolResult:
    context = await get_rag_pipeline().build_context(args.question)
    blocks = []
    if context["dish_ids"]:
        items = await menu_repo.get_items_by_ids(context["dish_ids"][:4])
        cats = await menu_service.category_map()
        blocks = [ui.dish_cards([menu_service.item_summary(i, cats) for i in items.values()])]
    context.pop("dish_ids")
    return ToolResult(True, context, ui=blocks)


@registry.register("get_allergen_information",
                   "Get the verified ingredient and allergen record for one dish from the database.",
                   AllergenArgs, ALL, "Checking allergens")
async def get_allergen_information(ctx, args: AllergenArgs) -> ToolResult:
    item, suggestions = await menu_service.resolve_dish(args.dish)
    if not item:
        return ToolResult(False, error=f"No dish matching '{args.dish}'. Suggestions: {', '.join(suggestions) or 'none'}")
    if not item.allergen_info_verified:
        return ToolResult(True, {"dish": item.name, "verified": False,
                                 "message": "Verified allergen information is not available for this dish."})
    data = {"dish": item.name, "verified": True, "allergens": item.allergens or ["none recorded"],
            "ingredients": [i.name for i in item.ingredients]}
    if args.allergen:
        needle = args.allergen.lower().rstrip("s")
        hits = [a for a in item.allergens + data["ingredients"] if needle in a.lower() or a.lower().rstrip("s") in needle]
        data["contains_requested"] = bool(hits)
        data["matched"] = hits
    data["kitchen_note"] = (await store_repo.get_restaurant_settings()).get("kitchen_notes")
    return ToolResult(True, data)


@registry.register("compare_dishes", "Compare two dishes using verified knowledge (ingredients, spice, diet, preparation).",
                   CompareArgs, ALL, "Comparing dishes")
async def compare_dishes(ctx, args: CompareArgs) -> ToolResult:
    out, items = [], []
    cats = await menu_service.category_map()
    for name in (args.dish_a, args.dish_b):
        item, suggestions = await menu_service.resolve_dish(name)
        if not item:
            return ToolResult(False, error=f"No dish matching '{name}'. Suggestions: {', '.join(suggestions) or 'none'}")
        d = menu_service.item_detail(item, cats)
        items.append(d)
        out.append({k: d[k] for k in ("name", "price", "category", "description", "is_vegetarian", "is_vegan",
                                      "spice_label", "allergens", "allergen_info_verified", "preparation")}
                   | {"ingredients": [i["name"] for i in d["ingredients"]]})
    return ToolResult(True, out, ui=[ui.dish_cards(items, "Side by side")])
