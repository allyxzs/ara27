import sqlite3
import time
from pathlib import Path

from .settings import settings


def connection():
    db = Path(settings.database)
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db, timeout=20)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("CREATE TABLE IF NOT EXISTS seen(id TEXT PRIMARY KEY, created REAL)")
    conn.execute("CREATE TABLE IF NOT EXISTS inbound(id TEXT PRIMARY KEY, phone TEXT, media_id TEXT, kind TEXT, created REAL)")
    conn.execute("CREATE TABLE IF NOT EXISTS subscriptions(phone TEXT PRIMARY KEY, topic TEXT, last_guid TEXT, enabled INTEGER NOT NULL DEFAULT 1)")
    return conn


def mark_seen(message_id: str) -> bool:
    with connection() as conn:
        cursor = conn.execute("INSERT OR IGNORE INTO seen VALUES (?,?)", (message_id, time.time()))
        return cursor.rowcount == 1


def remember_media(message_id: str, phone: str, media_id: str, kind: str):
    with connection() as conn:
        conn.execute("INSERT OR REPLACE INTO inbound VALUES (?,?,?,?,?)", (message_id, phone, media_id, kind, time.time()))


def quoted_media(message_id: str, phone: str):
    with connection() as conn:
        row = conn.execute("SELECT media_id,kind FROM inbound WHERE id=? AND phone=?", (message_id, phone)).fetchone()
        return row


def subscribe(phone: str, topic: str):
    with connection() as conn:
        conn.execute("INSERT INTO subscriptions(phone,topic,last_guid,enabled) VALUES (?,?,NULL,1) ON CONFLICT(phone) DO UPDATE SET topic=excluded.topic,enabled=1,last_guid=NULL", (phone, topic))


def unsubscribe(phone: str):
    with connection() as conn:
        conn.execute("UPDATE subscriptions SET enabled=0 WHERE phone=?", (phone,))
