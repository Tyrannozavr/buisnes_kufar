from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

OfficialRole = Literal["director", "accountant"]
Position = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class OfficialBasis(BaseModel):
	base_document_number: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)] | None = None
	base_document_date: date | None = None


class CompanyOfficialBase(OfficialBasis):
	role: OfficialRole | None = None
	position: str
	full_name: str
	is_base: bool = False
	base_document: str | None = None
	base_document_name: str | None = None


class CompanyOfficialCreate(CompanyOfficialBase):
	position: Position
	full_name: FullName


class CompanyOfficialUpdate(OfficialBasis):
	role: OfficialRole | None = None
	position: Position | None = None
	full_name: FullName | None = None
	is_base: bool | None = None
	base_document: str | None = None
	base_document_name: str | None = None

	@field_validator("position", "full_name", "is_base")
	@classmethod
	def reject_null(cls, value):
		if value is None:
			raise ValueError("Поле нельзя обнулить")
		return value


class CompanyOfficialPartialUpdate(CompanyOfficialUpdate):
	pass


class CompanyOfficial(CompanyOfficialBase):
	model_config = ConfigDict(from_attributes=True)

	id: int
	company_id: int
