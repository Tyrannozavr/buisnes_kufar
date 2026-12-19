from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.company.models.official import ACCOUNTANT_INDEX, DIRECTOR_INDEX, CompanyOfficial
from app.api.company.officials import AccountantAlreadyExists, DirectorAlreadyExists
from app.api.company.repositories.company_official_repository import (
    CompanyOfficialRepository,
)
from app.api.company.schemas.company_officials import (
    CompanyOfficial as OfficialResponse,
    CompanyOfficialCreate,
    CompanyOfficialPartialUpdate,
    CompanyOfficialUpdate,
)
from app.api.purchases.schemas.document_context import DocumentContextOfficial


PERSON = {"position": "Директор", "full_name": "Иванов Иван"}


@pytest.mark.parametrize("schema", [CompanyOfficialCreate, CompanyOfficialUpdate])
def test_basis_number_preserves_leading_zeros(schema):
    data = schema(**PERSON, base_document_number=" 001/Б ", base_document_date="2024-02-29")
    assert data.base_document_number == "001/Б"
    assert data.base_document_date.isoformat() == "2024-02-29"
    for number in ("  ", "1" * 101):
        with pytest.raises(ValidationError):
            schema(**PERSON, base_document_number=number)


def test_role_is_explicit_and_independent_of_position():
    assert CompanyOfficialCreate(**PERSON).role is None
    director = CompanyOfficialCreate(role="director", position=" Президент ", full_name=" Иванов Иван ")
    assert director.position == "Президент"
    assert director.full_name == "Иванов Иван"
    assert director.role == "director"


@pytest.mark.parametrize("field", ["position", "full_name"])
def test_create_requires_both_fields(field):
    with pytest.raises(ValidationError):
        CompanyOfficialCreate.model_validate({field: PERSON[field]})


@pytest.mark.parametrize("schema", [CompanyOfficialCreate, CompanyOfficialUpdate, CompanyOfficialPartialUpdate])
@pytest.mark.parametrize("field,limit", [("position", 100), ("full_name", 255)])
def test_identity_limits(schema, field, limit):
    valid = {**PERSON, field: "Я" * limit}
    assert getattr(schema.model_validate(valid), field) == valid[field]
    for invalid in (None, "", " \t\n", "Я" * (limit + 1)):
        with pytest.raises(ValidationError):
            schema.model_validate({**PERSON, field: invalid})
        with pytest.raises(ValueError):
            CompanyOfficial(**{**PERSON, field: invalid})


@pytest.mark.parametrize("schema", [CompanyOfficialCreate, CompanyOfficialUpdate, CompanyOfficialPartialUpdate])
def test_unknown_role_is_rejected(schema):
    with pytest.raises(ValidationError):
        schema(**PERSON, role="owner")


@pytest.mark.parametrize("schema", [CompanyOfficialUpdate, CompanyOfficialPartialUpdate])
def test_omission_keeps_role_and_explicit_null_clears_it(schema):
    assert schema(position=" Президент ").model_dump(exclude_unset=True) == {"position": "Президент"}
    assert schema(role=None).model_dump(exclude_unset=True) == {"role": None}


@pytest.mark.parametrize("schema", [OfficialResponse, DocumentContextOfficial])
def test_company_and_document_context_read_both_new_and_legacy_rows(schema):
    row = SimpleNamespace(id=8, company_id=4, **PERSON)
    assert schema.model_validate(row).role is None
    for role in ("director", "accountant"):
        row.role = role
        assert schema.model_validate(row).model_dump()["role"] == role


@pytest.mark.asyncio
@pytest.mark.parametrize("create", [True, False])
@pytest.mark.parametrize("constraint,role,expected", [
    (DIRECTOR_INDEX, "director", DirectorAlreadyExists),
    (ACCOUNTANT_INDEX, "accountant", AccountantAlreadyExists),
    ("other_constraint", None, IntegrityError),
])
async def test_only_role_conflicts_are_translated_after_rollback(create, constraint, role, expected):
    session = AsyncMock(spec=AsyncSession)
    repository = CompanyOfficialRepository(session, company_id=3)
    server_error = Exception()
    server_error.constraint_name = constraint
    driver_error = Exception()
    driver_error.__cause__ = server_error
    failure = IntegrityError("statement", {}, driver_error)
    if create:
        session.commit.side_effect = failure
    else:
        session.scalar.side_effect = failure
    with pytest.raises(expected):
        if create:
            await repository.create(CompanyOfficialCreate(**PERSON, role=role))
        else:
            await repository.update(4, CompanyOfficialPartialUpdate(role=role))
    session.rollback.assert_awaited_once()
