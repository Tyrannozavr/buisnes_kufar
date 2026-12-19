"""Company-scoped registry contract; the HTTP layer does not own persistence."""

from typing import Protocol, Sequence

from app.api.company.schemas.company_officials import (
    CompanyOfficial,
    CompanyOfficialCreate,
    CompanyOfficialUpdate,
)


class DirectorAlreadyExists(Exception):
    """A second director cannot be assigned to the same company."""


class AccountantAlreadyExists(Exception):
    """A second accountant cannot be assigned to the same company."""


class OfficialRegistry(Protocol):
    async def list_officials(self) -> Sequence[CompanyOfficial]: ...

    async def create(self, official_data: CompanyOfficialCreate) -> CompanyOfficial: ...

    async def update(
        self, official_id: int, official_data: CompanyOfficialUpdate
    ) -> CompanyOfficial | None: ...

    async def delete(self, official_id: int) -> bool: ...
