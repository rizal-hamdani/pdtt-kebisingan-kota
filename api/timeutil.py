"""Zona waktu aplikasi dan pengurai waktu rekam."""
import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException

from api import config

log = logging.getLogger("api.time")
FUTURE_TOLERANCE = timedelta(minutes=5)


def app_tz():
    name = config.timezone_name()
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        # Windows tidak punya basis data zona waktu bawaan; solusinya: pip install tzdata
        if name == "Asia/Makassar":
            log.warning("tzdata belum terpasang; memakai UTC+8 tetap untuk Asia/Makassar (pip install tzdata)")
            return timezone(timedelta(hours=8), "WITA")
        raise


def parse_recorded_at(raw):
    """Ubah teks ISO (mis. 2026-12-14T10:30) menjadi datetime UTC.

    Waktu tanpa zona dianggap waktu setempat (APP_TIMEZONE). Tolak format salah dan waktu di masa depan.
    """
    if raw is None or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        raise HTTPException(status_code=400, detail="recorded_at tidak valid. Gunakan format ISO, mis. 2026-12-14T10:30")
    if value.tzinfo is None:
        value = value.replace(tzinfo=app_tz())
    value = value.astimezone(timezone.utc)
    if value > datetime.now(timezone.utc) + FUTURE_TOLERANCE:
        raise HTTPException(status_code=400, detail="Waktu rekam tidak boleh di masa depan")
    return value
