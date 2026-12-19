"""Общий пакет данных бланков одного заказа (стороны, адреса, документы перевозки)."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.api.company.schemas.company_officials import CompanyOfficial
from app.api.purchases.schemas import TransportDocumentResponse


class DocumentContextOfficial(CompanyOfficial):
	pass


class DocumentContextFillAddress(BaseModel):
	id: int
	kind: str
	address: str
	is_default: bool = False


class DocumentContextParty(BaseModel):
	"""Реквизиты компании, как их читают бланки (счёт, договор, перевозка)."""

	company_id: int
	name: str = ""
	type: str = ""
	full_name: str = ""
	city: str = ""
	phone: str = ""
	email: str = ""
	legal_address: str = ""
	production_address: Optional[str] = None
	index: Optional[str] = None
	inn: Optional[str] = None
	kpp: Optional[str] = None
	ogrn: Optional[str] = None
	current_account_number: Optional[str] = None
	correspondent_bank_account: Optional[str] = None
	bank_name: Optional[str] = None
	bic: Optional[str] = None
	vat_rate: Optional[int] = None
	officials: list[DocumentContextOfficial] = Field(default_factory=list)
	fill_addresses: list[DocumentContextFillAddress] = Field(default_factory=list)


class DocumentContextResponse(BaseModel):
	deal_id: int
	seller: DocumentContextParty
	buyer: DocumentContextParty
	carriers: list[DocumentContextParty] = Field(default_factory=list)
	transport_documents: list[TransportDocumentResponse] = Field(default_factory=list)
	loaded_at: datetime
