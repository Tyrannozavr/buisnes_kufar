import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app.api.authentication.dependencies import get_current_user
from app.api.authentication.models.user import User
from app.api.company.models.company import Company
from app.api.purchases.closing import CLOSING_TYPES
from app.api.purchases.models import Order, OrderType
from app.db import base
from app.main import app
from tests.test_bill_document_type import _company_payload


@pytest.fixture
async def deals():
    users = []
    ids = [uuid4().int % 1000000000 + 1000000 for _ in range(2)]
    async with base.AsyncSessionLocal() as db:
        for i in range(3):
            company = Company(**_company_payload(uuid4().hex, 8300000000 + i))
            db.add(company)
            await db.flush()
            user = User(company_id=company.id, first_name="А", last_name="Б", email=company.email,
                        phone=f"+7900100150{i}", hashed_password="test", is_active=True)
            db.add(user)
            users.append(user)
        for i, order_id in enumerate(ids):
            db.add(Order(id=order_id, version=1, buyer_order_number=str(i), seller_order_number=str(i),
                         seller_company_id=users[0].company_id, buyer_company_id=users[1].company_id,
                         deal_type=OrderType.GOODS))
        await db.commit()
    app.dependency_overrides[get_current_user] = lambda: users[0]
    try:
        yield [f"/api/v1/purchases/deals/{i}" for i in ids], users, ids
    finally:
        app.dependency_overrides.pop(get_current_user)
        async with base.AsyncSessionLocal() as db:
            await db.execute(delete(Order).where(Order.id.in_(ids)))
            await db.execute(delete(User).where(User.id.in_([u.id for u in users])))
            await db.execute(delete(Company).where(Company.id.in_([u.company_id for u in users])))
            await db.commit()


@pytest.mark.asyncio
async def test_closing_private_and_replace(async_client, deals):
    (url, _), users, ids = deals
    endpoint = url + "/closing-document"
    assert (await async_client.post(endpoint, json={"doc_type": "OTHER"})).status_code == 422
    for kind in CLOSING_TYPES:
        response = await async_client.post(endpoint, json={"doc_type": kind})
        assert response.status_code == 200, response.text
        assert response.json()["number"] == "000001"
    async with base.AsyncSessionLocal() as db:
        order = await db.scalar(select(Order).where(Order.id == ids[0]))
        order.closing_documents = [{**doc, "payload": {"private": True}} for doc in order.closing_documents]
        await db.commit()
    for method, target in [(async_client.put, url), (async_client.post, url + "/versions")]:
        response = await method(target, json={"comments": "update", "closing_documents": []})
        assert response.status_code == 200, response.text
        assert len(response.json()["closing_documents"]) == 7
        assert "payload" not in response.text
    conflict = await async_client.post(endpoint)
    assert conflict.status_code == 409 and "payload" not in conflict.text
    assert (await async_client.post(endpoint, json={"replace": True})).status_code == 409
    replacement = {"replace": True, "expected_number": "000001"}
    new = await async_client.post(endpoint, json=replacement)
    assert new.json()["number"] == "000002"
    assert (await async_client.post(endpoint, json=replacement)).status_code == 409
    async with base.AsyncSessionLocal() as db:
        docs = await db.scalar(select(Order.closing_documents).where(Order.id == ids[0], Order.version == 2))
        assert len(docs) == 7 and docs[-1] == new.json()
        assert all(doc["payload"]["private"] for doc in docs[:-1])
    app.dependency_overrides[get_current_user] = lambda: users[1]
    rejected = await async_client.post(url + "/changes/reject")
    assert rejected.status_code == 200, rejected.text
    buyer_view = await async_client.get(url)
    assert "payload" not in buyer_view.text
    assert buyer_view.json()["closing_documents"][-1] == new.json()
    assert (await async_client.post(endpoint)).status_code == 403
    app.dependency_overrides[get_current_user] = lambda: users[2]
    assert (await async_client.post(endpoint)).status_code == 404


@pytest.mark.asyncio
async def test_concurrent_creation_and_replacement(async_client, deals):
    urls, _, _ = deals
    a, b = [url + "/closing-document" for url in urls]
    results = await asyncio.gather(*(async_client.post(url) for url in (a, b, a)))
    assert sorted(r.status_code for r in results) == [200, 200, 409]
    assert sorted(r.json()["number"] for r in results if r.status_code == 200) == ["000001", "000002"]
    body = {"replace": True, "expected_number": results[1].json()["number"]}
    results = await asyncio.gather(*(async_client.post(b, json=body) for _ in range(2)))
    assert sorted(r.status_code for r in results) == [200, 409]
    assert next(r.json()["number"] for r in results if r.status_code == 200) == "000003"
