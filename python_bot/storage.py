from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple
from datetime import datetime

DB_PATH = Path(__file__).with_name("bot.sqlite3")

def init_db():
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS licenses (
            user_id INTEGER PRIMARY KEY,
            license_key TEXT NOT NULL,
            hwid TEXT,
            token TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS throttles (
            user_id INTEGER PRIMARY KEY,
            last_paid_at TEXT
        )
        """
    )
    con.commit()
    con.close()

def set_license_key(user_id: int, license_key: str):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        """
        INSERT INTO licenses(user_id, license_key, hwid, token, created_at)
        VALUES(?, ?, NULL, NULL, ?)
        ON CONFLICT(user_id) DO UPDATE SET license_key=excluded.license_key
        """,
        (user_id, license_key, datetime.utcnow().isoformat()),
    )
    con.commit()
    con.close()

def get_license(user_id: int) -> Optional[Tuple[str, Optional[str], Optional[str]]]:
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT license_key, hwid, token FROM licenses WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    con.close()
    return row

def bind_hwid_and_token(user_id: int, hwid: str, token: str):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        "UPDATE licenses SET hwid=?, token=? WHERE user_id=?",
        (hwid, token, user_id),
    )
    con.commit()
    con.close()

def set_paid_throttle(user_id: int, iso_ts: str):
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute(
        """
        INSERT INTO throttles(user_id, last_paid_at)
        VALUES(?, ?)
        ON CONFLICT(user_id) DO UPDATE SET last_paid_at=excluded.last_paid_at
        """,
        (user_id, iso_ts),
    )
    con.commit()
    con.close()

def get_paid_throttle(user_id: int) -> Optional[str]:
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.execute("SELECT last_paid_at FROM throttles WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    con.close()
    return row[0] if row else None
