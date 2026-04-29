from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tests.conftest import make_draft
from x_publisher.models import State
from x_publisher.workflow import IllegalTransition


def test_submit_then_approve(wf, tmp_drafts):
    make_draft(tmp_drafts, slug="post-1")
    d = wf.submit("post-1")
    assert d.status == State.NEEDS_REVIEW
    d = wf.approve("post-1")
    assert d.status == State.APPROVED


def test_approve_from_draft_routes_through_review(wf, tmp_drafts):
    make_draft(tmp_drafts, slug="post-2")
    d = wf.approve("post-2")
    assert d.status == State.APPROVED
    # State log should show two transitions: draft->needs-review, needs-review->approved.
    log = wf.store.transitions_for("post-2")
    states = [(t["from_state"], t["to_state"]) for t in log]
    assert ("draft", "needs-review") in states
    assert ("needs-review", "approved") in states


def test_direct_skips_review(wf, tmp_drafts):
    make_draft(tmp_drafts, slug="quickfire", direct=True)
    r = wf.publish("quickfire", live=False)
    assert r.posted, r.error
    assert r.dry_run
    d = wf.get("quickfire")
    assert d.status == State.PUBLISHED


def test_publish_requires_approval(wf, tmp_drafts):
    make_draft(tmp_drafts, slug="not-yet")
    with pytest.raises(IllegalTransition):
        wf.publish("not-yet", live=False)


def test_publish_dry_run(wf, tmp_drafts):
    make_draft(tmp_drafts, slug="hi", status=State.APPROVED)
    r = wf.publish("hi", live=False)
    assert r.posted
    assert r.dry_run
    assert r.url and r.url.startswith("https://x.com/")
    assert wf.get("hi").status == State.PUBLISHED


def test_thread_publishes_each_segment(wf, tmp_drafts):
    body = "first tweet\n\n---\n\nsecond tweet\n\n---\n\nthird tweet"
    make_draft(tmp_drafts, slug="thr", body=body, status=State.APPROVED, thread=True)
    r = wf.publish("thr", live=False)
    assert r.posted
    assert len(r.thread_post_ids) == 3


def test_run_scheduled_picks_due(wf, tmp_drafts):
    now = datetime(2026, 4, 28, 12, 0, 0)
    make_draft(tmp_drafts, slug="due", status=State.APPROVED, publish_at=now - timedelta(minutes=1))
    make_draft(
        tmp_drafts, slug="future", status=State.APPROVED, publish_at=now + timedelta(hours=1)
    )
    make_draft(tmp_drafts, slug="not-approved")  # status DRAFT, ignored
    results = wf.run_scheduled(live=False, now=now)
    slugs = {r.slug for r in results}
    assert slugs == {"due"}
    assert wf.get("due").status == State.PUBLISHED
    assert wf.get("future").status == State.APPROVED


def test_kill_blocks_scheduling(wf, tmp_drafts):
    make_draft(tmp_drafts, slug="rip", status=State.APPROVED)
    wf.kill("rip")
    results = wf.run_scheduled(live=False)
    assert results == []
    assert wf.get("rip").status == State.KILLED


def test_failed_can_retry(wf, tmp_drafts, monkeypatch):
    make_draft(tmp_drafts, slug="boom", status=State.APPROVED)

    # Force the dry-run XClient to error.
    def boom(*args, **kwargs):
        raise RuntimeError("simulated network blip")

    monkeypatch.setattr(wf.x, "post", boom)

    r = wf.publish("boom", live=False)
    assert not r.posted
    assert wf.get("boom").status == State.FAILED

    # Restore happy path and retry.
    monkeypatch.undo()
    d = wf.retry("boom")
    assert d.status == State.APPROVED
    r2 = wf.publish("boom", live=False)
    assert r2.posted
    assert wf.get("boom").status == State.PUBLISHED
