"""ticket-service (Service B): laporan kerusakan fasilitas.

Memanggil facility-service lewat REST dan menerbitkan event ticket.resolved ke RabbitMQ.
"""
import json
import logging
import os
import sqlite3
import threading
import time
import uuid
from contextlib import asynccontextmanager
from collections import namedtuple
from datetime import datetime, timezone
from typing import Literal

import httpx
import pika
from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field

from app.observability import correlation_id_var, setup_logging, setup_tracing
from app.problems import ProblemError, install
from app.resilience import CircuitBreaker
from app.security import create_token, current_user, hash_password, jwt_secret, require_role, verify_password

log = logging.getLogger("ticket-service")

QUEUE = "ticket.resolved"


def db_path() -> str:
    return os.getenv("DB_PATH", "ticket.db")


def facility_url() -> str:
    return os.getenv("FACILITY_URL", "http://facility-service:8000")


def rabbitmq_url() -> str:
    return os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                facility_id INTEGER NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                reporter TEXT NOT NULL,
                facility_verified INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL)"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL)"""
        )


def seed_users() -> None:
    """Akun uji dibuat dari variabel lingkungan; password tidak ditulis di kode."""
    accounts = [
        ("mahasiswa", os.getenv("SEED_USER_PASSWORD"), "user"),
        ("admin", os.getenv("SEED_ADMIN_PASSWORD"), "admin"),
    ]
    with get_conn() as conn:
        for username, password, role in accounts:
            if not password:
                raise RuntimeError("SEED_USER_PASSWORD dan SEED_ADMIN_PASSWORD harus diatur di .env")
            conn.execute(
                "INSERT OR REPLACE INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (username, hash_password(password), role),
            )


@asynccontextmanager
async def lifespan(_: FastAPI):
    jwt_secret()  # gagal cepat bila secret belum diatur
    init_db()
    seed_users()
    if os.getenv("DISABLE_REVERIFY") != "1":
        threading.Thread(target=reverify_loop, daemon=True).start()
    yield


setup_logging("ticket-service")
app = FastAPI(title="ticket-service", version="1.0.0", lifespan=lifespan)
install(app)
setup_tracing(app, "ticket-service", instrument_httpx=True)


class LoginRequest(BaseModel):
    username: str
    password: str


class TicketCreate(BaseModel):
    facility_id: int
    description: str = Field(min_length=5)


class StatusUpdate(BaseModel):
    status: Literal["open", "in_progress", "resolved"]


def row_to_ticket(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["facility_verified"] = bool(d["facility_verified"])
    return d


# ---- panggilan sinkron B -> A (dengan timeout, retry, circuit breaker, fallback) ----
class FacilityUnavailable(Exception):
    """facility-service tidak dapat dihubungi atau membalas error server."""


Lookup = namedtuple("Lookup", ["status", "facility"])  # status: found | missing | unavailable

breaker = CircuitBreaker.from_env()


def pause(seconds: float) -> None:
    time.sleep(seconds)


def facility_request(facility_id: int) -> dict | None:
    """SATU kali panggilan ke facility-service. None = fasilitas tidak ada (404)."""
    timeout = float(os.getenv("FACILITY_TIMEOUT", "2"))
    headers = {}
    cid = correlation_id_var.get()
    if cid:  # correlation ID ikut berpindah ke facility-service
        headers["X-Correlation-ID"] = cid
    try:
        resp = httpx.get(f"{facility_url()}/facilities/{facility_id}", timeout=timeout, headers=headers)
    except httpx.HTTPError as exc:  # termasuk timeout dan koneksi ditolak
        raise FacilityUnavailable(str(exc) or exc.__class__.__name__) from exc
    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        raise FacilityUnavailable(f"status {resp.status_code}")
    return resp.json()


def lookup_facility(facility_id: int) -> Lookup:
    """Panggilan B -> A yang tahan gangguan.

    - retry dengan jeda bertambah bila gagal (hanya gangguan jaringan/5xx, bukan 404),
    - circuit breaker menolak panggilan lebih awal saat A diketahui bermasalah,
    - hasil 'unavailable' dipakai pemanggil untuk fallback.
    """
    attempts = int(os.getenv("FACILITY_RETRIES", "3"))
    backoff = float(os.getenv("FACILITY_BACKOFF", "0.2"))
    for attempt in range(1, attempts + 1):
        if not breaker.allow():
            log.warning("breaker %s: panggilan ke facility-service dilewati", breaker.state)
            return Lookup("unavailable", None)
        try:
            data = facility_request(facility_id)
        except FacilityUnavailable as exc:
            breaker.record_failure()
            log.warning("facility-service gagal (percobaan %s/%s): %s", attempt, attempts, exc)
            if attempt < attempts:
                pause(backoff * 2 ** (attempt - 1))
            continue
        except Exception:
            breaker.record_failure()
            raise
        breaker.record_success()
        return Lookup("found", data) if data is not None else Lookup("missing", None)
    return Lookup("unavailable", None)


def reverify_pending() -> int:
    """Verifikasi ulang tiket yang dibuat saat fallback, begitu facility-service pulih."""
    with get_conn() as conn:
        pending = conn.execute("SELECT id, facility_id FROM tickets WHERE facility_verified = 0").fetchall()
    fixed = 0
    for row in pending:
        result = lookup_facility(row["facility_id"])
        if result.status == "unavailable":
            break  # A masih bermasalah; coba lagi pada putaran berikutnya
        if result.status == "found":
            with get_conn() as conn:
                conn.execute("UPDATE tickets SET facility_verified = 1 WHERE id = ?", (row["id"],))
            fixed += 1
        else:
            log.warning("tiket %s merujuk fasilitas %s yang tidak ada", row["id"], row["facility_id"])
    if fixed:
        log.info("%s tiket berhasil diverifikasi ulang", fixed)
    return fixed


def reverify_loop() -> None:
    interval = float(os.getenv("RECHECK_INTERVAL", "15"))
    while True:
        time.sleep(interval)
        try:
            reverify_pending()
        except Exception:
            log.exception("verifikasi ulang gagal")


# ---- event asinkron B -> C ----
def publish_ticket_resolved(ticket: dict) -> None:
    payload = {
        "event_id": str(uuid.uuid4()),
        "ticket_id": ticket["id"],
        "facility_id": ticket["facility_id"],
        "reporter": ticket["reporter"],
        "resolved_at": datetime.now(timezone.utc).isoformat(),
    }
    conn = pika.BlockingConnection(pika.URLParameters(rabbitmq_url()))
    try:
        ch = conn.channel()
        ch.queue_declare(queue=QUEUE, durable=True)
        ch.basic_publish(
            exchange="",
            routing_key=QUEUE,
            body=json.dumps(payload),
            properties=pika.BasicProperties(
                content_type="application/json",
                delivery_mode=2,
                headers={"correlation_id": correlation_id_var.get()} if correlation_id_var.get() else None,
            ),
        )
    finally:
        conn.close()
    log.info("event ticket.resolved diterbitkan untuk tiket %s", ticket["id"])


@app.get("/health")
def health():
    return {"status": "ok", "service": "ticket-service", "facility_circuit_breaker": breaker.state}


@app.post("/auth/login")
def login(body: LoginRequest):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (body.username,)).fetchone()
    if row is None or not verify_password(body.password, row["password_hash"]):
        raise ProblemError(401, "ERR-AUTH-002", "Username atau password salah")
    token, expires_in = create_token(row["username"], row["role"])
    return {"access_token": token, "token_type": "bearer", "expires_in": expires_in}


@app.post("/tickets", status_code=201)
def create_ticket(body: TicketCreate, user: dict = Depends(require_role("user", "admin"))):
    result = lookup_facility(body.facility_id)
    if result.status == "missing":
        raise ProblemError(404, "ERR-FAC-001", "Fasilitas tidak ditemukan",
                           f"Fasilitas dengan id {body.facility_id} tidak ada.")
    # Fallback: bila facility-service tidak tersedia, tiket tetap diterima dan ditandai belum terverifikasi.
    verified = result.status == "found"
    if not verified:
        log.warning("FALLBACK: tiket untuk fasilitas %s dibuat tanpa verifikasi", body.facility_id)
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO tickets (facility_id, description, reporter, facility_verified, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (body.facility_id, body.description, user["username"], int(verified), now),
        )
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_ticket(row)


@app.get("/tickets")
def list_tickets(status: Literal["open", "in_progress", "resolved"] | None = None,
                 user: dict = Depends(current_user)):
    """Admin melihat semua tiket; user hanya melihat tiket miliknya."""
    clauses, args = [], []
    if status:
        clauses.append("status = ?")
        args.append(status)
    if user["role"] != "admin":
        clauses.append("reporter = ?")
        args.append(user["username"])
    query = "SELECT * FROM tickets" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY id"
    with get_conn() as conn:
        rows = conn.execute(query, args).fetchall()
    return [row_to_ticket(r) for r in rows]


@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int, user: dict = Depends(current_user)):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise ProblemError(404, "ERR-TKT-001", "Tiket tidak ditemukan", f"Tiket dengan id {ticket_id} tidak ada.")
    if user["role"] != "admin" and row["reporter"] != user["username"]:
        raise ProblemError(403, "ERR-AUTH-003", "Peran tidak diizinkan", "Tiket ini milik pengguna lain.")
    return row_to_ticket(row)


@app.patch("/tickets/{ticket_id}/status")
def update_status(ticket_id: int, body: StatusUpdate, _admin: dict = Depends(require_role("admin"))):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if row is None:
            raise ProblemError(404, "ERR-TKT-001", "Tiket tidak ditemukan", f"Tiket dengan id {ticket_id} tidak ada.")
        previous = row["status"]
        conn.execute("UPDATE tickets SET status = ? WHERE id = ?", (body.status, ticket_id))
        updated = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    ticket = row_to_ticket(updated)
    if body.status == "resolved" and previous != "resolved":
        try:
            publish_ticket_resolved(ticket)
        except Exception:  # status sudah tersimpan; kegagalan broker dicatat saja
            log.exception("gagal menerbitkan event ticket.resolved")
    return ticket
