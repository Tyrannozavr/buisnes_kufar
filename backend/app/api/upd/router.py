from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from app.api.authentication.models.user import User
from app.api.chats.schemas.chat import ChatCreate
from app.api.chats.services.chat_service import ChatService
from app.api.company.models.company import Company
from app.api.company.trade_activity_guards import require_not_logistics_company
from app.api.purchases.closing import lock_closing_order
from app.api.purchases.models import Order
from app.db.dependencies import async_db_dep

from . import scans
from .defaults import UNPRICED_UPD, build_response, invoice_rate, missing_prices, saved_document, upd_warning
from .schemas import CURRENCIES, Doc, UpdResponse

router = APIRouter()
Actor = Annotated[User, Depends(require_not_logistics_company)]


async def load(db: AsyncSession, deal_id: int, user: User, *, write=False, lock=False):
    if not 0 < deal_id <= 2147483647:
        raise HTTPException(404, "Сделка не найдена")
    query = (
        select(Order).where(Order.id == deal_id)
        .order_by(Order.version.desc(), Order.row_id.desc()).limit(1)
        .options(
            selectinload(Order.seller_company).selectinload(Company.officials),
            selectinload(Order.buyer_company), selectinload(Order.order_items),
            selectinload(Order.supply_contract),
        )
    )
    if lock:
        await lock_closing_order(db, deal_id)
        query = query.with_for_update().execution_options(populate_existing=True)
    order = await db.scalar(query)
    if not order or user.company_id not in (order.seller_company_id, order.buyer_company_id):
        raise HTTPException(404, "Сделка не найдена")
    seller = user.company_id == order.seller_company_id
    if write and not seller:
        raise HTTPException(403, "Только поставщик может изменять УПД")
    entry = next((d for d in reversed(order.closing_documents or [])
                  if isinstance(d, dict) and d.get("type") == "UPD"), None)
    if not entry:
        raise HTTPException(404, "УПД не создан")
    return order, entry, seller


def update(order: Order, entry: dict, **changes):
    # Replace the JSON value, never mutate a list shared with another version.
    updated = {**entry, "payload": {**(entry.get("payload") or {}), **changes}}
    order.closing_documents = [updated if d is entry else d for d in order.closing_documents]
    return updated


def check_invoice(order: Order, document: Doc, defaults: Doc):
    if (document.number, document.date) != (defaults.number, defaults.date):
        raise HTTPException(409, "УПД заменён или изменены номер и дата. Обновите страницу")
    rate = invoice_rate(order)
    if document.status != defaults.status or any(i.vat_rate != rate for i in document.items):
        raise HTTPException(409, "Статус и ставка НДС должны соответствовать счёту")


@router.get("/currencies")
async def currencies(user: Actor):
    return [{"code": code, "symbol": symbol, "name": name} for code, (symbol, name) in CURRENCIES.items()]


@router.get("/{deal_id}")
async def get_upd(deal_id: int, db: async_db_dep, user: Actor) -> UpdResponse:
    order, entry, seller = await load(db, deal_id, user)
    # Создание записи УПД не требует цен. Бланк без цен не собираем, редактор показывает предупреждение.
    if missing_prices(order) and not saved_document(entry, seller):
        return UpdResponse(
            loading_addresses=[], receiving_addresses=[], officials=[],
            can_edit=seller, scans=[], sent_at=None, warning=upd_warning(order),
        )
    return await build_response(db, order, entry, seller)


@router.put("/{deal_id}")
async def save_upd(deal_id: int, document: Doc, db: async_db_dep, user: Actor) -> UpdResponse:
    order, entry, _ = await load(db, deal_id, user, write=True, lock=True)
    response = await build_response(db, order, entry, True)
    if not response.defaults:
        raise HTTPException(409, UNPRICED_UPD)
    check_invoice(order, document, response.defaults)
    update(order, entry, document=document.model_dump(mode="json"))
    response.document = document
    await db.commit()
    return response


@router.post("/{deal_id}/send")
async def send_upd(deal_id: int, db: async_db_dep, user: Actor) -> UpdResponse:
    order, entry, _ = await load(db, deal_id, user, write=True)
    identity = (order.row_id, entry, order.buyer_company_id)
    service = ChatService(db)
    try:
        chat = await service.create_chat(user.id, user.company_id, ChatCreate(
            participant_company_id=order.buyer_company_id,
        ))
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    # Creating a chat can commit. Re-read the locked document before publishing.
    order, entry, _ = await load(db, deal_id, user, write=True, lock=True)
    if identity != (order.row_id, entry, order.buyer_company_id):
        raise HTTPException(409, "Документ изменён. Обновите страницу")
    response = await build_response(db, order, entry, True)
    document = response.document
    if not document or not response.defaults:
        raise HTTPException(409, UNPRICED_UPD)
    check_invoice(order, document, response.defaults)
    response.sent_at = datetime.now(timezone.utc)
    snapshot = document.model_dump(mode="json")
    update(order, entry, document=snapshot, sent_at=response.sent_at.isoformat(),
           sent={"document": snapshot, "scans": (entry.get("payload") or {}).get("scans", [])})
    # ChatService commits both the message and the published snapshot.
    await service.send_message(
        chat.id, user.company_id, user.id,
        f"УПД №{document.number} от {document.date:%d.%m.%Y} по заказу №{order.buyer_order_number} "
        f"доступен в разделе «Закрывающие документы» (сделка {deal_id}).",
    )
    return response


@router.post("/{deal_id}/scans")
async def upload_scan(deal_id: int, file: UploadFile, db: async_db_dep, user: Actor) -> UpdResponse:
    order, entry, _ = await load(db, deal_id, user, write=True, lock=True)
    existing = (entry.get("payload") or {}).get("scans", [])
    if len(existing) >= 30:
        raise HTTPException(409, "Не более 30 сканов")
    scan = await scans.save_scan(deal_id, file)
    try:
        updated = update(order, entry, scans=[*existing, scan])
        response = await build_response(db, order, updated, True)
        await db.commit()
    except Exception:
        (scans.ROOT / scan["id"]).unlink(missing_ok=True)
        raise
    return response


@router.get("/{deal_id}/scans/{scan_id}")
async def get_scan(deal_id: int, scan_id: UUID, db: async_db_dep, user: Actor):
    _, entry, seller = await load(db, deal_id, user)
    payload = entry.get("payload") or {}
    visible = payload if seller else payload.get("sent", {})
    return await run_in_threadpool(scans.download, deal_id, scan_id, visible.get("scans", []))


@router.get("/{deal_id}/export/{fmt}")
async def export(deal_id: int, fmt: Literal["pdf", "docx"], db: async_db_dep, user: Actor):
    response = await get_upd(deal_id, db, user)
    if not response.document:
        raise HTTPException(409, response.warning or UNPRICED_UPD)
    from app.api.upd.export import export_upd

    return await export_upd(response.document.model_dump(mode="json"), fmt)
