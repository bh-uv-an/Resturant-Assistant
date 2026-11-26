from pydantic import BaseModel, Field

from app.agents import ui
from app.agents.tool_registry import ToolContext, ToolResult, registry
from app.agents.tools.order_tools import CUSTOMER
from app.repositories import orders as orders_repo
from app.services import menu_service


class NoArgs(BaseModel):
    pass


class BudgetArgs(BaseModel):
    budget: float = Field(ge=50, le=20000, description="Total budget in INR (before GST)")
    people: int = Field(1, ge=1, le=10)
    dietary: str | None = Field(None, description="vegetarian, vegan, non_vegetarian or gluten_free")


@registry.register("get_customer_profile", "Get the signed-in customer's own profile.", NoArgs, CUSTOMER | {"staff"},
                   "Loading your profile")
async def get_customer_profile(ctx: ToolContext, _: NoArgs) -> ToolResult:
    u = ctx.user
    count = await orders_repo.count({"user_id": u.id})
    return ToolResult(True, {"name": u.name, "has_saved_address": bool(u.default_address),
                             "has_saved_phone": bool(u.phone), "orders_placed": count, "member_since": u.created_at.date().isoformat()})


@registry.register("recommend_from_order_history", "Recommend dishes based on what the customer ordered before.",
                   NoArgs, CUSTOMER, "Personalising picks")
async def recommend_from_order_history(ctx, _: NoArgs) -> ToolResult:
    favourites = await orders_repo.item_frequency_for_user(ctx.user.id)
    if not favourites:
        items = await menu_service.recommend(limit=4)
        return ToolResult(True, {"note": "No order history yet; showing chef favourites",
                                 "dishes": [i["name"] for i in items]}, ui=[ui.dish_cards(items, "Chef favourites")])
    fav_items = await menu_service.list_menu(available_only=True)
    fav_ids = {f["_id"] for f in favourites}
    fav_veg = any(i["is_vegetarian"] for i in fav_items if i["id"] in fav_ids)
    fav_cats = {i["category_id"] for i in fav_items if i["id"] in fav_ids}
    new = [i for i in fav_items if i["id"] not in fav_ids and i["category_id"] in fav_cats
           and (i["is_vegetarian"] or not fav_veg)][:4]
    return ToolResult(True, {"usual_favourites": [f"{f['name']} (ordered {f['qty']}x)" for f in favourites],
                             "try_next": [i["name"] for i in new]}, ui=[ui.dish_cards(new, "You might also like")] if new else [])


@registry.register("recommend_by_budget", "Suggest a meal combination that fits a total budget for a number of people.",
                   BudgetArgs, CUSTOMER | {"staff"}, "Building a meal within budget")
async def recommend_by_budget(ctx, args: BudgetArgs) -> ToolResult:
    items = await menu_service.list_menu(available_only=True, dietary=args.dietary)
    by_cat: dict[str, list[dict]] = {}
    for i in sorted(items, key=lambda x: (not x["is_featured"], x["price"])):
        by_cat.setdefault(i["category"], []).append(i)
    plan, remaining = [], args.budget
    order = ["Main Course", "Biryani & Rice", "Breads", "Starters", "Desserts", "Beverages"]
    wants = {"Main Course": max(1, args.people // 2), "Biryani & Rice": max(1, args.people // 2), "Breads": args.people,
             "Starters": 1, "Desserts": args.people, "Beverages": args.people}
    for cat in order:
        for dish in by_cat.get(cat, []):
            qty = wants[cat]
            if dish["price"] * qty <= remaining:
                plan.append((dish, qty))
                remaining -= dish["price"] * qty
                break
    subtotal = round(args.budget - remaining, 2)
    return ToolResult(True, {"suggested": [{"dish": d["name"], "qty": q, "price_inr": d["price"]} for d, q in plan],
                             "approx_subtotal_before_gst": subtotal,
                             "note": "Final totals incl. GST are calculated when added to cart."},
                      ui=[ui.dish_cards([d for d, _ in plan], f"Meal for {args.people} under ₹{args.budget:g}")] if plan else [])
