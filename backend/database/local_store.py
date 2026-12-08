import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from database.seed import assign_default_host, ensure_admin, seed_if_empty

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    avatar_url TEXT,
    role TEXT NOT NULL DEFAULT 'member',
    phone TEXT
);
CREATE TABLE IF NOT EXISTS user_preferences (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    preferences TEXT NOT NULL,
    onboarding_completed INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS photography_styles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    style_name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    organizer_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    organizer_name TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    city TEXT NOT NULL,
    exact_location TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    event_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    photography_style TEXT NOT NULL REFERENCES photography_styles(style_name),
    experience_level TEXT NOT NULL,
    max_participants INTEGER NOT NULL CHECK (max_participants > 0),
    registration_fee INTEGER NOT NULL DEFAULT 0 CHECK (registration_fee >= 0),
    equipment_recommendations TEXT NOT NULL DEFAULT '',
    image_url TEXT,
    review_note TEXT,
    event_status TEXT NOT NULL DEFAULT 'pending_approval'
        CHECK (event_status IN ('pending_approval', 'published', 'rejected', 'cancelled')),
    is_synthetic INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_events_city_date ON events(city, event_date);
CREATE INDEX IF NOT EXISTS idx_events_status ON events(event_status);
CREATE TABLE IF NOT EXISTS registrations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    booking_status TEXT NOT NULL DEFAULT 'confirmed'
        CHECK (booking_status IN ('confirmed', 'waitlisted', 'cancelled')),
    payment_status TEXT NOT NULL DEFAULT 'not_required'
        CHECK (payment_status IN ('not_required', 'demo_pending', 'demo_paid')),
    amount INTEGER NOT NULL DEFAULT 0,
    registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (event_id, user_id)
);
CREATE TABLE IF NOT EXISTS agent_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    agent_name TEXT NOT NULL,
    task TEXT NOT NULL,
    input_summary TEXT NOT NULL,
    output_summary TEXT NOT NULL,
    execution_status TEXT NOT NULL CHECK (execution_status IN ('success', 'error')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def data_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "data"


def db_path() -> Path:
    return Path(os.getenv("PHOTOWALK_DB_PATH", data_dir() / "photowalk_demo.db"))


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    if "image_url" not in {r["name"] for r in conn.execute("PRAGMA table_info(events)")}:
        conn.execute("ALTER TABLE events ADD COLUMN image_url TEXT")  # databases created before cover photos
    if "avatar_url" not in {r["name"] for r in conn.execute("PRAGMA table_info(users)")}:
        conn.execute("ALTER TABLE users ADD COLUMN avatar_url TEXT")  # databases created before profile photos
    if "role" not in {r["name"] for r in conn.execute("PRAGMA table_info(users)")}:
        conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'member'")  # databases created before admins
    if "review_note" not in {r["name"] for r in conn.execute("PRAGMA table_info(events)")}:
        conn.execute("ALTER TABLE events ADD COLUMN review_note TEXT")  # the admin's reason when a walk is denied
    if "phone" not in {r["name"] for r in conn.execute("PRAGMA table_info(users)")}:
        conn.execute("ALTER TABLE users ADD COLUMN phone TEXT")  # asked for when booking, shared with the host
    seed_if_empty(conn)
    ensure_admin(conn)
    assign_default_host(conn)
    conn.commit()  # callers may open their own transaction (BEGIN IMMEDIATE), so none may be left open here
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
