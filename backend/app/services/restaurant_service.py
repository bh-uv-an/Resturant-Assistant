"""Restaurant operations and sales summaries."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.repositories import orders as orders_repo
from app.repositories import store as store_repo
from app.services import tenant_service

IST = ZoneInfo("Asia/Kolkata")


async def restaurant_info() -> dict:
    s = await store_repo.get_restaurant_settings()
    return {"name": s.get("name", settings.restaurant_name), "about": s.get("about", ""), "address": s.get("address"),
            "phone": s.get("phone"), "kitchen_notes": s.get("kitchen_notes", ""),
            "currency": s.get("currency", settings.currency),
            "tax_rate_percent": s.get("tax_rate_percent", settings.tax_rate_percent),
            "upi_qr_enabled": await tenant_service.has_upi_qr(),
            **(await business_hours())}


async def business_hours() -> dict:
    s = await store_repo.get_restaurant_settings()
    hours = s.get("hours", [])
    now = datetime.now(IST)
    today = next((h for h in hours if h["day"] == now.strftime("%A")), None)
    is_open = bool(today and today["open"] <= now.strftime("%H:%M") < today["close"])
    return {"hours": hours, "is_open_now": is_open, "local_time": now.strftime("%A %H:%M IST")}


async def delivery_info() -> dict:
    s = await store_repo.get_restaurant_settings()
    d = s.get("delivery", {})
    return {**d, "delivery_fee": s.get("delivery_fee", settings.delivery_fee),
            "free_delivery_above": s.get("free_delivery_threshold", settings.free_delivery_threshold),
            "payment_methods": ["Cash on delivery"]}


async def active_offers() -> list[dict]:
    return [{"code": c.code, "description": c.description, "min_order": c.min_subtotal}
            for c in await store_repo.active_coupons()]


def _ist_midnight(days_ago: int = 0) -> datetime:
    now = datetime.now(IST)
    return (now - timedelta(days=days_ago)).replace(hour=0, minute=0, second=0, microsecond=0)


async def dashboard_summary() -> dict:
    today = _ist_midnight()
    valid = {"status": {"$ne": "CANCELLED"}}
    rows = await orders_repo.aggregate([
        {"$facet": {
            "today": [{"$match": {"created_at": {"$gte": today}, **valid}},
                      {"$group": {"_id": None, "revenue": {"$sum": "$total"}, "orders": {"$sum": 1},
                                  "agent": {"$sum": {"$cond": [{"$eq": ["$source", "agent"]}, 1, 0]}}}}],
            "all": [{"$match": valid}, {"$group": {"_id": None, "revenue": {"$sum": "$total"}, "orders": {"$sum": 1},
                                                   "agent": {"$sum": {"$cond": [{"$eq": ["$source", "agent"]}, 1, 0]}}}}],
            "by_status": [{"$group": {"_id": "$status", "n": {"$sum": 1}}}],
        }}])
    facet = rows[0] if rows else {}
    t = (facet.get("today") or [{}])[0]
    a = (facet.get("all") or [{}])[0]
    by_status = {r["_id"]: r["n"] for r in facet.get("by_status", [])}
    total_orders = a.get("orders", 0)
    return {
        "today_revenue": round(t.get("revenue", 0), 2), "today_orders": t.get("orders", 0),
        "total_revenue": round(a.get("revenue", 0), 2), "total_orders": total_orders,
        "active_orders": sum(by_status.get(s, 0) for s in ("PENDING", "CONFIRMED", "PREPARING", "READY", "OUT_FOR_DELIVERY")),
        "pending_orders": by_status.get("PENDING", 0), "by_status": by_status,
        "agent_order_share": round(100 * a.get("agent", 0) / total_orders, 1) if total_orders else 0,
        "average_order_value": round(a.get("revenue", 0) / total_orders, 2) if total_orders else 0,
    }


async def sales_report(days: int = 7) -> dict:
    days = max(1, min(days, 90))
    start = _ist_midnight(days - 1)
    match = {"$match": {"created_at": {"$gte": start}, "status": {"$ne": "CANCELLED"}}}
    daily = await orders_repo.aggregate([
        match,
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at", "timezone": "Asia/Kolkata"}},
                    "revenue": {"$sum": "$total"}, "tax": {"$sum": "$tax"}, "orders": {"$sum": 1}}},
        {"$sort": {"_id": 1}}])
    by_day = {d["_id"]: d for d in daily}
    series = []
    for i in range(days):
        key = (start + timedelta(days=i)).strftime("%Y-%m-%d")
        d = by_day.get(key, {})
        series.append({"date": key, "revenue": round(d.get("revenue", 0), 2), "tax": round(d.get("tax", 0), 2),
                       "orders": d.get("orders", 0)})
    top = await orders_repo.aggregate([
        match, {"$unwind": "$items"},
        {"$group": {"_id": "$items.name", "quantity": {"$sum": "$items.quantity"}, "revenue": {"$sum": "$items.line_total"}}},
        {"$sort": {"quantity": -1}}, {"$limit": 5}])
    cats = await orders_repo.aggregate([
        match, {"$unwind": "$items"},
        {"$group": {"_id": "$items.category_name", "revenue": {"$sum": "$items.line_total"}}}, {"$sort": {"revenue": -1}}])
    total_rev = sum(s["revenue"] for s in series)
    total_orders = sum(s["orders"] for s in series)
    return {
        "days": days, "series": series, "total_revenue": round(total_rev, 2), "total_orders": total_orders,
        "average_order_value": round(total_rev / total_orders, 2) if total_orders else 0,
        "top_dishes": [{"name": t["_id"], "quantity": t["quantity"], "revenue": round(t["revenue"], 2)} for t in top],
        "category_split": [{"category": c["_id"] or "Other", "revenue": round(c["revenue"], 2)} for c in cats],
    }
