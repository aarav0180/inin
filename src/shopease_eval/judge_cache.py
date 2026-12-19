"""SQLite cache for validated model judgments; conversation text is never stored."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class JudgeCache:
    """Persist result-only judgments so interrupted runs can resume safely."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS judgments ("
                "cache_key TEXT PRIMARY KEY, payload_json TEXT NOT NULL)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS request_attempts ("
                "provider TEXT NOT NULL, attempted_at REAL NOT NULL)"
            )

    def get(self, cache_key: str) -> dict[str, Any] | None:
        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT payload_json FROM judgments WHERE cache_key = ?", (cache_key,)
            ).fetchone()
        if row is None:
            return None
        try:
            payload = json.loads(row[0])
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("cached judgment is malformed") from exc
        if not isinstance(payload, dict):
            raise ValueError("cached judgment is malformed")
        return payload

    def put(self, cache_key: str, payload: dict[str, Any]) -> None:
        serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "INSERT INTO judgments (cache_key, payload_json) VALUES (?, ?) "
                "ON CONFLICT(cache_key) DO UPDATE SET payload_json=excluded.payload_json",
                (cache_key, serialized),
            )

    def reserve_request(
        self,
        provider: str,
        *,
        budget: int,
        now: datetime | None = None,
    ) -> bool:
        """Record one attempted call within a rolling 24-hour local safety budget."""

        if budget < 1:
            return False
        current_time = now or datetime.now(UTC)
        timestamp = current_time.timestamp()
        cutoff = timestamp - 24 * 60 * 60
        with sqlite3.connect(self.path, timeout=10) as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM request_attempts WHERE attempted_at < ?", (cutoff,))
            count = connection.execute(
                "SELECT COUNT(*) FROM request_attempts WHERE provider = ? AND attempted_at >= ?",
                (provider, cutoff),
            ).fetchone()[0]
            if count >= budget:
                return False
            connection.execute(
                "INSERT INTO request_attempts(provider, attempted_at) VALUES (?, ?)",
                (provider, timestamp),
            )
            return True
