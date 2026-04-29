from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from x_publisher.frontmatter import save_draft
from x_publisher.models import Draft, MediaAttachment, State
from x_publisher.store import Store
from x_publisher.workflow import Workflow
from x_publisher.x_client import XClient


@pytest.fixture
def tmp_drafts(tmp_path: Path) -> Path:
    d = tmp_path / "drafts"
    d.mkdir()
    return d


@pytest.fixture
def store(tmp_path: Path) -> Store:
    return Store(tmp_path / "state.db")


@pytest.fixture
def wf(tmp_drafts, store) -> Workflow:
    return Workflow(drafts_dir=tmp_drafts, store=store, x_client=XClient(dry_run=True))


def make_draft(
    drafts_dir: Path,
    slug: str = "hello-world",
    body: str = "Hello world",
    status: State = State.DRAFT,
    thread: bool = False,
    direct: bool = False,
    publish_at=None,
    media: list[MediaAttachment] | None = None,
) -> Draft:
    target = drafts_dir / f"2026-04-28-{slug}.md"
    d = Draft(
        slug=slug,
        body=body,
        created=datetime(2026, 4, 28),
        status=status,
        thread=thread,
        direct=direct,
        publish_at=publish_at,
        media=media or [],
        source_path=target,
    )
    save_draft(d)
    return d
