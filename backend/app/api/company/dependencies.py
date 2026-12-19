from typing import Annotated, AsyncIterator

from fastapi import Depends, HTTPException
from sqlalchemy import select

from app.api.authentication.dependencies import token_data_dep
from app.api.authentication.models.user import User
from app.api.company.officials import AccountantAlreadyExists, DirectorAlreadyExists, OfficialRegistry
from app.api.company.repositories.company_official_repository import CompanyOfficialRepository
from app.api.company.repositories.company_repository import CompanyRepository
from app.api.company.repositories.fill_address_repository import CompanyFillAddressRepository
from app.api.company.repositories.fleet_repository import (
    CompanyVehicleRepository,
    CompanyDriverRepository,
)
from app.api.company.services.company_service import CompanyService
from app.api.company.services.filter_service import CompanyFilterService
from app.db.dependencies import async_db_dep


async def get_company_service(db: async_db_dep) -> CompanyService:
    company_repository = CompanyRepository(db)
    return CompanyService(company_repository, db)


company_service_dep = Annotated[CompanyService, Depends(get_company_service)]


async def get_official_repository(
    db: async_db_dep, token_data: token_data_dep
) -> AsyncIterator[OfficialRegistry]:
    company_id = await db.scalar(select(User.company_id).where(User.id == token_data.user_id))
    if company_id is None:
        raise HTTPException(status_code=404, detail="Company not found")
    try:
        yield CompanyOfficialRepository(db, company_id)
    except DirectorAlreadyExists as exc:
        raise HTTPException(status_code=409, detail="У компании уже есть руководитель") from exc
    except AccountantAlreadyExists as exc:
        raise HTTPException(status_code=409, detail="У компании уже есть бухгалтер") from exc


official_repository_dep = Annotated[OfficialRegistry, Depends(get_official_repository)]


async def get_fill_address_repository(db: async_db_dep) -> CompanyFillAddressRepository:
    return CompanyFillAddressRepository(db)


fill_address_repository_dep = Annotated[
    CompanyFillAddressRepository, Depends(get_fill_address_repository)
]


async def get_vehicle_repository(db: async_db_dep) -> CompanyVehicleRepository:
    return CompanyVehicleRepository(db)


vehicle_repository_dep = Annotated[CompanyVehicleRepository, Depends(get_vehicle_repository)]


async def get_driver_repository(db: async_db_dep) -> CompanyDriverRepository:
    return CompanyDriverRepository(db)


driver_repository_dep = Annotated[CompanyDriverRepository, Depends(get_driver_repository)]


def get_company_filter_service(db: async_db_dep) -> CompanyFilterService:
    return CompanyFilterService(db)
