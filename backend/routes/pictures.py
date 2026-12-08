"""Serves photos from the Pictures folder as resized, cached JPEGs (the originals are 1-4 MB)."""

import hashlib
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from agents.tools.photo_tools import scan_pictures
from database.local_store import db_path

router = APIRouter(prefix="/pictures", tags=["pictures"])

MAX_SIDE = 1600
MEDIA = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def resized(path: Path) -> Path:
    """A 1600px JPEG copy, regenerated when the original changes. Falls back to the original without Pillow."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return path
    stat = path.stat()
    key = hashlib.sha1(f"{path}|{stat.st_mtime_ns}|{stat.st_size}".encode()).hexdigest()
    cache = db_path().parent / "picture_cache"
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / f"{key}.jpg"
    if not out.is_file():
        with Image.open(path) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            tmp = cache / f"{key}.{uuid.uuid4().hex}.tmp"  # unique, so parallel requests don't clash
            image.save(tmp, "JPEG", quality=80, optimize=True)
        tmp.replace(out)
    return out


@router.get("/{city}/{name}")
def get_picture(city: str, name: str) -> FileResponse:
    picture = scan_pictures().get(f"{city}/{name}")  # only files that are really in the folder
    if picture is None:
        raise HTTPException(status_code=404, detail="Photo not found")
    path = resized(picture["path"])
    return FileResponse(path, media_type=MEDIA.get(path.suffix.lower(), "image/jpeg"), headers={"Cache-Control": "public, max-age=3600"})
