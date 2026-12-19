"""All tests are offline. Writer and Poppler exercise actual PDF pagination."""
import shutil
import subprocess
from io import BytesIO
from zipfile import ZipFile

import pytest
from docx import Document
from docx.oxml.ns import qn
from fastapi import HTTPException

from app.api.upd import export


def sample(count=1):
    party = dict(name="ООО Завод", address="Москва", inn_kpp="123/456")
    item = dict(article="А123", unit="шт", unit_code="796", quantity=2, price=1200,
                excise=50, vat_rate=20, subtotal=2400, vat=480, total=2930)
    return dict(
        number="17", date="2026-12-19", status=1, seller=party, buyer=party, currency="643",
        director="Иванов Иван Иванович", accountant="", is_ip=False,
        items=[dict(item, name=f"Позиция-{i:03}") for i in range(1, count + 1)],
        subtotal=2400 * count, vat=480 * count, total=2930 * count, overrides={},
    )


@pytest.mark.asyncio
async def test_docx_editable_fields():
    data = sample()
    data["overrides"] = {
        "seller.name": "ООО <Тест> & Ко", "items.0.name": "Другое название",
        "items.0.price": "Цена по договору", "items.0.country": "РФ",
        "subtotal": "Своя сумма", "Продавец:": "Поставщик:", "buyer.notes": "Принято",
    }
    response = await export.export_upd(data, "docx")
    assert response.media_type == export.DOCX_MEDIA
    assert "filename*=UTF-8''%D0%A3%D0%9F%D0%94-000017.docx" in response.headers["content-disposition"]
    doc = Document(BytesIO(response.body))
    section = doc.sections[0]
    assert section.page_width.mm == pytest.approx(297, abs=0.02)
    assert section.page_height.mm == pytest.approx(210, abs=0.02)
    assert section.different_first_page_header_footer
    text = [n.text for n in doc._element.iter(qn("w:t"))]
    assert text.count("Иванов И.И.") == 2
    assert "Продавец:" not in text
    assert "Позиция-001" not in text
    for value in (*data["overrides"].values(), "2,000", "50,00", "2\u00a0930,00", "20%"):
        assert value in text
    assert len(list(doc._element.iter(qn("w:tblHeader")))) == 3
    end = doc.tables[-1].rows[-1]._tr
    assert end.trPr.find(qn("w:cantSplit")) is not None
    assert "Другое название" in end.xml and "Всего к оплате (9)" in end.xml and "[21]" in end.xml


@pytest.mark.asyncio
async def test_ip_without_vat():
    data = dict(sample(), is_ip=True, ogrnip="123456789/01.01.2020", status=2, currency="840")
    response = await export.export_upd(data, "docx")
    with ZipFile(BytesIO(response.body)) as archive:
        xml = archive.read("word/document.xml").decode()
    assert xml.count("Иванов И.И.") == 1
    assert data["ogrnip"] in xml and "Без НДС" in xml and "Доллар США, 840" in xml


@pytest.mark.asyncio
@pytest.mark.parametrize("count", [1, 7, 80])
@pytest.mark.skipif(not all(shutil.which(cmd) for cmd in ("libreoffice", "pdftotext")),
                    reason="Requires LibreOffice and Poppler")
async def test_pdf_pagination(tmp_path, monkeypatch, count):
    async def local_writer(content, *, source_filename):
        source = tmp_path / source_filename
        source.write_bytes(content)
        subprocess.run([
            "libreoffice", f"-env:UserInstallation={(tmp_path / 'profile').as_uri()}",
            "--headless", "--convert-to", "pdf", "--outdir", str(tmp_path), str(source),
        ], check=True, timeout=45)
        return source.with_suffix(".pdf").read_bytes()

    monkeypatch.setattr(export, "convert_docx_bytes_to_pdf", local_writer)
    response = await export.export_upd(sample(count), "pdf")
    assert response.media_type == "application/pdf" and response.body.startswith(b"%PDF")
    assert "000017.pdf" in response.headers["content-disposition"]
    text = subprocess.check_output(["pdftotext", "-layout", "-", "-"], input=response.body).decode()
    pages = text.rstrip().split("\f")
    assert len(pages) == 1 if count == 1 else len(pages) >= (3 if count == 80 else 2)
    for n, page in enumerate(pages, 1):
        assert "Наименование товара" in page
        if n > 1:
            assert f"Лист {n}" in page
            assert "Универсальный передаточный документ № 000017 от 19 декабря 2026 г." in page
        for marker in (f"Позиция-{count:03}", "Всего к оплате (9)", "[21]", "М.П."):
            assert (marker in page) == (n == len(pages))
    assert f"составлен на {len(pages)}" in pages[-1]
    assert ("листе" if count == 1 else "листах") in pages[-1]
    if count == 7:
        assert "Позиция-006" in pages[0]


@pytest.mark.asyncio
async def test_invalid_format_and_pdf_errors(monkeypatch):
    with pytest.raises(HTTPException) as exc:
        await export.export_upd({}, "html")
    assert exc.value.status_code == 400
    for error, status in ((export.PdfConversionNotConfiguredError, 503),
                          (export.PdfConversionFailedError, 502), (ValueError, 413)):
        async def fail(*args, **kwargs):
            raise error()

        monkeypatch.setattr(export, "convert_docx_bytes_to_pdf", fail)
        with pytest.raises(HTTPException) as exc:
            await export.export_upd(sample(), "pdf")
        assert exc.value.status_code == status
