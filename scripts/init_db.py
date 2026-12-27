"""Buat koleksi, validator, dan indeks: python -m scripts.init_db"""
from api.database import get_db, init_db

if __name__ == "__main__":
    db = init_db(get_db())
    print(f"Database '{db.name}' siap. Koleksi: {sorted(db.list_collection_names())}")
