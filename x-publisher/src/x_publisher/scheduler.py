"""The scheduled-publish entrypoint, importable from cron / Actions / Cowork."""

from __future__ import annotations

import os
from pathlib import Path

from .store import Store
from .workflow import Workflow
from .x_client import XClient


def default_drafts_dir() -> Path:
    return Path(os.getenv("XP_DRAFTS_DIR", "drafts")).resolve()


def default_state_path() -> Path:
    return Path(os.getenv("XP_STATE_DB", ".xp/state.db")).resolve()


def build_workflow(actor: str = "scheduler", live: bool | None = None) -> Workflow:
    if live is None:
        live = os.getenv("XP_LIVE") == "1"
    drafts = default_drafts_dir()
    store = Store(default_state_path())
    x = XClient(dry_run=not live)
    return Workflow(drafts_dir=drafts, store=store, x_client=x, actor=actor)


def main(live: bool | None = None) -> int:
    wf = build_workflow(live=live)
    results = wf.run_scheduled(live=live)
    if not results:
        print("[scheduler] nothing due.")
        return 0
    bad = 0
    for r in results:
        tag = "DRY-RUN" if r.dry_run else "LIVE"
        if r.posted:
            print(f"[{tag}] posted {r.slug} -> {r.url}")
        else:
            print(f"[{tag}] FAILED {r.slug}: {r.error}")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
