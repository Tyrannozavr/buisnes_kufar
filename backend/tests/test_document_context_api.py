"""GET /deals/{id}/document-context — общий пакет данных бланков заказа."""

from datetime import date, datetime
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
from app.core.security import create_access_token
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
			role="director",
			position="Генеральный директор",
			full_name="Иванов Иван",
			is_base=True,
			base_document="Устава",
			base_document_number="001/А",
			base_document_date=date(2026, 1, 2),
		)
		address = CompanyFillAddress(
			company_id=seller_company.id,
			kind=FillAddressKind.LOADING,
			address="Склад, д. 5",
			is_default=True,
		)
		accountant = CompanyOfficial(
			company_id=seller_company.id,
			role="accountant",
			position="Главный бухгалтер",
			full_name="Смирнова Елена",
		)
		session.add_all([official, accountant, address])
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
			"seller_director_id": official.id,
			"seller_accountant_id": accountant.id,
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
		await session.execute(delete(CompanyOfficial).where(
			CompanyOfficial.company_id.in_([context["seller_company_id"], context["buyer_company_id"]])
		))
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
	officials = {item["role"]: item for item in data["seller"]["officials"]}
	assert officials["director"]["full_name"] == "Иванов Иван"
	assert officials["director"]["base_document_number"] == "001/А"
	assert officials["director"]["base_document_date"] == "2026-01-02"
	assert officials["accountant"]["full_name"] == "Смирнова Елена"
	assert officials["accountant"]["position"] == "Главный бухгалтер"
	assert data["seller"]["fill_addresses"][0]["address"] == "Склад, д. 5"
	assert data["seller"]["fill_addresses"][0]["kind"] == "loading"
	assert data["buyer"]["company_id"] == seeded_context["buyer_company_id"]
	assert data["carriers"] == []
	assert data["transport_documents"] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("role", [None, "director", "accountant"])
async def test_official_basis(client: AsyncClient, seeded_context: dict, role):
	token = create_access_token({"sub": str(seeded_context["user_id"])})
	client.headers["Authorization"] = f"Bearer {token}"
	url = "/api/v1/company/me/officials"
	basis = dict(base_document="приказа", base_document_name="Назначение",
	             base_document_number="001/Б", base_document_date="2026-02-02")
	payload = dict(role=role, position="Эксперт", full_name="Петров Иван", is_base=True, **basis)
	created = await client.post(url, json=payload)
	assert created.status_code == 200, created.text
	item = f"{url}/{created.json()['id']}"
	assert (await client.put(item, json={"base_document_date": "2026-02-30"})).status_code == 422
	assert (await client.patch(item, json={"position": "Старший эксперт"})).status_code == 200
	company = (await client.get("/api/v1/company/me")).json()
	assert basis.items() <= company["officials"][0].items()
	updated = await client.put(item, json={"base_document_number": "002/Б"})
	assert updated.json()["base_document_number"] == "002/Б"
	assert updated.json()["base_document_name"] == "Назначение"
	cleared = await client.put(item, json={"is_base": False})
	assert all(cleared.json()[key] is None for key in basis)


@pytest.mark.asyncio
async def test_profile_switch_to_ip_and_back(client: AsyncClient, seeded_context: dict):
	token = create_access_token({"sub": str(seeded_context["user_id"])})
	client.headers["Authorization"] = f"Bearer {token}"
	url = "/api/v1/company/me"
	before = (await client.get(url)).json()
	company = {key: before[key] for key in ("type", "inn", "ogrn", "kpp")}
	ip = {"type": "ИП", "inn": "77" + company["inn"], "ogrn": "32" + company["ogrn"],
	      "registration_date": "2026-02-21"}
	assert (await client.put(url, json={"type": "ИП"})).status_code == 422
	result = await client.put(url, json=ip)
	assert result.status_code == 200, result.text
	assert result.json()["kpp"] == ""
	assert (await client.put(url, json={"kpp": "770701001"})).json()["kpp"] == ""
	saved = (await client.get(url)).json()
	assert saved["type"] == "ИП"
	assert saved["ogrn"] == ip["ogrn"]
	assert saved["registration_date"].startswith("2026-02-21")
	assert (await client.put(url, json={**company, "kpp": ""})).status_code == 422
	assert (await client.put(url, json=company)).json()["kpp"] == company["kpp"]


@pytest.mark.asyncio
async def test_document_context_404(client: AsyncClient, seeded_context: dict):
	response = await client.get("/api/v1/purchases/deals/999999/document-context")
	assert response.status_code == 404


@pytest.mark.asyncio
async def test_director_in_company_registry(client: AsyncClient, seeded_context: dict):
	"""Одинаковая должность не делает сотрудника руководителем автоматически."""
	token = create_access_token({"sub": str(seeded_context["user_id"])})
	client.headers["Authorization"] = f"Bearer {token}"
	url = "/api/v1/company/me/officials"
	person = {"position": "Директор", "full_name": "Сидорова Анна"}
	employee = await client.post(url, json=person)
	assert employee.status_code == 200, employee.text
	assert employee.json()["role"] is None

	payload = {**person, "role": "director", "full_name": "Петров Иван"}
	created = await client.post(url, json=payload)
	assert created.status_code == 200, created.text
	director_url = f"{url}/{created.json()['id']}"
	assert (await client.post(url, json=payload)).status_code == 409
	assert (await client.patch(director_url, json={"position": "  "})).status_code == 422
	changed = await client.patch(director_url, json={"position": "Президент"})
	assert changed.status_code == 200, changed.text
	assert changed.json()["role"] == "director"

	company = await client.get("/api/v1/company/me")
	assert company.status_code == 200, company.text
	directors = [item for item in company.json()["officials"] if item["role"] == "director"]
	assert len(directors) == 1
	assert directors[0]["position"] == "Президент"
	assert directors[0]["full_name"] == payload["full_name"]

	foreign_url = f"{url}/{seeded_context['seller_director_id']}"
	assert (await client.delete(foreign_url)).status_code == 404
	assert (await client.delete(director_url)).status_code == 200
	assert (await client.get(url)).json() == [employee.json()]
	assert (await client.post(url, json=payload)).status_code == 200


@pytest.mark.asyncio
async def test_accountant_in_company_registry(client: AsyncClient, seeded_context: dict):
	token = create_access_token({"sub": str(seeded_context["user_id"])})
	client.headers["Authorization"] = f"Bearer {token}"
	url = "/api/v1/company/me/officials"
	director = await client.post(url, json={
		"role": "director", "position": "Президент", "full_name": "Петров Иван",
	})
	assert director.status_code == 200, director.text
	payload = {"role": "accountant", "position": "Бухгалтер", "full_name": "Сидорова Анна"}
	created = await client.post(url, json=payload)
	assert created.status_code == 200, created.text
	accountant_url = f"{url}/{created.json()['id']}"
	duplicate = await client.post(url, json=payload)
	assert duplicate.status_code == 409
	assert duplicate.json()["detail"] == "У компании уже есть бухгалтер"
	director_url = f"{url}/{director.json()['id']}"
	assert (await client.patch(director_url, json={"role": "accountant"})).status_code == 409
	foreign_url = f"{url}/{seeded_context['seller_accountant_id']}"
	assert (await client.patch(foreign_url, json={"role": None})).status_code == 404
	changed = await client.patch(accountant_url, json={"position": " Главный бухгалтер "})
	assert changed.status_code == 200, changed.text
	assert changed.json()["position"] == "Главный бухгалтер"
	assert changed.json()["role"] == "accountant"
	company = await client.get("/api/v1/company/me")
	assert {item["role"]: item["id"] for item in company.json()["officials"]} == {
		"director": director.json()["id"], "accountant": created.json()["id"],
	}
	assert (await client.delete(accountant_url)).status_code == 200
	assert (await client.get(url)).json() == [director.json()]
	assert (await client.post(url, json=payload)).status_code == 200
