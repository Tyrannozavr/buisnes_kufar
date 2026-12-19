"""Прайсы компании и выбор прайса поставщиком для текущей версии заказа."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select

from app.api.authentication.dependencies import get_current_user
from app.api.authentication.models.user import User
from app.api.products.models.product import Product
from app.api.purchases.models import CompanyPriceList, Order
from app.api.purchases.pricing import PriceIndex, seller_products, set_masses
from app.api.purchases.repositories import DealRepository
from app.db.dependencies import async_db_dep

router = APIRouter(tags=["price-lists"])


class PriceRow(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)
    product_id: int | None = Field(None, gt=0)
    accounting_code: str | None = Field(None, max_length=100)
    article: str = Field(max_length=100)
    name: str = Field(min_length=1, max_length=255)
    price: float = Field(ge=0)
    excise: float = Field(0, ge=0)


class PriceListInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, from_attributes=True)
    name: str = Field(min_length=1, max_length=255)
    items: list[PriceRow]

    @model_validator(mode="after")
    def unique_rows(self):
        keys = [r.product_id or r.article or ("name", r.name) for r in self.items]
        if len(keys) != len(set(keys)):
            raise ValueError("Повтор товара или артикула ручной строки")
        return self


class PriceListOutput(PriceListInput):
    id: int


class Selection(BaseModel):
    price_list_id: int = Field(gt=0)


class OrderPrices(BaseModel):
    price_list_id: int | None = None
    name: str | None = None
    items: list[PriceRow] = Field(default_factory=list)
    net_mass: float | None
    gross_mass: float | None


async def current_company(session: async_db_dep, user: Annotated[User, Depends(get_current_user)]) -> int:
    company_id = await session.scalar(select(User.company_id).where(User.id == user.id))
    if not company_id:
        raise HTTPException(403, "Не выбрана компания")
    return company_id


CompanyId = Annotated[int, Depends(current_company)]


async def owned_list(session, company_id: int, list_id: int) -> CompanyPriceList:
    entry = await session.scalar(select(CompanyPriceList).where(
        CompanyPriceList.id == list_id, CompanyPriceList.company_id == company_id,
    ))
    if entry is None:
        raise HTTPException(404, "Прайс-лист не найден")
    return entry


async def save_list(session, entry: CompanyPriceList, data: PriceListInput) -> CompanyPriceList:
    ids = {r.product_id for r in data.items if r.product_id}
    if ids:
        owned = await session.scalars(select(Product.id).where(
            Product.id.in_(ids), Product.company_id == entry.company_id, Product.is_deleted.is_(False),
        ))
        if ids != set(owned):
            raise HTTPException(422, "Товар не найден в каталоге компании")
    entry.name = data.name
    entry.items = [r.model_dump() for r in data.items]
    session.add(entry)
    await session.flush()
    return entry


@router.get("/me/price-lists/catalog")
async def catalog(session: async_db_dep, company_id: CompanyId) -> list[PriceRow]:
    products = await session.scalars(select(Product).where(
        Product.company_id == company_id, Product.is_deleted.is_(False),
    ).order_by(Product.name, Product.id))
    return [PriceRow(product_id=p.id, accounting_code=p.accounting_code, article=p.article,
                     name=p.name, price=p.price) for p in products]


@router.get("/me/price-lists", response_model=list[PriceListOutput])
async def list_prices(session: async_db_dep, company_id: CompanyId):
    return (await session.scalars(select(CompanyPriceList).where(
        CompanyPriceList.company_id == company_id,
    ).order_by(CompanyPriceList.id))).all()


@router.post("/me/price-lists", response_model=PriceListOutput)
async def create_prices(data: PriceListInput, session: async_db_dep, company_id: CompanyId):
    return await save_list(session, CompanyPriceList(company_id=company_id), data)


@router.put("/me/price-lists/{list_id}", response_model=PriceListOutput)
async def update_prices(list_id: int, data: PriceListInput, session: async_db_dep, company_id: CompanyId):
    return await save_list(session, await owned_list(session, company_id, list_id), data)


@router.delete("/me/price-lists/{list_id}", status_code=204)
async def delete_prices(list_id: int, session: async_db_dep, company_id: CompanyId):
    await session.delete(await owned_list(session, company_id, list_id))
    await session.flush()


def order_prices(order: Order, company_id: int) -> OrderPrices:
    snapshot = order.price_list_snapshot or {}
    if snapshot and company_id != order.seller_company_id:
        # Покупателю не раскрываем другие позиции прайса поставщика.
        index = PriceIndex(snapshot)
        rows = [index.match(i.product_id, i.product_article, i.product_name) for i in order.order_items]
        snapshot = {**snapshot, "items": [row for row in snapshot["items"] if row in rows]}
    return OrderPrices(**snapshot, net_mass=order.net_mass, gross_mass=order.gross_mass)


@router.get("/purchases/deals/{deal_id}/price-list")
async def read_selection(deal_id: int, session: async_db_dep, company_id: CompanyId,
                         version: int | None = None) -> OrderPrices:
    repo = DealRepository(session)
    order = (await repo.get_order_by_id(deal_id, company_id) if version is None else
             await repo.get_order_by_id_and_version(deal_id, version, company_id))
    if not order:
        raise HTTPException(404, "Заказ не найден")
    return order_prices(order, company_id)


@router.put("/purchases/deals/{deal_id}/price-list")
async def select_prices(deal_id: int, data: Selection, session: async_db_dep, company_id: CompanyId) -> OrderPrices:
    repo = DealRepository(session)
    order = await repo.get_order_by_id(deal_id, company_id)
    if not order:
        raise HTTPException(404, "Заказ не найден")
    if company_id != order.seller_company_id:
        raise HTTPException(403, "Прайс-лист выбирает поставщик")
    entry = await owned_list(session, company_id, data.price_list_id)
    old_id = (order.price_list_snapshot or {}).get("price_list_id")
    order.price_list_snapshot = {"price_list_id": entry.id, "name": entry.name, "items": entry.items}
    index = PriceIndex(order.price_list_snapshot)
    if order.net_mass is None or order.gross_mass is None:
        # В том числе для заказов, созданных до миграции.
        products = await seller_products(session, company_id, order.order_items)
        set_masses(order, order.order_items, products)
    for item in order.order_items:
        row = index.match(item.product_id, item.product_article, item.product_name)
        item.price = row["price"] if row else None
        item.amount = item.quantity * item.price if row else None
    subtotal = sum(i.amount or 0 for i in order.order_items)
    order.total_amount_excl_vat = subtotal
    order.amount_vat_rate = repo._calculate_amount_vat_rate(subtotal, order.seller_vat_rate, order.amount_with_vat_rate)
    order.total_amount = subtotal + order.amount_vat_rate
    repo._sync_total_amount_word(order)
    repo._add_order_history(order.row_id, company_id, "price_list", "Выбран прайс-лист",
                            {"price_list_id": old_id}, {"price_list_id": entry.id})
    await session.flush()
    return order_prices(order, company_id)
