"""Download the same editable UPD form as DOCX or as a Gotenberg PDF."""
from urllib.parse import quote

from fastapi import HTTPException, Response
from starlette.concurrency import run_in_threadpool

from app.api.purchases.services.gotenberg_pdf_service import (
    DOCX_MEDIA,
    PdfConversionFailedError,
    PdfConversionNotConfiguredError,
    convert_docx_bytes_to_pdf,
)

from .upd_form import render_docx


async def export_upd(document: dict, fmt: str) -> Response:
    if fmt not in ("docx", "pdf"):
        raise HTTPException(400, "Допустимые форматы УПД: docx, pdf")
    data = await run_in_threadpool(render_docx, document)
    if fmt == "pdf":
        try:
            data = await convert_docx_bytes_to_pdf(data, source_filename="upd.docx")
        except PdfConversionNotConfiguredError as exc:
            raise HTTPException(503, "Конвертация в PDF не настроена") from exc
        except PdfConversionFailedError as exc:
            raise HTTPException(502, "Не удалось сформировать PDF") from exc
        except ValueError as exc:
            raise HTTPException(413, "Документ слишком большой для конвертации") from exc

    number = str(document.get("number") or "").strip().zfill(6)
    filename = quote(f"УПД-{number}.{fmt}", safe="")
    return Response(
        content=data,
        media_type="application/pdf" if fmt == "pdf" else DOCX_MEDIA,
        headers={
            "Content-Disposition": f"""attachment; filename="upd.{fmt}"; filename*=UTF-8''{filename}""",
            "Cache-Control": "private, no-store",
        },
    )
