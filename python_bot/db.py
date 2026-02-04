from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Optional


@dataclass
class PendingRequest:
    id: int
    user_id: int
    username: str
    hwid: str
    amount: int
    created_at: str
    status: str  # pending/approved/rejected
    note: str


@dataclass
class LicenseRow:
    id: int
    user_id: int
    username: str
    hwid: str
    token: str
    created_at: str
    status: str  # active/revoked


class DB:
    def __init__(self, path: str = "bot.sqlite"):
        self.path = path
        self._init()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._conn() as c:
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS buy_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    hwid TEXT NOT NULL,
                    amount INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    note TEXT NOT NULL
                )
                """
            )
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS licenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL,
                    hwid TEXT NOT NULL UNIQUE,
                    token TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL
                )
                """
            )

    # ✅ Очистка pending-заявок конкретного пользователя
    def clear_pending_by_user(self, user_id: int) -> int:
        with self._conn() as c:
            cur = c.execute(
                "DELETE FROM buy_requests WHERE user_id=? AND status='pending'",
                (user_id,),
            )
            return int(cur.rowcount or 0)

    # ✅ Очистка ВСЕХ pending-заявок (удобно для тестов)
    def clear_all_pending(self) -> int:
        with self._conn() as c:
            cur = c.execute("DELETE FROM buy_requests WHERE status='pending'")
            return int(cur.rowcount or 0)

    # ===== Requests =====
    def create_request(self, user_id: int, username: str, hwid: str, amount: int, created_at: str, note: str) -> int:
        with self._conn() as c:
            cur = c.execute(
                """
                INSERT INTO buy_requests(user_id, username, hwid, amount, created_at, status, note)
                VALUES(?,?,?,?,?,'pending',?)
                """,
                (user_id, username, hwid, amount, created_at, note),
            )
            return int(cur.lastrowid)

    def get_request(self, req_id: int) -> Optional[PendingRequest]:
        with self._conn() as c:
            row = c.execute("SELECT * FROM buy_requests WHERE id=?", (req_id,)).fetchone()
            if not row:
                return None
            return PendingRequest(**dict(row))

    def set_request_status(self, req_id: int, status: str) -> None:
        with self._conn() as c:
            c.execute("UPDATE buy_requests SET status=? WHERE id=?", (status, req_id))

    def has_pending_request(self, user_id: int) -> bool:
        with self._conn() as c:
            row = c.execute(
                "SELECT 1 FROM buy_requests WHERE user_id=? AND status='pending' LIMIT 1",
                (user_id,),
            ).fetchone()
            return row is not None

    # ===== Licenses =====
    def get_license_by_hwid(self, hwid: str) -> Optional[LicenseRow]:
        with self._conn() as c:
            row = c.execute("SELECT * FROM licenses WHERE hwid=?", (hwid,)).fetchone()
            if not row:
                return None
            return LicenseRow(**dict(row))

    def get_license_by_user(self, user_id: int) -> Optional[LicenseRow]:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM licenses WHERE user_id=? AND status='active' ORDER BY id DESC LIMIT 1",
                (user_id,),
            ).fetchone()
            if not row:
                return None
            return LicenseRow(**dict(row))

    def upsert_license(self, user_id: int, username: str, hwid: str, token: str, created_at: str) -> None:
        with self._conn() as c:
            c.execute(
                """
                INSERT INTO licenses(user_id, username, hwid, token, created_at, status)
                VALUES(?,?,?,?,?,'active')
                ON CONFLICT(hwid) DO UPDATE SET
                    user_id=excluded.user_id,
                    username=excluded.username,
                    token=excluded.token,
                    created_at=excluded.created_at,
                    status='active'
                """,
                (user_id, username, hwid, token, created_at),
            )

    def revoke_hwid(self, hwid: str) -> bool:
        with self._conn() as c:
            cur = c.execute("UPDATE licenses SET status='revoked' WHERE hwid=?", (hwid,))
            return (cur.rowcount or 0) > 0
