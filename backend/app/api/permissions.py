"""Права доступа: роль и компания берутся из JWT, без отдельного запроса пользователя.

Ручки вызывают Depends отсюда. Проверка участия в сделке читает только саму сделку.
Старый токен без company_id/role один раз добирает пользователя из БД.
"""
from dataclasses import dataclass
from typing import Annotated, Literal, Optional

from fastapi import Depends, HTTPException, Query, status

from app.api.authentication.dependencies import get_current_user
from app.api.authentication.models.roles_positions import UserRole
from app.api.authentication.models.user import User
from app.api.purchases.dependencies import deal_service_dep_annotated
from app.api.purchases.schemas import DealResponse, DealRole

DealSide = Literal["buyer", "seller"]


@dataclass(frozen=True)
class Actor:
    user_id: int
    company_id: int
    role: str


def _role_value(raw) -> str:
    if isinstance(raw, UserRole):
        return raw.value
    if isinstance(raw, str) and raw:
        return raw
    return UserRole.USER.value


async def get_actor(current_user: Annotated[User, Depends(get_current_user)]) -> Actor:
    """Компания и роль уже сняты с JWT в get_current_user, без повторного запроса в БД."""
    if not current_user.company_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Не выбрана компания")
    return Actor(
        user_id=current_user.id,
        company_id=int(current_user.company_id),
        role=_role_value(current_user.role),
    )


ActorDep = Annotated[Actor, Depends(get_actor)]


async def require_company(actor: ActorDep) -> int:
    return actor.company_id


CompanyId = Annotated[int, Depends(require_company)]


def deal_side(company_id: int, buyer_company_id: int, seller_company_id: int) -> DealSide | None:
    if company_id == buyer_company_id:
        return "buyer"
    if company_id == seller_company_id:
        return "seller"
    return None


async def require_deal_access(
    deal_id: int,
    actor: ActorDep,
    deal_service: deal_service_dep_annotated,
    role: Annotated[Optional[DealRole], Query()] = None,
) -> DealResponse:
    deal = await deal_service.get_deal_by_id(deal_id, actor.company_id)
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")

    side = deal_side(actor.company_id, deal.buyer_company_id, deal.seller_company_id)
    if side is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    if role is not None and side != role.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Роль не соответствует доступу к заказу",
        )
    return deal


DealAccess = Annotated[DealResponse, Depends(require_deal_access)]


async def require_deal_seller(deal: DealAccess, actor: ActorDep) -> DealResponse:
    if deal_side(actor.company_id, deal.buyer_company_id, deal.seller_company_id) != "seller":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Доступно только поставщику")
    return deal


DealSeller = Annotated[DealResponse, Depends(require_deal_seller)]
