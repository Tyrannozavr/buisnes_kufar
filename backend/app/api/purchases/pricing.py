"""Связь строк редактора с каталогом продавца и снимком прайса."""
from collections import Counter

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.products.models.product import Product
from app.api.purchases.models import Order, OrderItem


async def seller_products(session: AsyncSession, seller_id: int, items) -> dict[str, Product]:
    articles = {getattr(i, "article", None) or i.product_article for i in items} - {None, ""}
    if not articles:
        return {}
    products = (await session.scalars(select(Product).where(
        Product.company_id == seller_id, Product.article.in_(articles), Product.is_deleted.is_(False),
    ))).all()
    counts = Counter(p.article for p in products)
    return {p.article: p for p in products if counts[p.article] == 1}


def set_masses(order: Order, items: list[OrderItem], products: dict[str, Product]) -> None:
    """Не выдаём неполную сумму за массу заказа, если вес неизвестен."""
    def mass(field: str) -> float | None:
        result = 0.0
        for item in items:
            if not item.quantity:
                continue
            product = products.get(item.product_article)
            weight = getattr(product, field, None)
            if weight is None:
                return None
            result += item.quantity * weight
        return result

    order.net_mass = mass("net_weight")
    order.gross_mass = mass("gross_weight")


class PriceIndex:
    def __init__(self, snapshot: dict | None):
        rows = snapshot["items"] if snapshot else []
        self.by_id = {r["product_id"]: r for r in rows if r.get("product_id") is not None}
        counts = Counter(r.get("article") for r in rows)
        self.by_article = {r["article"]: r for r in rows if r.get("article") and counts[r["article"]] == 1}
        self.manual = {r["name"]: r for r in rows if r.get("name") and not r.get("article") and not r.get("product_id")}

    def match(self, product_id: int | None, article: str | None, name: str) -> dict | None:
        if product_id in self.by_id:
            return self.by_id[product_id]
        if not article and not product_id:
            return self.manual.get(name.strip())
        row = self.by_article.get(article)
        if row and (product_id is None or row.get("product_id") is None):
            return row
        return None
