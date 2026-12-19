"""Веса товара и тип по умолчанию — этап 7.3 (ТЗ_15)."""
from datetime import datetime
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.api.authentication.dependencies import get_current_user
from app.api.authentication.models.user import User
from app.api.company.models.company import BusinessType, Company, TradeActivity
from app.api.products.models.product import Product
from app.api.products.schemas.product import ProductCreate, ProductUpdate
from app.db.base import AsyncSessionLocal
from app.main import app


def _company_payload(suffix: str, inn_seed: int) -> dict:
	return {
		"name": f"Prod Co {suffix}",
		"slug": f"prod-co-{suffix}",
		"type": "ООО",
		"trade_activity": TradeActivity.SELLER,
		"business_type": BusinessType.GOODS,
		"activity_type": "Торговля",
		"description": "Тест",
		"inn": f"{inn_seed:010d}",
		"ogrn": f"{inn_seed:013d}",
		"kpp": f"{(inn_seed % 10**9):09d}",
		"country": "Россия",
		"federal_district": "ЦФО",
		"region": "Москва",
		"city": "Москва",
		"full_name": f"ООО Prod {suffix}",
		"registration_date": datetime.utcnow(),
		"legal_address": "ул. Тест, 1",
		"production_address": "ул. Тест, 2",
		"phone": "+79000000001",
		"email": f"prod-{suffix}@example.com",
		"website": "https://example.com",
		"is_active": True,
	}


def test_goods_require_both_weights_but_services_do_not():
	data = dict(name="Тест", article="T", price=50, unit_of_measurement="шт")
	for weights in ({}, {"net_weight": 1}, {"gross_weight": 2}):
		with pytest.raises(ValueError, match="нетто и брутто"):
			ProductCreate(**data, **weights)
	assert ProductCreate(**data, type="Услуга").gross_weight is None


def test_accounting_code_optional_and_clearable():
	assert ProductUpdate().model_dump(exclude_unset=True) == {}
	assert ProductUpdate(accounting_code="  ").model_dump(exclude_unset=True) == {"accounting_code": None}
	assert ProductUpdate(accounting_code=" 0001-А ").accounting_code == "0001-А"


@pytest.mark.asyncio
async def test_create_and_update_product_weights():
	suffix = uuid4().hex[:8]
	seed = 7900000000 + int(suffix[:4], 16) % 80000000
	async with AsyncSessionLocal() as session:
		company = Company(**_company_payload(suffix, seed))
		session.add(company)
		await session.flush()
		user = User(
			email=f"prod-{suffix}@test.local",
			phone="+79009990033",
			first_name="Prod",
			last_name="Test",
			hashed_password="x",
			company_id=company.id,
			is_active=True,
		)
		session.add(user)
		await session.commit()
		company_id, user_id = company.id, user.id

	async def _override():
		async with AsyncSessionLocal() as session:
			return await session.get(User, user_id)

	app.dependency_overrides[get_current_user] = _override
	try:
		transport = ASGITransport(app=app)
		async with AsyncClient(transport=transport, base_url="http://test") as client:
			units = await client.get("/api/v1/purchases/units")
			assert units.status_code == 200, units.text
			symbols = {unit["code"]: unit["symbol"] for unit in units.json()}
			millimetre = symbols.get("003", "мм")
			created = await client.post(
				"/api/v1/me/products",
				json={
					"name": f"Товар вес {suffix}",
					"accounting_code": "000042",
					"article": f"ART-{suffix[:6]}",
					"price": 100.0,
					"unit_of_measurement": "кг",
					"net_weight": 1.5,
					"gross_weight": 1.8,
					"characteristics": [],
				},
			)
			assert created.status_code in (200, 201), created.text
			body = created.json()
			product_id = body["id"]
			assert body["accounting_code"] == "000042"
			public = await client.get(f"/api/v1/products/{product_id}")
			assert public.status_code == 200, public.text
			assert "accounting_code" not in public.json()
			assert body["type"] == "Товар"
			assert body["unit_of_measurement"] == "кг"
			assert body["net_weight"] == 1.5
			assert body["gross_weight"] == 1.8

			for method in (client.put, client.patch):
				invalid = await method(f"/api/v1/me/products/{product_id}", json={"gross_weight": None})
				assert invalid.status_code == 422

			updated = await client.put(
				f"/api/v1/me/products/{product_id}",
				json={
					"name": body["name"],
					"article": body["article"],
					"type": "Товар",
					"price": 100.0,
					"unit_of_measurement": millimetre,
					"net_weight": 2.0,
					"gross_weight": 2.1,
					"characteristics": [],
				},
			)
			assert updated.status_code == 200, updated.text
			assert updated.json()["net_weight"] == 2.0
			assert updated.json()["gross_weight"] == 2.1
			assert updated.json()["slug"] == body["slug"]
			saved = await client.get(f"/api/v1/me/products/{product_id}")
			assert saved.status_code == 200, saved.text
			assert saved.json()["unit_of_measurement"] == "мм"
			assert saved.json()["accounting_code"] == "000042"
			for code in ("001-А", None):
				changed = await client.put(f"/api/v1/me/products/{product_id}", json={"accounting_code": code})
				assert changed.status_code == 200, changed.text
				assert changed.json()["accounting_code"] == code
				assert changed.json()["article"] == body["article"]

			uploaded = await client.post(
				"/api/v1/me/products/with-images",
				files={key: (None, value) for key, value in {
					"name": f"Форма {suffix}", "article": suffix, "price": "10",
					"unit_of_measurement": "шт", "accounting_code": "0007",
					"net_weight": "1.2", "gross_weight": "1.5",
				}.items()},
			)
			assert uploaded.status_code == 200, uploaded.text
			assert uploaded.json()["accounting_code"] == "0007"

			expected_ids = [product_id, uploaded.json()["id"]]
			for price in (101, 102):
				edited = await client.put(f"/api/v1/me/products/{product_id}", json={"price": price})
				assert edited.status_code == 200, edited.text
				catalog = await client.get("/api/v1/me/products?include_hidden=true&include_deleted=true")
				assert [item["id"] for item in catalog.json()["products"]] == expected_ids
				page = await client.get("/api/v1/me/products?skip=1&limit=1")
				assert [item["id"] for item in page.json()["products"]] == expected_ids[1:]
	finally:
		app.dependency_overrides.pop(get_current_user, None)
		async with AsyncSessionLocal() as session:
			await session.execute(delete(Product).where(Product.company_id == company_id))
			await session.execute(delete(User).where(User.id == user_id))
			await session.execute(delete(Company).where(Company.id == company_id))
			await session.commit()
