"""SQLite WAL LicenseOrbit store for SaaS seats, decisions & SHA-256 audit chain."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from licenseorbit.models import LicenseAuditDecision, SaasSeatAssignment, utc_now_iso


class LicenseOrbitStore:
    """Persistent SaaS seat inventory & reclamation audit ledger."""

    def __init__(self, db_path: str = "data/licenseorbit.db") -> None:
        self.db_path = db_path
        self._mem_conn: sqlite3.Connection | None = None
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        if self.db_path == ":memory:":
            if self._mem_conn is None:
                self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._mem_conn.row_factory = sqlite3.Row
            return self._mem_conn
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _close(self, conn: sqlite3.Connection) -> None:
        if self.db_path != ":memory:":
            conn.close()

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS saas_seats (
                    seat_id TEXT PRIMARY KEY,
                    user_email TEXT NOT NULL,
                    saas_app TEXT NOT NULL,
                    license_tier TEXT NOT NULL,
                    monthly_cost_usd REAL NOT NULL,
                    viewer_downgrade_cost_usd REAL NOT NULL,
                    days_since_last_login INTEGER NOT NULL,
                    writes_last_30d INTEGER NOT NULL,
                    is_executive_exempt INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS seat_decisions (
                    run_key TEXT PRIMARY KEY,
                    seat_id TEXT NOT NULL,
                    decision_json TEXT NOT NULL,
                    recorded_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    ref_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.commit()
        finally:
            self._close(conn)

    def reset(self) -> None:
        conn = self._connect()
        try:
            conn.executescript(
                """
                DELETE FROM saas_seats;
                DELETE FROM seat_decisions;
                DELETE FROM audit_events;
                """
            )
            conn.commit()
        finally:
            self._close(conn)

    def upsert_seats(self, seats: list[SaasSeatAssignment]) -> None:
        conn = self._connect()
        try:
            conn.executemany(
                """
                INSERT INTO saas_seats (
                    seat_id, user_email, saas_app, license_tier, monthly_cost_usd,
                    viewer_downgrade_cost_usd, days_since_last_login,
                    writes_last_30d, is_executive_exempt
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(seat_id) DO UPDATE SET
                    days_since_last_login=excluded.days_since_last_login,
                    writes_last_30d=excluded.writes_last_30d,
                    license_tier=excluded.license_tier
                """,
                [
                    (
                        s.seat_id,
                        s.user_email,
                        s.saas_app,
                        s.license_tier,
                        s.monthly_cost_usd,
                        s.viewer_downgrade_cost_usd,
                        s.days_since_last_login,
                        s.writes_last_30d,
                        int(s.is_executive_exempt),
                    )
                    for s in seats
                ],
            )
            conn.commit()
        finally:
            self._close(conn)

    def list_seats(self) -> list[SaasSeatAssignment]:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM saas_seats ORDER BY seat_id").fetchall()
            return [
                SaasSeatAssignment(
                    seat_id=r["seat_id"],
                    user_email=r["user_email"],
                    saas_app=r["saas_app"],
                    license_tier=r["license_tier"],
                    monthly_cost_usd=r["monthly_cost_usd"],
                    viewer_downgrade_cost_usd=r["viewer_downgrade_cost_usd"],
                    days_since_last_login=r["days_since_last_login"],
                    writes_last_30d=r["writes_last_30d"],
                    is_executive_exempt=bool(r["is_executive_exempt"]),
                )
                for r in rows
            ]
        finally:
            self._close(conn)

    def get_decision(self, run_key: str) -> LicenseAuditDecision | None:
        conn = self._connect()
        try:
            r = conn.execute(
                "SELECT decision_json FROM seat_decisions WHERE run_key = ?", (run_key,)
            ).fetchone()
            return LicenseAuditDecision.model_validate_json(r["decision_json"]) if r else None
        finally:
            self._close(conn)

    def save_decision(self, run_key: str, dec: LicenseAuditDecision) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO seat_decisions (run_key, seat_id, decision_json, recorded_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(run_key) DO UPDATE SET decision_json=excluded.decision_json
                """,
                (run_key, dec.seat_id, dec.model_dump_json(), utc_now_iso()),
            )
            conn.commit()
        finally:
            self._close(conn)

    def append_audit_event(
        self, ref_id: str, event_type: str, actor: str, payload: dict[str, Any]
    ) -> str:
        conn = self._connect()
        try:
            last = conn.execute(
                "SELECT event_hash FROM audit_events ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            prev_hash = last["event_hash"] if last else "GENESIS_0000000000"
            created_at = utc_now_iso()
            payload_json = json.dumps(payload, sort_keys=True)
            raw = f"{prev_hash}|{ref_id}|{event_type}|{actor}|{payload_json}|{created_at}"
            event_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
            conn.execute(
                """
                INSERT INTO audit_events (
                    ref_id, event_type, actor, payload_json, prev_hash, event_hash, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (ref_id, event_type, actor, payload_json, prev_hash, event_hash, created_at),
            )
            conn.commit()
            return event_hash
        finally:
            self._close(conn)

    def verify_audit_chain(self) -> bool:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM audit_events ORDER BY seq ASC").fetchall()
            expected_prev = "GENESIS_0000000000"
            for r in rows:
                if r["prev_hash"] != expected_prev:
                    return False
                raw = (
                    f"{r['prev_hash']}|{r['ref_id']}|{r['event_type']}|"
                    f"{r['actor']}|{r['payload_json']}|{r['created_at']}"
                )
                if hashlib.sha256(raw.encode("utf-8")).hexdigest() != r["event_hash"]:
                    return False
                expected_prev = r["event_hash"]
            return True
        finally:
            self._close(conn)

    def list_audit_events(self, limit: int = 100) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM audit_events ORDER BY seq DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            self._close(conn)
