"""Cover photos uploaded by hosts. The image bytes are the request body, checked by their file signature."""

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from database.local_store import db_path
from routes.auth import current_user
from schemas.auth import UserOut

router = APIRouter(prefix="/uploads", tags=["uploads"])

MAX_BYTES = 5 * 1024 * 1024
NAME = re.compile(r"[a-f0-9]{32}\.(jpg|png|webp)")
MEDIA = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def upload_dir() -> Path:
    path = db_path().parent / "uploads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def image_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def is_upload(value: str) -> bool:
    match = re.fullmatch(r"/api/uploads/(.+)", value)
    return bool(match and NAME.fullmatch(match.group(1)) and (upload_dir() / match.group(1)).is_file())


@router.post("", status_code=201)
async def upload(request: Request, user: UserOut = Depends(current_user)) -> dict:
    if int(request.headers.get("content-length") or 0) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="The photo must be 5 MB or smaller")
    data = await request.body()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="The photo must be 5 MB or smaller")
    kind = image_type(data)
    if kind is None:
        raise HTTPException(status_code=415, detail="Upload a JPG, PNG or WebP photo")
    name = f"{uuid.uuid4().hex}.{kind}"
    (upload_dir() / name).write_bytes(data)
    return {"url": f"/api/uploads/{name}"}


@router.get("/{name}")
def get_upload(name: str) -> FileResponse:
    path = upload_dir() / name
    if not NAME.fullmatch(name) or not path.is_file():
        raise HTTPException(status_code=404, detail="Photo not found")
    return FileResponse(path, media_type=MEDIA[name.rsplit(".", 1)[1]], headers={"Cache-Control": "public, max-age=31536000, immutable"})
