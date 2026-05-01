"""State machine + publish orchestration.

Single entry point per state transition:
  submit, approve, kill, retry, publish.

Publishing is the only one that hits the X API.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from .frontmatter import list_drafts, load_draft, save_draft
from .models import Draft, PublishResult, State, can_transition
from .store import Store
from .x_client import XClient


class WorkflowError(Exception):
    pass


class IllegalTransition(WorkflowError):
    pass


class Workflow:
    def __init__(
        self,
        drafts_dir: Path,
        store: Store,
        x_client: XClient | None = None,
        actor: str = "cli",
    ):
        self.drafts_dir = drafts_dir
        self.store = store
        self.x = x_client or XClient(dry_run=True)
        self.actor = actor

    # ── helpers ────────────────────────────────────────────────────────────

    def _path_for(self, slug: str) -> Path:
        # Find by slug — accept either a bare slug or a date-prefixed filename.
        for p in self.drafts_dir.glob("*.md"):
            if p.stem == slug or p.stem.endswith(f"-{slug}"):
                return p
        raise WorkflowError(f"No draft found for slug: {slug}")

    def get(self, slug: str) -> Draft:
        return load_draft(self._path_for(slug))

    def list(self, status: State | None = None) -> list[Draft]:
        all_drafts = list_drafts(self.drafts_dir)
        if status is None:
            return all_drafts
        return [d for d in all_drafts if d.status == status]

    def _transition(self, draft: Draft, to_state: State, note: str | None = None) -> Draft:
        if not can_transition(draft.status, to_state):
            raise IllegalTransition(f"{draft.slug}: {draft.status.value} -> {to_state.value}")
        from_state = draft.status
        draft.status = to_state
        save_draft(draft)
        self.store.log_transition(draft.slug, from_state, to_state, actor=self.actor, note=note)
        return draft

    # ── transitions ────────────────────────────────────────────────────────

    def submit(self, slug: str) -> Draft:
        return self._transition(self.get(slug), State.NEEDS_REVIEW)

    def approve(self, slug: str) -> Draft:
        d = self.get(slug)
        # Allow approve from draft directly if direct=true.
        if d.status == State.DRAFT and not d.direct:
            d = self._transition(d, State.NEEDS_REVIEW)
        return self._transition(d, State.APPROVED)

    def kill(self, slug: str) -> Draft:
        return self._transition(self.get(slug), State.KILLED)

    def retry(self, slug: str) -> Draft:
        d = self.get(slug)
        if d.status != State.FAILED:
            raise IllegalTransition(f"{slug}: only failed drafts can be retried (was {d.status})")
        return self._transition(d, State.APPROVED, note="retry")

    # ── publishing ─────────────────────────────────────────────────────────

    def publish(self, slug: str, live: bool | None = None) -> PublishResult:
        draft = self.get(slug)

        # Effective dry-run flag: explicit > env > XClient default.
        if live is None:
            live = os.getenv("XP_LIVE") == "1"
        self.x.dry_run = not live

        if draft.status not in (State.APPROVED, State.SCHEDULED):
            # If direct mode, allow from DRAFT too.
            if not (draft.direct and draft.status == State.DRAFT):
                raise IllegalTransition(
                    f"{slug}: must be approved before publishing (was {draft.status.value})"
                )

        try:
            base = draft.source_path.parent if draft.source_path else self.drafts_dir
            segments = draft.thread_segments()

            # Media is per-thread by default; for v1 we attach all media to the first tweet.
            media_ids: list[str] = []
            for m in draft.media:
                media_ids.append(self.x.upload_media(m.absolute(base), m.alt))

            post_ids: list[str] = []
            in_reply_to = draft.in_reply_to
            for i, seg in enumerate(segments):
                this_media = media_ids if i == 0 else None
                pid, url = self.x.post(seg, media_ids=this_media, in_reply_to=in_reply_to)
                post_ids.append(pid)
                in_reply_to = pid  # chain replies for threads
                if i == 0:
                    root_url = url

            self._transition(draft, State.PUBLISHED)
            self.store.record_post(
                slug=draft.slug,
                post_id=post_ids[0],
                url=root_url,
                is_thread=draft.thread,
                reply_count=max(0, len(post_ids) - 1),
            )
            return PublishResult(
                slug=draft.slug,
                posted=True,
                dry_run=not live,
                post_id=post_ids[0],
                url=root_url,
                thread_post_ids=post_ids,
            )
        except Exception as e:
            self._transition(draft, State.FAILED, note=str(e))
            self.store.log_error(draft.slug, str(e))
            return PublishResult(slug=draft.slug, posted=False, dry_run=not live, error=str(e))

    def run_scheduled(self, live: bool | None = None, now: datetime | None = None) -> list[PublishResult]:
        """Publish every draft that's approved/scheduled and due."""
        now = now or datetime.utcnow()
        results: list[PublishResult] = []
        for d in self.list():
            if d.status not in (State.APPROVED, State.SCHEDULED):
                continue
            if d.publish_at is not None and d.publish_at > now:
                continue
            results.append(self.publish(d.slug, live=live))
        return results
