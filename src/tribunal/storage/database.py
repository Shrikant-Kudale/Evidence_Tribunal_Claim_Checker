"""Local history in SQLite (WAL). Never on the decision path."""
from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from ..schemas.domain import CheckResult


class HistoryStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS checks (id TEXT PRIMARY KEY, checked_at TEXT NOT NULL, "
                       "verdict TEXT NOT NULL, payload TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS ix_checks_time ON checks(checked_at)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=5)

    def save(self, result: CheckResult) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT OR REPLACE INTO checks VALUES (?, ?, ?, ?)",
                       (result.id, result.checked_at, result.verdict.value, result.model_dump_json()))

    def page(self, limit: int, offset: int) -> tuple[int, list[CheckResult]]:
        with closing(self._connect()) as db:
            total = db.execute("SELECT COUNT(*) FROM checks").fetchone()[0]
            rows = db.execute("SELECT payload FROM checks ORDER BY checked_at DESC, rowid DESC LIMIT ? OFFSET ?",
                              (limit, offset)).fetchall()
        return total, [CheckResult.model_validate_json(r[0]) for r in rows]
