"""Каталог «Продавцы»: только компании с trade_activity = Продавец."""
from datetime import datetime
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.api.company.models.company import BusinessType, Company, TradeActivity
from app.db.base import AsyncSessionLocal
from app.main import app


def _payload(suffix: str, inn: str, *, trade: TradeActivity) -> dict:
	return {
		"name": f"Seller Cat {suffix}",
		"slug": f"seller-cat-{suffix}",
		"type": "ООО",
		"trade_activity": trade,
		"business_type": BusinessType.GOODS,
		"activity_type": "Торговля",
		"description": "Тест каталога продавцов",
		"inn": inn,
		"ogrn": f"{inn}00"[:13].ljust(13, "0"),
		"kpp": "770701001",
		"country": "Россия",
		"federal_district": "ЦФО",
		"region": "Москва",
		"city": "Москва",
		"full_name": f"ООО Каталог {suffix}",
		"registration_date": datetime.utcnow(),
		"legal_address": "ул. Тест, 1",
		"production_address": "ул. Тест, 2",
		"phone": "+79000000001",
		"email": f"seller-cat-{suffix}@example.com",
		"website": "https://example.com",
		"is_active": True,
	}


@pytest.mark.asyncio
async def test_sellers_search_returns_only_sellers():
	suffix = uuid4().hex[:8]
	base_inn = int(f"77{int(suffix[:6], 16) % 10**8:08d}"[:10])
	async with AsyncSessionLocal() as session:
		seller = Company(**_payload(f"sel-{suffix}", f"{base_inn:010d}", trade=TradeActivity.SELLER))
		producer = Company(
			**_payload(f"prd-{suffix}", f"{(base_inn + 1) % 10**10:010d}", trade=TradeActivity.PRODUCER)
		)
		carrier = Company(
			**_payload(f"car-{suffix}", f"{(base_inn + 2) % 10**10:010d}", trade=TradeActivity.CARRIER)
		)
		session.add_all([seller, producer, carrier])
		await session.commit()
		seller_id, producer_id, carrier_id = seller.id, producer.id, carrier.id

	try:
		transport = ASGITransport(app=app)
		async with AsyncClient(transport=transport, base_url="http://test") as client:
			response = await client.post(
				"/api/v1/companies/sellers/search",
				json={"search": suffix, "skip": 0, "limit": 50},
			)
			assert response.status_code == 200, response.text
			ids = {row["id"] for row in response.json()["data"]}
			assert seller_id in ids
			assert producer_id not in ids
			assert carrier_id not in ids
			assert all(row["trade_activity"] == "Продавец" for row in response.json()["data"])
	finally:
		async with AsyncSessionLocal() as session:
			await session.execute(
				delete(Company).where(Company.id.in_([seller_id, producer_id, carrier_id]))
			)
			await session.commit()
