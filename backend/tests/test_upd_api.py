import sys
from datetime import datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.authentication.dependencies import get_current_user
from app.api.authentication.models.user import User
from app.api.company.models.company import Company
from app.api.company.models.fill_address import CompanyFillAddress
from app.api.company.models.official import CompanyOfficial
from app.api.messages.models.message import Message
from app.api.purchases.models import Order, OrderItem, OrderType, SupplyContract, UnitOfMeasurement
from app.api.upd import scans
from app.db import base
from app.db.dependencies import get_async_db
from app.main import app
from tests.test_bill_document_type import _company_payload


@pytest.fixture
async def upd(monkeypatch, tmp_path):
    monkeypatch.setattr(scans, "ROOT", tmp_path)
    monkeypatch.setattr("app.api.chats.tasks.enqueue_message_email_notify", lambda **kwargs: None)
    async with base.engine.connect() as conn:
        transaction = await conn.begin()
        async with AsyncSession(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False) as db:
            users = []
            for i in range(3):
                company = Company(**_company_payload(uuid4().hex, 8100000000 + i))
                db.add(company)
                await db.flush()
                user = User(company_id=company.id, first_name="А", last_name="Б",
                            email=company.email, phone=f"+7900100100{i}", hashed_password="test", is_active=True)
                users.append(user)
                db.add(user)
            seller, buyer, _ = users
            db.add_all([
                CompanyOfficial(company_id=seller.company_id, full_name="Иванов Иван Иванович",
                                position="Директор", role="director"),
                CompanyFillAddress(company_id=seller.company_id, kind="loading", address="Лесная"),
                CompanyFillAddress(company_id=seller.company_id, kind="loading", address="Полевая", is_default=True),
                CompanyFillAddress(company_id=buyer.company_id, kind="receiving", address="Садовая"),
                UnitOfMeasurement(name="Штука", symbol="шт", code="796"),
            ])
            orders = []
            for version in (1, 2):
                order = Order(
                    id=831127, version=version, buyer_order_number="111", seller_order_number="222",
                    seller_company_id=seller.company_id, buyer_company_id=buyer.company_id,
                    deal_type=OrderType.GOODS, seller_vat_rate=17, amount_with_vat_rate=True,
                    bill_number="000222",
                    net_mass=5, gross_mass=7,
                    price_list_snapshot={"items": [{"article": "A", "price": 99, "excise": 2.01}]},
                    closing_documents=[{"type": "OTHER"}, {"type": "UPD", "number": str(version),
                                                            "date": "2026-12-19", "name": "УПД"}],
                    order_items=[OrderItem(product_name="Тест", product_article="A", quantity=1.5,
                                           unit_of_measurement="шт.", price=10.01, amount=15.02, position=1)],
                )
                db.add(order)
                orders.append(order)
            await db.commit()
            state = {"user": seller}
            app.dependency_overrides[get_current_user] = lambda: state["user"]
            app.dependency_overrides[get_async_db] = lambda: db
            try:
                yield "/api/v1/upd/831127", db, state, users, orders
            finally:
                app.dependency_overrides.pop(get_current_user)
                app.dependency_overrides.pop(get_async_db)
                await transaction.rollback()


@pytest.mark.asyncio
async def test_unpriced_order_requires_prices_before_upd(upd, async_client):
    url, db, _, _, orders = upd
    orders[-1].order_items[0].price = None
    await db.commit()
    response = await async_client.get(url)
    assert response.status_code == 200
    data = response.json()
    assert data["document"] is None and "цены" in data["warning"]
    orders[-1].order_items[0].price = 10.01
    await db.commit()
    doc = (await async_client.get(url)).json()["document"]
    orders[-1].order_items[0].price = None
    await db.commit()
    assert (await async_client.put(url, json=doc)).status_code == 409
    assert (await async_client.get(url + "/export/docx")).status_code == 409
    orders[-1].order_items[0].price = 10.01
    await db.commit()


@pytest.mark.asyncio
async def test_upd_without_bill_returns_warning(upd, async_client):
    url, db, _, _, orders = upd
    orders[-1].bill_number = None
    await db.commit()
    data = (await async_client.get(url)).json()
    assert data["document"]["number"] == "000002"
    assert data["warning"] == "Сначала оформите счёт."


@pytest.mark.asyncio
async def test_saved_upd_readable_after_price_removed(upd, async_client):
    url, db, _, _, orders = upd
    doc = (await async_client.get(url)).json()["document"]
    assert (await async_client.put(url, json=doc)).status_code == 200
    orders[-1].order_items[0].price = None
    await db.commit()
    assert (await async_client.get(url)).json()["document"] == doc


@pytest.mark.asyncio
async def test_defaults_and_save(upd, async_client):
    url, db, state, users, orders = upd
    data = (await async_client.get(url)).json()
    doc = data["document"]
    assert data["defaults"] == doc and data["can_edit"]
    assert data["loading_addresses"] == ["Полевая", "Лесная"]
    assert doc["shipper"] == "Полевая" and doc["consignee"] == "Садовая"
    assert doc["director"] == doc["accountant"] == "Иванов И.И."
    assert doc["number"] == "000002" and doc["status"] == 1
    assert "5" in doc["transport"] and "7" in doc["transport"]
    item = doc["items"][0]
    assert item["vat_rate"] == 17 and item["unit_code"] == "796"
    assert item["subtotal"] == 15.02 and item["excise"] == 3.02
    assert doc["vat"] == 2.55 and doc["total"] == 20.59
    assert len((await async_client.get("/api/v1/upd/currencies")).json()) == 5
    assert (await async_client.put(url, json={**doc, "currency": "123"})).status_code == 422
    assert (await async_client.put(url, json={**doc, "number": "000001"})).status_code == 409
    assert (await async_client.put(url, json={**doc, "status": 2})).status_code == 409
    item["total"] = doc["total"] = 777
    doc["overrides"] = {"title": "Новый заголовок"}
    saved = (await async_client.put(url, json=doc)).json()
    assert saved["document"]["total"] == saved["document"]["items"][0]["total"] == 20.59
    assert saved == (await async_client.get(url)).json()
    await db.refresh(orders[0])
    assert "payload" not in orders[0].closing_documents[1]
    assert orders[1].closing_documents[0] == {"type": "OTHER"}
    state["user"] = users[1]
    assert (await async_client.get(url)).json()["document"]["overrides"] == {}
    assert (await async_client.put(url, json=doc)).status_code == 403
    assert (await async_client.post(url + "/send")).status_code == 403
    state["user"] = users[2]
    assert (await async_client.get(url)).status_code == 404


@pytest.mark.asyncio
async def test_ip_and_export_contract(upd, async_client, monkeypatch):
    url, db, state, users, orders = upd
    seller = await db.get(Company, users[0].company_id)
    seller.type = "ИП"
    seller.ogrn = "123456789012345"
    seller.vat_rate = 7
    orders[-1].seller_vat_rate = None
    await db.commit()

    async def export_upd(document, fmt):
        return {"doc": document, "format": fmt}

    monkeypatch.setitem(sys.modules, "app.api.upd.export", SimpleNamespace(export_upd=export_upd))
    for fmt in ("docx", "pdf"):
        result = (await async_client.get(url + "/export/" + fmt)).json()
        assert result["format"] == fmt
        doc = result["doc"]
        assert doc["is_ip"] and not doc["accountant"]
        assert doc["ogrnip"].startswith(seller.ogrn + "/")
        assert doc["seller"]["inn_kpp"] == seller.inn
        assert doc["items"][0]["vat_rate"] == 7 and doc["total"] == 19.09
    assert (await async_client.get(url + "/export/html")).status_code == 422
    state["user"] = users[2]
    assert (await async_client.get(url + "/export/pdf")).status_code == 404


@pytest.mark.asyncio
async def test_send_and_scans(upd, async_client):
    url, db, state, users, orders = upd
    invalid = await async_client.post(url + "/scans", files={"file": ("x.pdf", b"html")})
    assert invalid.status_code == 415
    content = b"%PDF-1.4\nsample\n%%EOF"
    result = await async_client.post(url + "/scans", files={"file": ("../файл.pdf", content)})
    scan = result.json()["scans"][0]
    assert scan["name"] == "файл.pdf"
    assert (await async_client.get(scan["url"])).content == content
    state["user"] = users[1]
    assert (await async_client.get(scan["url"])).status_code == 404
    state["user"] = users[0]
    sent = (await async_client.post(url + "/send")).json()
    assert sent["sent_at"] and "УПД" in (await db.scalar(select(Message.content).where(
        Message.sender_user_id == users[0].id)))
    edited = {**sent["document"], "shipper": "Черновик"}
    assert (await async_client.put(url, json=edited)).status_code == 200
    state["user"] = users[1]
    received = (await async_client.get(url)).json()
    assert not received["can_edit"] and received["document"] == sent["document"]
    assert (await async_client.get(scan["url"])).content == content
    orders[1].closing_documents = [{"type": "UPD", "number": "3", "date": "2026-12-20"}]
    orders[1].amount_with_vat_rate = False
    await db.commit()
    replaced = (await async_client.get(url)).json()
    assert not replaced["scans"] and replaced["sent_at"] is None
    assert replaced["document"]["status"] == 2 and replaced["document"]["vat"] == 0
    assert (await async_client.get(scan["url"])).status_code == 404


@pytest.mark.asyncio
async def test_upd_uses_pair_supply_contract_shown_in_sales(upd, async_client):
    url, db, _, users, orders = upd
    seller, buyer = users[0], users[1]
    db.add(SupplyContract(
        number="00008",
        date=datetime(2026, 12, 24),
        seller_company_id=seller.company_id,
        buyer_company_id=buyer.company_id,
    ))
    await db.commit()
    assert orders[-1].supply_contract_id is None
    doc = (await async_client.get(url)).json()["document"]
    assert doc["contract"] == "Договор поставки №00008 от 24.12.2026"
