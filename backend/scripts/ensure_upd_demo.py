"""Два независимых сценария ручной приёмки после ensure_schet_test_users.py."""
import asyncio

from sqlalchemy import select
from sqlalchemy.engine import make_url

from app.api.authentication.models.user import User
from app.api.products.models.product import Product
from app.api.purchases.models import CompanyPriceList, Order
from app.api.purchases.price_lists import PriceListInput, Selection, catalog, create_prices, select_prices
from app.api.purchases.services import DealService
from app.core.config import settings
from app.db.base import AsyncSessionLocal


async def main() -> None:
    if make_url(settings.SQLALCHEMY_DATABASE_URL).host not in {"127.0.0.1", "localhost", "db"}:
        raise RuntimeError("Только для локальной БД")
    async with AsyncSessionLocal() as db:
        async def company(email):
            return (await db.execute(select(User.company_id).where(User.email == email))).scalar_one()

        seller = await company("seller@gmail.com")
        buyer = await company("buyer@gmail.com")
        product = (await db.execute(select(Product).where(
            Product.company_id == seller, Product.article == "CHK-BOLT-M8",
            Product.is_deleted.is_(False),
        ))).scalar_one()
        name = "УПД — самовывоз"
        price = await db.scalar(select(CompanyPriceList).where(
            CompanyPriceList.company_id == seller, CompanyPriceList.name == name,
        ))
        if price is None:
            rows = await catalog(db, seller)
            bolt = next(row for row in rows if row.product_id == product.id)
            bolt.price, bolt.excise = 12.5, 0.5
            price = await create_prices(PriceListInput(name=name, items=rows), db, seller)

        service = DealService(db)
        for filled, label in ((False, "Выбор прайса"), (True, "Бланк")):
            marker = f"ТЗ УПД: {label}"
            order = await db.scalar(select(Order).where(
                Order.seller_company_id == seller, Order.buyer_company_id == buyer,
                Order.comments == marker,
            ).order_by(Order.version.desc()))
            if not order:
                request = {
                    "comments": marker,
                    "items": [{
                        "companyId": seller, "slug": product.slug, "article": product.article,
                        "productName": product.name, "productType": product.type.value,
                        "quantity": 10, "units": product.unit_of_measurement,
                    }],
                }
                deals, _ = await service.create_deals_from_checkout(request, buyer)
                order = await service.repository.get_order_by_id(deals[0].id, seller)
                if filled:
                    await select_prices(order.id, Selection(price_list_id=price.id), db, seller)
                    await service.assign_bill(order.id, seller)
                    await service.append_closing_document(order.id, seller)
            print(f"{label}: № {order.seller_order_number}, dealId={order.id}")
        await db.commit()


if __name__ == "__main__":
    asyncio.run(main())
