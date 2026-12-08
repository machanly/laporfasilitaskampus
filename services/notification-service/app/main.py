"""notification-service (Service C): konsumen event ticket.resolved."""
import json
import logging
import os
import sqlite3
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import pika
from fastapi import FastAPI

from app.problems import install

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("notification-service")

QUEUE = "ticket.resolved"


def db_path() -> str:
    return os.getenv("DB_PATH", "notification.db")


def rabbitmq_url() -> str:
    return os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL,
                ticket_id INTEGER NOT NULL,
                recipient TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL)"""
        )


def save_notification(event: dict) -> None:
    message = f"Laporan #{event['ticket_id']} untuk fasilitas {event['facility_id']} telah selesai ditangani."
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO notifications (event_id, ticket_id, recipient, message, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                event["event_id"],
                event["ticket_id"],
                event["reporter"],
                message,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    log.info("notifikasi untuk %s: %s", event["reporter"], message)


def on_message(ch, method, properties, body):
    try:
        save_notification(json.loads(body))
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception:
        log.exception("gagal memproses event; pesan dikembalikan ke antrean")
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def consume_forever() -> None:
    while True:
        try:
            conn = pika.BlockingConnection(pika.URLParameters(rabbitmq_url()))
            ch = conn.channel()
            ch.queue_declare(queue=QUEUE, durable=True)
            ch.basic_qos(prefetch_count=1)
            ch.basic_consume(queue=QUEUE, on_message_callback=on_message)
            log.info("menunggu event di antrean %s", QUEUE)
            ch.start_consuming()
        except Exception as exc:
            log.warning("koneksi broker gagal (%s); mencoba lagi dalam 3 detik", exc)
            time.sleep(3)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    if os.getenv("DISABLE_CONSUMER") != "1":
        threading.Thread(target=consume_forever, daemon=True).start()
    yield


app = FastAPI(title="notification-service", version="1.0.0", lifespan=lifespan)
install(app)


@app.get("/health")
def health():
    return {"status": "ok", "service": "notification-service"}


@app.get("/notifications")
def list_notifications():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM notifications ORDER BY id").fetchall()
    return [dict(r) for r in rows]
