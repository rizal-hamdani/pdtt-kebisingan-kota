"""Validasi unggahan file."""
import os

from fastapi import HTTPException, UploadFile

from api import config

CHUNK = 1024 * 1024


def check_extension(filename: str) -> str:
    """Kembalikan nama file aman (tanpa folder) bila ekstensinya diizinkan."""
    safe = os.path.basename((filename or "").replace("\\", "/"))
    ext = safe.rsplit(".", 1)[-1].lower() if "." in safe else ""
    allowed = config.allowed_extensions()
    if not safe or ext not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Ekstensi tidak diizinkan. Gunakan: {', '.join(sorted(allowed))}",
        )
    return safe


async def read_limited(file: UploadFile) -> bytes:
    """Baca isi file per potongan dan hentikan bila melebihi batas ukuran."""
    limit = config.max_upload_bytes()
    data = bytearray()
    while True:
        chunk = await file.read(CHUNK)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > limit:
            raise HTTPException(
                status_code=413,
                detail=f"File melebihi batas {limit // (1024 * 1024)} MB",
            )
    if not data:
        raise HTTPException(status_code=400, detail="File kosong")
    return bytes(data)
