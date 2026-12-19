from contextlib import asynccontextmanager
from typing import Sequence

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.company.models.official import ACCOUNTANT_INDEX, DIRECTOR_INDEX, CompanyOfficial
from app.api.company.officials import AccountantAlreadyExists, DirectorAlreadyExists
from app.api.company.schemas.company_officials import (
	CompanyOfficial as OfficialResponse,
	CompanyOfficialCreate,
	CompanyOfficialUpdate,
)


def _constraint_name(exc: IntegrityError) -> str | None:
	# asyncpg wraps the server error; psycopg exposes its diagnostics directly.
	original = exc.orig
	for error in (original, original.__cause__, getattr(original, "diag", None)):
		if name := getattr(error, "constraint_name", None):
			return name
	return None


class CompanyOfficialRepository:
	def __init__(self, session: AsyncSession, company_id: int):
		self.session = session
		self.company_id = company_id

	@asynccontextmanager
	async def _write(self):
		try:
			yield
			await self.session.commit()
		except IntegrityError as exc:
			await self.session.rollback()
			constraint = _constraint_name(exc)
			if constraint == DIRECTOR_INDEX:
				raise DirectorAlreadyExists from exc
			if constraint == ACCOUNTANT_INDEX:
				raise AccountantAlreadyExists from exc
			raise

	async def list_officials(self) -> Sequence[OfficialResponse]:
		query = (
			select(CompanyOfficial)
			.where(CompanyOfficial.company_id == self.company_id)
			.order_by(CompanyOfficial.id.asc())
		)
		result = await self.session.execute(query)
		return [OfficialResponse.model_validate(row) for row in result.scalars()]

	async def create(self, official_data: CompanyOfficialCreate) -> OfficialResponse:
		official = CompanyOfficial(**official_data.model_dump(), company_id=self.company_id)
		async with self._write():
			self.session.add(official)
		return OfficialResponse.model_validate(official)

	async def update(self, official_id: int, official_data: CompanyOfficialUpdate) -> OfficialResponse | None:
		update_data = official_data.model_dump(exclude_unset=True)
		criteria = (CompanyOfficial.id == official_id, CompanyOfficial.company_id == self.company_id)
		if not update_data:
			row = await self.session.scalar(select(CompanyOfficial).where(*criteria))
		else:
			async with self._write():
				row = await self.session.scalar(
					update(CompanyOfficial).where(*criteria).values(**update_data).returning(CompanyOfficial)
				)
		return OfficialResponse.model_validate(row) if row else None

	async def delete(self, official_id: int) -> bool:
		result = await self.session.execute(
			delete(CompanyOfficial).where(
				CompanyOfficial.id == official_id, CompanyOfficial.company_id == self.company_id
			)
		)
		await self.session.commit()
		return result.rowcount > 0
