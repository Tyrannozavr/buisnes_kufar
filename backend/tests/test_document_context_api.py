"""GET /deals/{id}/document-context — общий пакет данных бланков заказа."""

from datetime import datetime
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.api.authentication.dependencies import get_current_user
from app.api.authentication.models.user import User
from app.api.company.models.company import BusinessType, Company, TradeActivity
from app.api.company.models.fill_address import CompanyFillAddress, FillAddressKind
from app.api.company.models.official import CompanyOfficial
from app.api.purchases.models import Order
from app.db.base import AsyncSessionLocal
from app.main import app


def _company_payload(suffix: str, inn_seed: int) -> dict:
	return {
		"name": f"Ctx Company {suffix}",
		"slug": f"ctx-company-{suffix}",
		"type": "ООО",
		"trade_activity": TradeActivity.SELLER,
		"business_type": BusinessType.BOTH,
		"activity_type": "Тест",
		"description": "Тест",
		"country": "Россия",
		"federal_district": "ЦФО",
		"region": "Москва",
		"city": "Москва",
		"full_name": f"ООО Ctx {suffix}",
		"inn": f"{inn_seed:010d}",
		"ogrn": f"{inn_seed:013d}",
		"kpp": f"{(inn_seed % 10**9):09d}",
		"registration_date": datetime.utcnow(),
		"legal_address": "ул. Контекст, 1",
		"production_address": "ул. Контекст, 2",
		"phone": "+79000000000",
		"email": f"ctx-{suffix}@example.com",
		"vat_rate": 20,
		"is_active": True,
	}


@pytest.fixture
async def seeded_context():
	unique = uuid4().hex[:8]
	buyer_data = _company_payload(f"buyer-{unique}", 3000000000 + int(unique[:4], 16) % 899999999)
	seller_data = _company_payload(f"seller-{unique}", 4000000000 + int(unique[4:], 16) % 799999999)

	async with AsyncSessionLocal() as session:
		buyer_company = Company(**buyer_data)
		seller_company = Company(**seller_data)
		session.add_all([buyer_company, seller_company])
		await session.flush()
		official = CompanyOfficial(
			company_id=seller_company.id,
			position="Генеральный директор",
			full_name="Иванов Иван",
			is_base=True,
			base_document="Устава",
		)
		address = CompanyFillAddress(
			company_id=seller_company.id,
			kind=FillAddressKind.LOADING,
			address="Склад, д. 5",
			is_default=True,
		)
		session.add_all([official, address])
		user = User(
			email=f"ctx-user-{unique}@example.com",
			phone="+79001112233",
			first_name="Test",
			last_name="User",
			hashed_password="test",
			is_active=True,
			company_id=buyer_company.id,
		)
		session.add(user)
		await session.commit()
		await session.refresh(user)
		await session.refresh(buyer_company)
		await session.refresh(seller_company)
		context = {
			"user_id": user.id,
			"buyer_company_id": buyer_company.id,
			"seller_company_id": seller_company.id,
			"current_user": user,
		}

	app.dependency_overrides[get_current_user] = lambda: context["current_user"]
	yield context
	app.dependency_overrides.pop(get_current_user, None)

	async with AsyncSessionLocal() as session:
		await session.execute(
			delete(Order).where(
				(Order.buyer_company_id == context["buyer_company_id"])
				| (Order.seller_company_id == context["seller_company_id"])
			)
		)
		await session.execute(delete(CompanyOfficial).where(CompanyOfficial.company_id == context["seller_company_id"]))
		await session.execute(
			delete(CompanyFillAddress).where(CompanyFillAddress.company_id == context["seller_company_id"])
		)
		await session.execute(delete(User).where(User.id == context["user_id"]))
		await session.execute(
			delete(Company).where(
				Company.id.in_([context["buyer_company_id"], context["seller_company_id"]])
			)
		)
		await session.commit()


@pytest.fixture
async def client():
	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
		yield ac


@pytest.mark.asyncio
async def test_document_context_contains_parties(client: AsyncClient, seeded_context: dict):
	create_resp = await client.post(
		"/api/v1/purchases/deals",
		json={
			"seller_company_id": seeded_context["seller_company_id"],
			"deal_type": "Товары",
			"items": [
				{
					"article": None,
					"quantity": 1,
					"product_name": "Товар",
					"unit_of_measurement": "шт",
					"price": 10.0,
				}
			],
			"comments": "",
		},
	)
	assert create_resp.status_code == 200, create_resp.text
	deal_id = create_resp.json()["id"]

	response = await client.get(f"/api/v1/purchases/deals/{deal_id}/document-context")
	assert response.status_code == 200, response.text
	data = response.json()
	assert data["deal_id"] == deal_id
	assert data["seller"]["company_id"] == seeded_context["seller_company_id"]
	assert data["seller"]["vat_rate"] == 20
	assert data["seller"]["officials"][0]["full_name"] == "Иванов Иван"
	assert data["seller"]["fill_addresses"][0]["address"] == "Склад, д. 5"
	assert data["seller"]["fill_addresses"][0]["kind"] == "loading"
	assert data["buyer"]["company_id"] == seeded_context["buyer_company_id"]
	assert data["carriers"] == []
	assert data["transport_documents"] == []


@pytest.mark.asyncio
async def test_document_context_404(client: AsyncClient, seeded_context: dict):
	response = await client.get("/api/v1/purchases/deals/999999/document-context")
	assert response.status_code == 404
