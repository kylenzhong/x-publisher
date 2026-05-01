from __future__ import annotations

from pathlib import Path

from x_publisher.models import State
from x_publisher.store import Store


def test_log_and_read_transitions(tmp_path: Path):
    s = Store(tmp_path / "state.db")
    s.log_transition("a", None, State.DRAFT, actor="cli", note="new")
    s.log_transition("a", State.DRAFT, State.NEEDS_REVIEW, actor="cli")
    s.log_transition("a", State.NEEDS_REVIEW, State.APPROVED, actor="cli")
    rows = s.transitions_for("a")
    assert [r["to_state"] for r in rows] == ["draft", "needs-review", "approved"]


def test_record_post_upsert(tmp_path: Path):
    s = Store(tmp_path / "state.db")
    s.record_post("b", "p1", "https://x.com/1")
    s.record_post("b", "p2", "https://x.com/2", is_thread=True, reply_count=3)
    p = s.get_post("b")
    assert p["post_id"] == "p2"
    assert p["is_thread"] == 1
    assert p["reply_count"] == 3


def test_errors(tmp_path: Path):
    s = Store(tmp_path / "state.db")
    s.log_error("c", "rate limited")
    s.log_error("c", "auth expired")
    rows = s.errors_for("c")
    assert len(rows) == 2
    assert rows[0]["error"] == "auth expired"  # newest first
