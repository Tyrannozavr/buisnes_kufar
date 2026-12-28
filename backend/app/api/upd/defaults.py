from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.company.models.company import Company
from app.api.company.models.fill_address import CompanyFillAddress, FillAddressKind
from app.api.purchases.models import Order, TransportDocument, TransportDocumentType, UnitOfMeasurement
from app.api.purchases.pricing import PriceIndex
from app.api.purchases.supply_contract_sync import load_order_supply_contract_entity

from .schemas import Doc, Item, Party, UpdResponse


def party(company: Company) -> Party:
    return Party(
        name=company.name,
        address=company.legal_address,
        inn_kpp="/".join(filter(None, [company.inn, company.kpp if company.type != "ИП" else None])),
    )


def initials(name: str) -> str:
    surname, *names = name.split()
    return (surname + " " + "".join(part[0] + "." for part in names)).strip()


async def addresses(db: AsyncSession, company_id: int, kind: FillAddressKind) -> list[str]:
    address = CompanyFillAddress
    return list(await db.scalars(
        select(address.address)
        .where(address.company_id == company_id, address.kind == kind)
        .order_by(address.is_default.desc(), address.id)
    ))


async def transport(db: AsyncSession, order: Order) -> str:
    labels = {
        TransportDocumentType.FORWARDER_ASSIGNMENT: "Поручение экспедитору",
        TransportDocumentType.FORWARDER_RECEIPT: "Экспедиторская расписка",
        TransportDocumentType.WAREHOUSE_RECEIPT: "Складская расписка",
    }
    documents = await db.scalars(
        select(TransportDocument).where(
            TransportDocument.deal_id == order.id,
            TransportDocument.owner_company_id.in_([order.seller_company_id, order.buyer_company_id]),
            TransportDocument.doc_type.in_(list(labels)),
        ).order_by(TransportDocument.id)
    )
    parts = [f"{labels[d.doc_type]} №{d.number} от {d.date:%d.%m.%Y}" for d in documents]
    for entry in (order.closing_documents or []) + (order.others_documents or []):
        if isinstance(entry, dict) and str(entry.get("name", "")).lower().startswith("транспортная накладная"):
            parts.append(entry["name"])
    if order.net_mass is not None or order.gross_mass is not None:
        net, gross = ("—" if m is None else str(m) for m in (order.net_mass, order.gross_mass))
        parts.append(f"Масса Нетто/Брутто: {net} / {gross}")
    return "; ".join(parts)


UNPRICED_UPD = "Сначала заполните цены всех позиций заказа."
NO_BILL_UPD = "Сначала оформите счёт."
UNPRICED_AND_NO_BILL_UPD = "Сначала заполните цены всех позиций заказа и оформите счёт."


def missing_prices(order: Order) -> bool:
    return any(item.price is None for item in order.order_items)


def missing_bill(order: Order) -> bool:
    return not (order.bill_number or "").strip()


def upd_warning(order: Order) -> str | None:
    prices, bill = missing_prices(order), missing_bill(order)
    if prices and bill:
        return UNPRICED_AND_NO_BILL_UPD
    if prices:
        return UNPRICED_UPD
    if bill:
        return NO_BILL_UPD
    return None


def invoice_rate(order: Order) -> int:
    if not order.amount_with_vat_rate:
        return 0
    # Legacy bills without a frozen rate use the same fallback as DealService.
    if order.seller_vat_rate is not None:
        return order.seller_vat_rate
    return order.seller_company.vat_rate or 0


async def invoice_items(db: AsyncSession, order: Order) -> list[Item]:
    units = await db.execute(select(UnitOfMeasurement.symbol, UnitOfMeasurement.code))
    codes = {symbol.strip().rstrip(".").lower(): code for symbol, code in units}
    prices = PriceIndex(order.price_list_snapshot)
    rows = []
    for line in sorted(order.order_items, key=lambda i: (i.position, i.id)):
        if line.price is None:
            raise HTTPException(409, UNPRICED_UPD)
        price = prices.match(line.product_id, line.product_article, line.product_name) or {}
        quantity = Decimal(str(line.quantity)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        unit = line.unit_of_measurement
        rows.append(Item(
            article=line.product_article or "", name=line.product_name,
            unit=unit, unit_code=codes.get(unit.strip().rstrip(".").lower(), ""),
            quantity=quantity, price=Decimal(str(line.price)),
            excise=quantity * Decimal(str(price.get("excise") or 0)),
            vat_rate=invoice_rate(order),
        ))
    return rows


def saved_document(entry: dict, seller_view: bool) -> dict | None:
    payload = entry.get("payload") or {}
    visible = payload if seller_view else payload.get("sent", {})
    return visible.get("document")


async def build_response(db: AsyncSession, order: Order, entry: dict, seller_view: bool) -> UpdResponse:
    payload = entry.get("payload") or {}
    visible = payload if seller_view else payload.get("sent", {})
    saved = visible.get("document")
    # Смена прайса не должна блокировать чтение уже сохранённого бланка.
    if saved and (not seller_view or missing_prices(order)):
        items = Doc.model_validate(saved).items
    else:
        items = await invoice_items(db, order)
    seller = order.seller_company
    loading = await addresses(db, seller.id, FillAddressKind.LOADING)
    receiving = await addresses(db, order.buyer_company_id, FillAddressKind.RECEIVING)
    people = sorted(seller.officials, key=lambda p: (not p.is_base, p.id))
    roles = {p.role: initials(p.full_name) for p in people if p.role}
    director = roles.get("director", "")
    is_ip = seller.type == "ИП"
    # Та же сущность, что колонка «Договор поставки» в продажах: привязка заказа
    # либо парный договор компаний, если заказ ещё не связан по FK.
    contract = await load_order_supply_contract_entity(db, order)
    number = (contract.number if contract else None) or order.supply_contracts_number
    when = (contract.date if contract else None) or order.supply_contracts_date
    defaults = Doc(
        number=str(entry["number"]).zfill(6), date=date.fromisoformat(entry["date"][:10]),
        status=1 if order.amount_with_vat_rate else 2,
        seller=party(seller), buyer=party(order.buyer_company),
        shipper=next(iter(loading), ""), consignee=next(iter(receiving), ""),
        director=director, accountant="" if is_ip else roles.get("accountant", director),
        is_ip=is_ip, ogrnip=f"{seller.ogrn}/{seller.registration_date:%d.%m.%Y}" if is_ip and seller.ogrn else "",
        contract=f"Договор поставки №{number}" + (f" от {when:%d.%m.%Y}" if when else "") if number else "",
        transport=await transport(db, order), items=items,
    )
    return UpdResponse(
        document=saved or defaults, defaults=defaults, can_edit=seller_view,
        loading_addresses=loading if seller_view else [],
        receiving_addresses=receiving if seller_view else [],
        officials=[f"{p.position} {p.full_name}" for p in people] if seller_view else [],
        scans=[{"name": scan["name"], "url": f"/api/v1/upd/{order.id}/scans/{scan['id']}"}
               for scan in visible.get("scans", [])],
        sent_at=payload.get("sent_at"),
        warning=upd_warning(order),
    )
