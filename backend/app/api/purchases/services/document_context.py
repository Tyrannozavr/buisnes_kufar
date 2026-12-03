"""Один снимок данных, из которого бланки заказа рисуются без повторных запросов."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.company.repositories.fill_address_repository import CompanyFillAddressRepository
from app.api.purchases.repositories import DealRepository
from app.api.purchases.schemas.document_context import (
	DocumentContextFillAddress,
	DocumentContextOfficial,
	DocumentContextParty,
	DocumentContextResponse,
)
from app.api.purchases.services.transport_document import (
	TransportDocumentAccessError,
	TransportDocumentService,
)


def _utc_now_naive() -> datetime:
	return datetime.now(timezone.utc).replace(tzinfo=None)


class DocumentContextService:
	def __init__(self, session: AsyncSession):
		self.session = session
		self.deals = DealRepository(session)
		self.addresses = CompanyFillAddressRepository(session)
		self.transport = TransportDocumentService(session)

	async def get_for_deal(
		self,
		deal_id: int,
		company_id: int,
	) -> Optional[DocumentContextResponse]:
		order = await self.deals.get_order_by_id(deal_id, company_id)
		if not order:
			return None

		seller = await self._party(
			order.seller_company_id,
			vat_override=order.seller_vat_rate,
		)
		buyer = await self._party(order.buyer_company_id)

		try:
			docs = await self.transport.list_for_deal(company_id, deal_id)
		except TransportDocumentAccessError:
			docs = None

		known = {order.seller_company_id, order.buyer_company_id}
		carriers: list[DocumentContextParty] = []
		for doc in docs.documents if docs else []:
			carrier_id = doc.carrier_company_id
			if not carrier_id or carrier_id in known:
				continue
			known.add(carrier_id)
			carriers.append(await self._party(carrier_id))

		return DocumentContextResponse(
			deal_id=deal_id,
			seller=seller,
			buyer=buyer,
			carriers=carriers,
			transport_documents=list(docs.documents) if docs else [],
			loaded_at=_utc_now_naive(),
		)

	async def _party(
		self,
		company_id: int,
		*,
		vat_override: Optional[int] = None,
	) -> DocumentContextParty:
		company = await self.deals.get_company_with_officials(company_id)
		if company is None:
			return DocumentContextParty(company_id=company_id)
		rows = await self.addresses.list_by_company(company_id)
		return DocumentContextParty(
			company_id=company.id,
			name=company.name or "",
			type=company.type or "",
			full_name=company.full_name or "",
			city=company.city or "",
			phone=company.phone or "",
			email=company.email or "",
			legal_address=company.legal_address or "",
			production_address=company.production_address,
			index=company.index,
			inn=company.inn,
			kpp=company.kpp,
			ogrn=company.ogrn,
			current_account_number=company.current_account_number,
			correspondent_bank_account=company.correspondent_bank_account,
			bank_name=company.bank_name,
			bic=company.bic,
			vat_rate=vat_override if vat_override is not None else company.vat_rate,
			officials=[
				DocumentContextOfficial(
					id=official.id,
					company_id=official.company_id,
					position=official.position,
					full_name=official.full_name,
					is_base=bool(official.is_base),
					base_document=official.base_document,
					base_document_name=official.base_document_name,
				)
				for official in (company.officials or [])
			],
			fill_addresses=[_fill_address(row) for row in rows],
		)


def _fill_address(row) -> DocumentContextFillAddress:
	kind = row.kind.value if hasattr(row.kind, "value") else str(row.kind)
	return DocumentContextFillAddress(
		id=row.id,
		kind=kind,
		address=row.address,
		is_default=bool(row.is_default),
	)
