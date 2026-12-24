"""Прайсы, реальные запросы ASGI и версии в PostgreSQL."""
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.api.authentication.models.user import User
from app.api.company.models.company import Company
from app.api.products.models.product import Product, ProductType
from app.db.base import AsyncSessionLocal
from test_checkout_api import checkout_context, _checkout_item_slug_only, _company_payload


LISTS = "/api/v1/me/price-lists"
PURCHASES = "/api/v1/purchases"
pytestmark = pytest.mark.asyncio


@pytest.fixture
async def products(checkout_context):
    seller_id = checkout_context["seller_company_id"]
    async with AsyncSessionLocal() as db:
        seller = await db.scalar(select(User).where(User.company_id == seller_id))
        company = await db.get(Company, seller_id)
        company.vat_rate = 20
        rows = [
            Product(company_id=seller_id, slug=uuid4().hex, article=uuid4().hex, accounting_code=str(i),
                    type=ProductType.GOOD, name=f"Товар {i}", unit_of_measurement="шт", price=999,
                    net_weight=i + 1, gross_weight=i + 1.5, is_hidden=i == 2, is_deleted=i == 3)
            for i in range(4)
        ]
        db.add_all(rows)
        await db.commit()
        return seller, rows


async def test_registry_and_access(async_client, checkout_context, products):
    seller, rows = products
    buyer = checkout_context["current_user"]
    checkout_context["current_user"] = seller
    catalog = (await async_client.get(LISTS + "/catalog")).json()
    assert [i["product_id"] for i in catalog] == [r.id for r in rows[:3]]
    assert catalog[0]["accounting_code"] == "0"
    assert catalog[0]["excise"] == 0
    payload = {"name": "  Самовывоз  ", "items": catalog}
    created = await async_client.post(LISTS, json=payload)
    assert created.status_code == 200, created.text
    assert created.json()["name"] == "Самовывоз"
    url = f"{LISTS}/{created.json()['id']}"
    assert (await async_client.get(LISTS)).json() == [created.json()]
    for invalid in ({"name": " "}, {"items": [catalog[0], catalog[0]]},
                    {"items": [{**catalog[0], "excise": -1}]}):
        assert (await async_client.put(url, json={**payload, **invalid})).status_code == 422
    checkout_context["current_user"] = buyer
    assert (await async_client.get(LISTS)).json() == []
    assert (await async_client.get(LISTS + "/catalog")).json() == []
    assert (await async_client.post(LISTS, json=payload)).status_code == 422
    assert (await async_client.put(url, json=payload)).status_code == 404
    assert (await async_client.delete(url)).status_code == 404


async def test_checkout_snapshot_editor_and_versions(async_client, checkout_context, products):
    seller, products = products
    buyer = checkout_context["current_user"]
    cart = [dict(_checkout_item_slug_only(product_name=p.name, product_type="Товар", slug=p.slug),
                 quantity=i + 1) for i, p in enumerate(products[:2])]
    response = await async_client.post(PURCHASES + "/checkout", json={"items": cart})
    assert response.status_code == 200, response.text
    deal = response.json()["deals"][0]
    assert deal["total_amount"] == 0
    assert all(i["price"] is None and i["amount"] is None for i in deal["items"])
    assert {i["product_id"] for i in deal["items"]} == {p.id for p in products[:2]}
    url = f"{PURCHASES}/deals/{deal['id']}"
    selection = url + "/price-list"
    assert (await async_client.get(selection)).json() == {
        "name": None, "price_list_id": None, "items": [], "net_mass": 5, "gross_mass": 6.5,
    }
    foreign = (await async_client.post(LISTS, json={"name": "чужой", "items": []})).json()
    assert (await async_client.put(selection, json={"price_list_id": foreign["id"]})).status_code == 403
    checkout_context["current_user"] = seller
    assert (await async_client.put(selection, json={"price_list_id": foreign["id"]})).status_code == 404
    editor = [{"product_article": p.article, "product_name": p.name, "unit_of_measurement": "шт",
               "quantity": i + 1, "price": None} for i, p in enumerate(products[:2])]
    saved = await async_client.put(url, json={"items": editor})
    assert saved.status_code == 200, saved.text
    assert all(i["price"] is None for i in saved.json()["items"])
    rows = (await async_client.get(LISTS + "/catalog")).json()
    rows[0].update(article="изменён", price=50, excise=7.5)
    rows[1].update(product_id=None, price=0)
    created = (await async_client.post(LISTS, json={"name": "Прайс", "items": rows})).json()
    selected = await async_client.put(selection, json={"price_list_id": created["id"]})
    assert selected.status_code == 200, selected.text
    assert selected.json()["items"] == rows
    priced = (await async_client.get(url)).json()
    assert sorted(i["price"] for i in priced["items"]) == [0, 50]
    assert priced["total_amount"] == 60
    assert priced["amount_vat_rate"] == 10
    entry = f"{LISTS}/{created['id']}"
    assert (await async_client.put(entry, json={"name": "Изменён", "items": []})).status_code == 200
    assert (await async_client.delete(entry)).status_code == 204
    checkout_context["current_user"] = buyer
    assert (await async_client.get(selection)).json()["items"] == rows[:2]
    editor[0].update(quantity=3, price=999)
    version = await async_client.post(url + "/versions", json={"items": editor, "amount_vat_rate": 10})
    assert version.status_code == 200, version.text
    assert version.json()["version"] == 2
    assert version.json()["total_amount"] == 180
    assert (await async_client.get(selection)).json()["net_mass"] == 7
    checkout_context["current_user"] = seller
    assert (await async_client.get(selection + "?version=1")).json() == selected.json()
    assert (await async_client.get(selection)).json() == {
        **selected.json(), "net_mass": 7, "gross_mass": 9.5,
    }
    replacement = (await async_client.post(LISTS, json={"name": "Краткий", "items": rows[:1]})).json()
    assert (await async_client.put(selection, json={"price_list_id": replacement["id"]})).status_code == 200
    updated = (await async_client.get(url)).json()
    missing = next(i for i in updated["items"] if i["product_article"] == products[1].article)
    assert missing["price"] is None and missing["amount"] is None
    assert (await async_client.get(selection + "?version=1")).json() == selected.json()


async def test_manual_checkout_and_non_participant(async_client, checkout_context, products):
    seller, _ = products
    item = _checkout_item_slug_only(product_name="Ручная строка", product_type="Товар", slug=uuid4().hex)
    item["companyId"] = seller.company_id
    response = await async_client.post(PURCHASES + "/checkout", json={"items": [item]})
    deal = response.json()["deals"][0]
    assert deal["items"][0]["price"] is None
    url = f"{PURCHASES}/deals/{deal['id']}"
    selection = url + "/price-list"
    assert (await async_client.get(url)).json()["role"] == "buyer"
    assert (await async_client.get(url + "?role=buyer")).status_code == 200
    assert (await async_client.get(url + "?role=seller")).status_code == 403
    checkout_context["current_user"] = seller
    payload = {"name": "Ручной", "items": [{"article": "", "name": item["productName"], "price": 25}]}
    entry = (await async_client.post(LISTS, json=payload)).json()
    body = {"price_list_id": entry["id"]}
    selected = await async_client.put(selection, json=body)
    assert selected.json()["net_mass"] is None
    assert (await async_client.get(url)).json()["items"][0]["amount"] == 25

    async with AsyncSessionLocal() as db:
        company = Company(**_company_payload(uuid4().hex, 5555555555))
        db.add(company)
        await db.flush()
        other = User(email=f"{uuid4().hex}@example.com", phone="+79000000012", first_name="Чужая",
                     last_name="Компания", hashed_password="test", company_id=company.id, is_active=True)
        db.add(other)
        await db.commit()
        checkout_context["current_user"] = other
        try:
            assert (await async_client.get(selection)).status_code == 404
            assert (await async_client.put(selection, json=body)).status_code == 404
            assert (await async_client.get(url)).status_code == 404
            assert (await async_client.get(url + "?role=seller")).status_code == 404
        finally:
            await db.delete(other)
            await db.flush()
            await db.delete(company)
            await db.commit()

    checkout_context["current_user"] = seller
    seller_deal = (await async_client.get(url)).json()
    assert seller_deal["role"] == "seller"
    assert (await async_client.get(url + "?role=seller")).status_code == 200
    assert (await async_client.get(url + "?role=buyer")).status_code == 403
    assert (await async_client.get(selection + "?role=buyer")).status_code == 403
