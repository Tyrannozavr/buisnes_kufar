"""Совместимость: права заказа живут в app.api.permissions."""
from app.api.permissions import (  # noqa: F401
    Actor,
    ActorDep,
    CompanyId,
    DealAccess,
    DealSeller,
    deal_side,
    get_actor,
    require_company,
    require_deal_access,
    require_deal_seller,
)
