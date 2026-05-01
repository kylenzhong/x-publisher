"""Adapter for the entrepreneurial-os repo.

Two-way bridge:
  sync_from_os(drafts_dir) -> int
    Copy any new .md from <OS>/projects/x-publisher/queue/ into drafts/.
  write_log(results)
    Append a daily summary to <OS>/projects/x-publisher/log/YYYY-MM-DD.md.

OS repo location is read from $XP_OS_REPO. If unset, both functions are no-ops.
"""

from __future__ import annotations

import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Iterable


def os_repo_path() -> Path | None:
    p = os.getenv("XP_OS_REPO")
    return Path(p).expanduser().resolve() if p else None


def queue_dir() -> Path | None:
    repo = os_repo_path()
    return (repo / "projects" / "x-publisher" / "queue") if repo else None


def log_dir() -> Path | None:
    repo = os_repo_path()
    return (repo / "projects" / "x-publisher" / "log") if repo else None


def sync_from_os(drafts_dir: Path) -> int:
    """Copy queued drafts from the OS into local drafts/. Returns count copied."""
    src = queue_dir()
    if src is None or not src.exists():
        return 0
    drafts_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in src.glob("*.md"):
        target = drafts_dir / p.name
        if target.exists():
            continue
        shutil.copy2(p, target)
        n += 1
    return n


def write_log(results: Iterable) -> None:
    dst = log_dir()
    if dst is None:
        return
    dst.mkdir(parents=True, exist_ok=True)
    today = datetime.utcnow().date().isoformat()
    target = dst / f"{today}.md"
    lines = [f"\n## Run at {datetime.utcnow().isoformat(timespec='seconds')}Z\n"]
    for r in results:
        tag = "DRY-RUN" if r.dry_run else "LIVE"
        if r.posted:
            lines.append(f"- [{tag}] {r.slug} → {r.url}")
        else:
            lines.append(f"- [{tag}] **FAILED** {r.slug}: {r.error}")
    if not target.exists():
        target.write_text(f"---\nday: {today}\nsource: x-publisher\n---\n", encoding="utf-8")
    with target.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
