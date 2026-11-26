from pydantic import BaseModel

from app.agents.tool_registry import ToolContext, ToolResult, registry
from app.agents.tools.menu_tools import ALL
from app.services import restaurant_service


class NoArgs(BaseModel):
    pass


@registry.register("get_restaurant_info", "Restaurant name, about, address, contact and kitchen notes.", NoArgs, ALL,
                   "Getting restaurant info")
async def get_restaurant_info(ctx: ToolContext, _: NoArgs) -> ToolResult:
    return ToolResult(True, await restaurant_service.restaurant_info())


@registry.register("get_business_hours", "Opening hours and whether the restaurant is open now.", NoArgs, ALL, "Checking hours")
async def get_business_hours(ctx, _: NoArgs) -> ToolResult:
    return ToolResult(True, await restaurant_service.business_hours())


@registry.register("get_active_offers", "Currently active offers and coupon codes.", NoArgs, ALL, "Checking offers")
async def get_active_offers(ctx, _: NoArgs) -> ToolResult:
    return ToolResult(True, await restaurant_service.active_offers())


@registry.register("get_delivery_info", "Delivery radius, time estimate, fees and payment methods.", NoArgs, ALL,
                   "Checking delivery info")
async def get_delivery_info(ctx, _: NoArgs) -> ToolResult:
    return ToolResult(True, await restaurant_service.delivery_info())
