"""Domain models — Draft, Thread, MediaAttachment, and the State enum."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class State(str, Enum):
    DRAFT = "draft"
    NEEDS_REVIEW = "needs-review"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    FAILED = "failed"
    KILLED = "killed"


# State machine — what transitions are legal.
LEGAL_TRANSITIONS: dict[State, set[State]] = {
    # DRAFT can go to NEEDS_REVIEW, APPROVED, or (via direct mode) PUBLISHED/FAILED.
    State.DRAFT: {State.NEEDS_REVIEW, State.APPROVED, State.PUBLISHED, State.FAILED, State.KILLED},
    State.NEEDS_REVIEW: {State.APPROVED, State.DRAFT, State.KILLED},
    State.APPROVED: {State.SCHEDULED, State.PUBLISHED, State.FAILED, State.KILLED},
    State.SCHEDULED: {State.PUBLISHED, State.FAILED, State.KILLED, State.APPROVED},
    State.FAILED: {State.APPROVED, State.KILLED},
    State.PUBLISHED: set(),
    State.KILLED: set(),
}


def can_transition(from_state: State, to_state: State) -> bool:
    return to_state in LEGAL_TRANSITIONS.get(from_state, set())


class MediaAttachment(BaseModel):
    path: str
    alt: str | None = None

    def absolute(self, base: Path) -> Path:
        p = Path(self.path)
        return p if p.is_absolute() else (base / p).resolve()


class Draft(BaseModel):
    """A single draft loaded from a markdown file."""

    slug: str
    body: str
    created: datetime | None = None
    status: State = State.DRAFT
    publish_at: datetime | None = None
    direct: bool = False
    thread: bool = False
    media: list[MediaAttachment] = Field(default_factory=list)
    in_reply_to: str | None = None
    tags: list[str] = Field(default_factory=list)

    # Where the file lives on disk. Not serialized back to frontmatter.
    source_path: Path | None = Field(default=None, exclude=True)

    # Raw frontmatter for round-tripping unknown fields.
    raw_frontmatter: dict[str, Any] = Field(default_factory=dict, exclude=True)

    def thread_segments(self) -> list[str]:
        """Split a thread body on a `\\n---\\n` separator. Single-tweet drafts return [body]."""
        if not self.thread:
            return [self.body.strip()]
        parts = [p.strip() for p in self.body.split("\n---\n")]
        return [p for p in parts if p]

    def is_due(self, now: datetime) -> bool:
        if self.publish_at is None:
            return self.status == State.APPROVED
        return self.publish_at <= now and self.status in (State.APPROVED, State.SCHEDULED)


class PublishResult(BaseModel):
    slug: str
    posted: bool
    dry_run: bool
    post_id: str | None = None
    url: str | None = None
    thread_post_ids: list[str] = Field(default_factory=list)
    error: str | None = None
