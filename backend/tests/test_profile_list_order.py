from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.api.authentication.models.employee import Employee
from app.api.authentication.models.user import User
from app.api.authentication.repositories.employee_repository import EmployeeRepository
from app.api.authentication.repositories.user_repository import UserRepository
from app.api.company.models.announcement import Announcement
from app.api.company.models.company import BusinessType, Company, TradeActivity
from app.api.company.models.fleet import CompanyVehicle
from app.api.company.models.official import CompanyOfficial
from app.api.company.repositories.announcement_repository import AnnouncementRepository
from app.api.company.repositories.company_official_repository import CompanyOfficialRepository
from app.api.company.repositories.company_repository import CompanyRepository
from app.api.products.models.product import Product, ProductType
from app.api.products.repositories.my_products_repository import MyProductsRepository
from app.api.shipments import router as shipments
from app.api.shipments.models import RequestFavorite, Shipment, ShipmentRequest, VehicleFavorite
from app.db import base

pytestmark = pytest.mark.asyncio


def make_company():
    return Company(
        name="Тест", full_name="ООО Тест", slug=uuid4().hex, type="ООО",
        trade_activity=TradeActivity.SELLER, business_type=BusinessType.GOODS,
        activity_type="Торговля", country="РФ", federal_district="ЦФО", region="Москва",
        city="Москва", kpp="123456789", registration_date=datetime(2020, 1, 1),
        legal_address="Москва", phone="123", email="test@example.org",
    )


@pytest.fixture
async def profile():
    async with base.AsyncSessionLocal() as db:
        company = make_company()
        db.add(company)
        await db.flush()
        yield db, company.id
    await base.engine.dispose()


async def test_officials_after_edit_in_registry_and_company(profile):
    db, cid = profile
    rows = [CompanyOfficial(company_id=cid, position="Менеджер", full_name=str(i)) for i in range(3)]
    db.add_all(rows)
    await db.flush()
    rows[0].full_name = "Изменено"
    await db.flush()
    expected = [row.id for row in rows]
    registry = await CompanyOfficialRepository(db, cid).list_officials()
    company = await CompanyRepository(db).get_by_id(cid)
    assert [row.id for row in registry] == expected
    assert [row.id for row in company.officials] == expected


async def test_users_and_products_after_edit(profile):
    db, cid = profile
    users = [User(company_id=cid, email=f"{uuid4().hex}@example.org", phone="123") for _ in range(3)]
    goods = [
        Product(company_id=cid, name="Товар", slug=uuid4().hex, article=str(i),
                type=ProductType.GOOD, price=10, unit_of_measurement="шт")
        for i in range(3)
    ]
    db.add_all(users + goods)
    await db.flush()
    users[0].position = "Менеджер"
    goods[0].name = "Изменено"
    await db.flush()
    products = MyProductsRepository(db)
    for i in range(3):
        assert await UserRepository(db).get_users_by_company_id(cid, i + 1, 1) == ([users[i]], 3)
        assert await products.get_all_products(users[0].id, i, 1) == ([goods[i]], 3)
        assert await products.get_products_by_type(users[0].id, ProductType.GOOD, i, 1) == ([goods[i]], 3)


async def test_date_first_then_descending_id_across_pages(profile):
    db, cid = profile
    dates = [datetime(2026, 1, day) for day in (1, 1, 2, 1)]
    ads = [
        Announcement(company_id=cid, title="Тест", content="Текст", category="Тест",
                     created_at=date, published=True) for date in dates
    ]
    staff = [
        Employee(company_id=cid, email=f"{uuid4().hex}@example.org",
                 created_at=date.replace(tzinfo=timezone.utc)) for date in dates
    ]
    db.add_all(ads + staff)
    await db.flush()
    repo = AnnouncementRepository(db)
    for fetch, rows in (
        (repo.get_by_company_id, ads),
        (repo.get_published_by_company_id, ads),
        (EmployeeRepository(db).get_employees_by_company, staff),
    ):
        assert await fetch(cid, 1, 2) == ([rows[2], rows[3]], 4)
        assert await fetch(cid, 2, 2) == ([rows[1], rows[0]], 4)


async def test_shipment_lists_and_favorite_ids(profile):
    db, cid = profile
    user = User(company_id=cid)
    now = datetime.utcnow()
    clients = [make_company() for _ in range(3)]
    db.add_all(clients)
    await db.flush()
    requests = [
        ShipmentRequest(client_company_id=client.id, carrier_company_id=cid, updated_at=now,
                        expires_at=now + timedelta(days=1), is_highlighted=i == 0)
        for i, client in enumerate(clients)
    ]
    vehicles = [CompanyVehicle(company_id=cid, name=str(i)) for i in range(3)]
    db.add_all(requests + vehicles)
    await db.flush()
    trips = []
    for i in range(3):
        trips.append(Shipment(client_company_id=clients[i].id, carrier_company_id=cid,
                              request_id=requests[i].id, number=f"{i:05}", year=2999, created_at=now))
        db.add(RequestFavorite(carrier_company_id=cid, request_id=requests[i].id, created_at=now))
        db.add(VehicleFavorite(client_company_id=cid, vehicle_id=vehicles[i].id, created_at=now))
    db.add_all(trips)
    await db.flush()
    assert await shipments.list_requests(db, user, 1, 2) == [requests[0], requests[2]]
    page = await shipments.list_shipments(db, user, 1, 2, None)
    assert [row.id for row in page] == [trips[2].id, trips[1].id]
    assert await shipments.list_request_favorites(db, user, 1, 2) == requests[::-1][:2]
    assert (await shipments.list_request_favorite_ids(db, user))["ids"] == [r.id for r in reversed(requests)]
    page = await shipments.list_vehicle_favorites(db, user, 1, 2)
    assert [row["id"] for row in page] == [vehicles[2].id, vehicles[1].id]
    assert (await shipments.list_vehicle_favorite_ids(db, user))["ids"] == [v.id for v in reversed(vehicles)]
