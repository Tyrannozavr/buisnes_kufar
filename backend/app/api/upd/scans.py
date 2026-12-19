import base64
import hashlib
import hmac
from pathlib import Path
from urllib.parse import quote
from uuid import UUID, uuid4

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Response, UploadFile
from starlette.concurrency import run_in_threadpool

from app.core.config import settings


ROOT = Path("uploads/upd")
MAX_SIZE = 10 * 1024 * 1024
FORMATS = {
    b"%PDF-": ("application/pdf", {".pdf"}),
    b"\x89PNG\r\n\x1a\n": ("image/png", {".png"}),
    b"\xff\xd8\xff": ("image/jpeg", {".jpg", ".jpeg"}),
}


def cipher(deal_id: int, key: str) -> Fernet:
    # uploads is served statically; never write a cleartext scan there.
    secret = hmac.digest(settings.SECRET_KEY.encode(), f"upd:{deal_id}:{key}".encode(), hashlib.sha256)
    return Fernet(base64.urlsafe_b64encode(secret))


async def save_scan(deal_id: int, file: UploadFile) -> dict:
    data = await file.read(MAX_SIZE + 1)
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "Скан больше 10 МБ")
    name = Path((file.filename or "").replace("\\", "/")).name
    if not name or len(name) > 255 or not name.isprintable():
        raise HTTPException(422, "Некорректное имя файла")
    for signature, (mime, extensions) in FORMATS.items():
        if data.startswith(signature) and Path(name).suffix.lower() in extensions:
            break
    else:
        raise HTTPException(415, "Допустимы PDF, JPEG и PNG")
    key = uuid4().hex

    def write():
        ROOT.mkdir(parents=True, exist_ok=True)
        (ROOT / key).write_bytes(cipher(deal_id, key).encrypt(data))

    await run_in_threadpool(write)
    return {"name": name, "id": key, "mime": mime}


def download(deal_id: int, scan_id: UUID, scans: list[dict]) -> Response:
    key = scan_id.hex
    scan = next((s for s in scans if s["id"] == key), None)
    if not scan:
        raise HTTPException(404, "Скан не найден")
    try:
        data = cipher(deal_id, key).decrypt((ROOT / key).read_bytes())
    except (FileNotFoundError, InvalidToken):
        raise HTTPException(404, "Скан недоступен")
    return Response(data, media_type=scan["mime"], headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(scan['name'], safe='')}",
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })
