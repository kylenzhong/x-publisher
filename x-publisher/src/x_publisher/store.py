"""SQLite state log — audit trail of every transition + post ID + error."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from .models import State

SCHEMA = """
CREATE TABLE IF NOT EXISTS state_transitions (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  slug      TEXT    NOT NULL,
  from_state TEXT,
  to_state  TEXT    NOT NULL,
  ts        TEXT    NOT NULL,
  actor     TEXT,
  note      TEXT
);

CREATE TABLE IF NOT EXISTS posts (
  slug         TEXT PRIMARY KEY,
  post_id      TEXT,
  url          TEXT,
  posted_at    TEXT,
  is_thread    INTEGER DEFAULT 0,
  reply_count  INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS errors (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  slug  TEXT    NOT NULL,
  ts    TEXT    NOT NULL,
  error TEXT
);

CREATE INDEX IF NOT EXISTS idx_transitions_slug ON state_transitions(slug);
CREATE INDEX IF NOT EXISTS idx_errors_slug      ON errors(slug);
"""


class Store:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _init(self) -> None:
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.db_path)
        c.row_factory = sqlite3.Row
        return c

    # ── transitions ────────────────────────────────────────────────────────

    def log_transition(
        self,
        slug: str,
        from_state: State | None,
        to_state: State,
        actor: str = "cli",
        note: str | None = None,
    ) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT INTO state_transitions (slug, from_state, to_state, ts, actor, note) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    slug,
                    from_state.value if from_state else None,
                    to_state.value,
                    datetime.utcnow().isoformat(timespec="seconds"),
                    actor,
                    note,
                ),
            )

    def transitions_for(self, slug: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM state_transitions WHERE slug = ? ORDER BY id ASC",
                (slug,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ── posts ──────────────────────────────────────────────────────────────

    def record_post(
        self,
        slug: str,
        post_id: str,
        url: str,
        is_thread: bool = False,
        reply_count: int = 0,
    ) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT INTO posts (slug, post_id, url, posted_at, is_thread, reply_count) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(slug) DO UPDATE SET post_id=excluded.post_id, url=excluded.url, "
                "posted_at=excluded.posted_at, is_thread=excluded.is_thread, "
                "reply_count=excluded.reply_count",
                (
                    slug,
                    post_id,
                    url,
                    datetime.utcnow().isoformat(timespec="seconds"),
                    1 if is_thread else 0,
                    reply_count,
                ),
            )

    def get_post(self, slug: str) -> dict | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM posts WHERE slug = ?", (slug,)).fetchone()
        return dict(row) if row else None

    # ── errors ─────────────────────────────────────────────────────────────

    def log_error(self, slug: str, error: str) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT INTO errors (slug, ts, error) VALUES (?, ?, ?)",
                (slug, datetime.utcnow().isoformat(timespec="seconds"), error),
            )

    def errors_for(self, slug: str) -> list[dict]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM errors WHERE slug = ? ORDER BY id DESC", (slug,)
            ).fetchall()
        return [dict(r) for r in rows]
