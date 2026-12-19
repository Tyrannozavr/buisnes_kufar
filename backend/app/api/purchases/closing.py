from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


CLOSING_TYPES = {
    "UPD": "УПД",
    "GOODS_WAYBILL": "Товарная накладная",
    "INVOICE": "Счёт-фактура",
    "TRANSPORT_WAYBILL": "Транспортная накладная",
    "CMR": "CMR",
    "DRIVER_AUTHORIZATION": "Доверенность на водителя",
    "TRIP_SHEET": "Путевой лист",
}


def public_documents(documents):
    # Allowlist: payload and any future editor fields stay private.
    return [
        {k: doc[k] for k in ("type", "number", "date", "name") if k in doc}
        for doc in documents or [] if isinstance(doc, dict)
    ]


class ClosingConflict(Exception):
    def __init__(self, code, current=None):
        self.detail = {"code": code, "current": public_documents([current])[0] if current else None}


async def lock_closing_order(session: AsyncSession, order_id: int):
    # A row lock alone cannot protect against insertion of a new version.
    await session.execute(text("SELECT pg_advisory_xact_lock(30401, :id)"), {"id": order_id})


async def next_number(session: AsyncSession, seller_id: int, doc_type: str, requested: str | None):
    # Lock before reading MAX, including when the seller has no documents yet.
    await session.execute(text("SELECT pg_advisory_xact_lock(30402, :id)"), {"id": seller_id})
    last = await session.scalar(text("""
        SELECT COALESCE(MAX(CAST(doc->>'number' AS integer)), 0)
        FROM orders o CROSS JOIN LATERAL json_array_elements(
            CASE WHEN json_typeof(o.closing_documents) = 'array'
                 THEN o.closing_documents ELSE '[]'::json END
        ) doc
        WHERE o.seller_company_id = :seller
          AND upper(doc->>'type') = :kind AND doc->>'number' ~ '^[0-9]{1,6}$'
    """), {"seller": seller_id, "kind": doc_type})
    value = int(requested) if requested else last + 1
    if value <= last or value > 999999:
        raise ClosingConflict("number_unavailable")
    return f"{value:06d}"
