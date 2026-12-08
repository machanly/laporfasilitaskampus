"""ticket-service (Service B): laporan kerusakan fasilitas.

Memanggil facility-service lewat REST dan menerbitkan event ticket.resolved ke RabbitMQ.
"""
import json
import logging
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal

import httpx
import pika
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO)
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


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="ticket-service", version="1.0.0", lifespan=lifespan)


class TicketCreate(BaseModel):
    facility_id: int
    description: str = Field(min_length=5)


class StatusUpdate(BaseModel):
    status: Literal["open", "in_progress", "resolved"]


def row_to_ticket(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["facility_verified"] = bool(d["facility_verified"])
    return d


# ---- panggilan sinkron B -> A ----
def fetch_facility(facility_id: int) -> dict | None:
    """Mengembalikan data fasilitas, atau None bila tidak ada (404).

    TODO Tahap 4: tambah retry, circuit breaker, dan fallback bila facility-service mati.
    """
    try:
        resp = httpx.get(f"{facility_url()}/facilities/{facility_id}", timeout=3.0)
    except httpx.HTTPError as exc:
        log.error("facility-service tidak terjangkau: %s", exc)
        raise HTTPException(status_code=503, detail="facility-service tidak tersedia") from exc
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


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
            properties=pika.BasicProperties(content_type="application/json", delivery_mode=2),
        )
    finally:
        conn.close()
    log.info("event ticket.resolved diterbitkan untuk tiket %s", ticket["id"])


@app.get("/health")
def health():
    return {"status": "ok", "service": "ticket-service"}


@app.post("/tickets", status_code=201)
def create_ticket(body: TicketCreate):
    if fetch_facility(body.facility_id) is None:
        raise HTTPException(status_code=404, detail="Fasilitas tidak ditemukan")
    # TODO Tahap 3: reporter diambil dari token JWT
    reporter = "anonymous"
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO tickets (facility_id, description, reporter, created_at) VALUES (?, ?, ?, ?)",
            (body.facility_id, body.description, reporter, now),
        )
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (cur.lastrowid,)).fetchone()
    return row_to_ticket(row)


@app.get("/tickets")
def list_tickets(status: Literal["open", "in_progress", "resolved"] | None = None):
    query, args = "SELECT * FROM tickets", ()
    if status:
        query, args = query + " WHERE status = ?", (status,)
    with get_conn() as conn:
        rows = conn.execute(query + " ORDER BY id", args).fetchall()
    return [row_to_ticket(r) for r in rows]


@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Tiket tidak ditemukan")
    return row_to_ticket(row)


@app.patch("/tickets/{ticket_id}/status")
def update_status(ticket_id: int, body: StatusUpdate):
    # TODO Tahap 3: hanya admin
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Tiket tidak ditemukan")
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
