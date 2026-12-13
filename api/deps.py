"""Akses database untuk route dan middleware."""
from api.database import get_db


def db_of(app):
    """Pakai database yang disuntikkan lewat app.state (untuk tes), jika tidak ada pakai MongoDB asli."""
    injected = getattr(app.state, "db", None)
    return injected if injected is not None else get_db()
