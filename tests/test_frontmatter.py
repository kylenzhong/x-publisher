from __future__ import annotations

from datetime import datetime
from pathlib import Path

from x_publisher.frontmatter import load_draft, save_draft
from x_publisher.models import Draft, MediaAttachment, State


def test_round_trip(tmp_path: Path):
    target = tmp_path / "2026-04-28-roundtrip.md"
    d = Draft(
        slug="roundtrip",
        body="hello\n\n---\n\nworld",
        created=datetime(2026, 4, 28),
        status=State.APPROVED,
        publish_at=datetime(2026, 5, 1, 9, 0),
        thread=True,
        media=[MediaAttachment(path="./media/a.png", alt="a")],
        tags=["launch"],
        source_path=target,
    )
    save_draft(d)
    loaded = load_draft(target)
    assert loaded.slug == "roundtrip"
    assert loaded.status == State.APPROVED
    assert loaded.thread
    assert loaded.media[0].path == "./media/a.png"
    assert loaded.media[0].alt == "a"
    assert loaded.publish_at == datetime(2026, 5, 1, 9, 0)
    assert "world" in loaded.body


def test_thread_segments():
    d = Draft(slug="x", body="one\n---\ntwo\n---\nthree", thread=True)
    assert d.thread_segments() == ["one", "two", "three"]


def test_non_thread_returns_one_segment():
    d = Draft(slug="x", body="just one", thread=False)
    assert d.thread_segments() == ["just one"]
