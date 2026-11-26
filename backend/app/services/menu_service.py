import difflib
import re

from app.core.error import ConflictError, NotFoundError, ValidationFailed
from app.models.documents import Category, MenuItem
from app.repositories import menu as menu_repo

SPICE_LABELS = {0: "Not spicy", 1: "Mild", 2: "Medium", 3: "Hot"}
DIETARY_MAP = {
    "vegetarian": {"vegetarian": True}, "veg": {"vegetarian": True},
    "vegan": {"vegan": True},
    "non_vegetarian": {"vegetarian": False}, "non-veg": {"vegetarian": False}, "nonveg": {"vegetarian": False},
    "gluten_free": {"dietary_tag": "gluten_free"}, "gluten-free": {"dietary_tag": "gluten_free"},
}


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


async def category_map() -> dict[str, Category]:
    return {c.id: c for c in await menu_repo.list_categories(include_inactive=True)}


def item_summary(item: MenuItem, categories: dict[str, Category] | None = None) -> dict:
    cat = categories.get(item.category_id) if categories else None
    return {
        "id": item.id, "name": item.name, "slug": item.slug, "price": item.price, "description": item.description,
        "image_url": item.image_url, "category_id": item.category_id, "category": cat.name if cat else None,
        "is_vegetarian": item.is_vegetarian, "is_vegan": item.is_vegan, "dietary_tags": item.dietary_tags,
        "spice_level": item.spice_level, "spice_label": SPICE_LABELS.get(item.spice_level, "Medium"),
        "is_available": item.is_available, "is_featured": item.is_featured, "serving_size": item.serving_size,
        "prep_time_minutes": item.prep_time_minutes,
    }


def item_detail(item: MenuItem, categories: dict[str, Category] | None = None) -> dict:
    data = item_summary(item, categories)
    data.update({
        "ingredients": [i.model_dump() for i in item.ingredients], "allergens": item.allergens,
        "allergen_info_verified": item.allergen_info_verified,
        "nutrition": item.nutrition.model_dump() if item.nutrition and item.nutrition.verified else None,
        "preparation": item.preparation, "tags": item.tags,
    })
    return data


async def list_menu(**filters) -> list[dict]:
    cats = await category_map()
    if filters.get("category"):
        cat = await menu_repo.get_category(filters.pop("category"))
        if not cat:
            return []
        filters["category_id"] = cat.id
    else:
        filters.pop("category", None)
    dietary = filters.pop("dietary", None)
    if dietary:
        mapped = DIETARY_MAP.get(dietary.lower())
        if mapped is None:
            raise ValidationFailed(f"Unknown dietary preference '{dietary}'")
        filters.update(mapped)
    items = await menu_repo.list_items(**filters)
    order = {cid: c.sort_order for cid, c in cats.items()}
    items = [i for i in items if i.category_id in cats and cats[i.category_id].is_active and not cats[i.category_id].deleted_at]
    items.sort(key=lambda i: (order.get(i.category_id, 99), not i.is_featured, i.name))
    return [item_summary(i, cats) for i in items]


async def grouped_menu(available_only: bool = False) -> list[dict]:
    cats = await menu_repo.list_categories()
    items = await list_menu(available_only=available_only)
    return [{"category": c.name, "slug": c.slug, "items": [i for i in items if i["category_id"] == c.id]} for c in cats]


async def resolve_dish(query: str) -> tuple[MenuItem | None, list[str]]:
    """Find a dish by id, slug or (fuzzy) name. Returns (match, suggestions)."""
    query = (query or "").strip()
    if not query:
        return None, []
    item = await menu_repo.get_item(query)
    if item:
        return item, []
    item = await menu_repo.get_item(_slugify(query))
    if item:
        return item, []
    matches = await menu_repo.find_by_name(query)
    if len(matches) == 1:
        return matches[0], []
    exact = [m for m in matches if m.name.lower() == query.lower()]
    if exact:
        return exact[0], []
    names = await menu_repo.all_names()
    if matches:
        return None, [m.name for m in matches]
    close = difflib.get_close_matches(query.lower(), [n.lower() for _, n in names], n=3, cutoff=0.6)
    lookup = {n.lower(): (i, n) for i, n in names}
    if len(close) == 1 or (close and difflib.SequenceMatcher(None, query.lower(), close[0]).ratio() > 0.85):
        return await menu_repo.get_item(lookup[close[0]][0]), []
    return None, [lookup[c][1] for c in close]


async def get_dish_or_404(value: str) -> MenuItem:
    item = await menu_repo.get_item(value)
    if not item:
        raise NotFoundError("Dish not found")
    return item


async def recommend(dietary: str | None = None, max_spice_level: int | None = None, max_price: float | None = None,
                    exclude_allergens: list[str] | None = None, category: str | None = None, limit: int = 5) -> list[dict]:
    items = await list_menu(available_only=True, dietary=dietary, max_spice=max_spice_level, max_price=max_price,
                            category=category)
    if exclude_allergens:
        excluded = {a.lower().strip() for a in exclude_allergens}
        full = await menu_repo.get_items_by_ids([i["id"] for i in items])
        safe = []
        for i in items:
            mi = full[i["id"]]
            text = {a.lower() for a in mi.allergens} | {g.name.lower() for g in mi.ingredients}
            if not mi.allergen_info_verified:
                continue
            if not any(ex in t or t in ex for ex in excluded for t in text):
                safe.append(i)
        items = safe
    items.sort(key=lambda i: (not i["is_featured"], i["price"]))
    return items[:limit]


async def create_item(data: dict) -> MenuItem:
    cat = await menu_repo.get_category(data["category_id"])
    if not cat:
        raise ValidationFailed("Category not found")
    data["category_id"] = cat.id
    data.setdefault("slug", _slugify(data["name"]))
    if await menu_repo.get_item(data["slug"], include_deleted=True):
        data["slug"] = f"{data['slug']}-{abs(hash(data['name'])) % 10000}"
    return await menu_repo.create_item(MenuItem(**data))


async def update_item(item_id: str, data: dict) -> MenuItem:
    await get_dish_or_404(item_id)
    if "category_id" in data and data["category_id"]:
        cat = await menu_repo.get_category(data["category_id"])
        if not cat:
            raise ValidationFailed("Category not found")
        data["category_id"] = cat.id
    return await menu_repo.update_item(item_id, data)


async def create_category(name: str, description: str = "", sort_order: int = 0) -> Category:
    slug = _slugify(name)
    if await menu_repo.get_category(slug):
        raise ConflictError("A category with this name already exists")
    return await menu_repo.create_category(Category(name=name, slug=slug, description=description, sort_order=sort_order))
