"""facility-service (Service A): data fasilitas kampus."""
import os
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.observability import setup_logging, setup_tracing
from app.problems import ProblemError, install


def db_path() -> str:
    return os.getenv("DB_PATH", "facility.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    return conn


SEED = [
    ("Proyektor B203", "Gedung B", "elektronik"),
    ("AC Ruang A101", "Gedung A", "elektronik"),
    ("Kran Toilet Lantai 2", "Gedung C", "sanitasi"),
    ("Lampu Koridor Perpustakaan", "Perpustakaan", "kelistrikan"),
    ("Kursi Kelas B105", "Gedung B", "furnitur"),
]


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS facilities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                building TEXT NOT NULL,
                category TEXT NOT NULL)"""
        )
        if conn.execute("SELECT COUNT(*) FROM facilities").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO facilities (name, building, category) VALUES (?, ?, ?)", SEED
            )


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


setup_logging("facility-service")
app = FastAPI(title="facility-service", version="1.0.0", lifespan=lifespan)
install(app)
setup_tracing(app, "facility-service")


@app.get("/health")
def health():
    return {"status": "ok", "service": "facility-service"}


@app.get("/facilities")
def list_facilities():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM facilities ORDER BY id").fetchall()
    return [dict(r) for r in rows]


@app.get("/facilities/{facility_id}")
def get_facility(facility_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM facilities WHERE id = ?", (facility_id,)).fetchone()
    if row is None:
        raise ProblemError(404, "ERR-FAC-001", "Fasilitas tidak ditemukan",
                           f"Fasilitas dengan id {facility_id} tidak ada.")
    return dict(row)
