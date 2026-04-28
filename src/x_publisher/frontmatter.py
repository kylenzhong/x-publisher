"""Read and write markdown-with-YAML-frontmatter draft files."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

import frontmatter as fm  # python-frontmatter

from .models import Draft, MediaAttachment, State


def _coerce_dt(v: Any) -> datetime | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    if isinstance(v, str):
        # Tolerate trailing 'Z'.
        s = v.replace("Z", "+00:00")
        return datetime.fromisoformat(s)
    raise ValueError(f"unparseable datetime: {v!r}")


def _coerce_media(v: Any) -> list[MediaAttachment]:
    if not v:
        return []
    out = []
    for item in v:
        if isinstance(item, str):
            out.append(MediaAttachment(path=item))
        elif isinstance(item, dict):
            out.append(MediaAttachment(**item))
        else:
            raise ValueError(f"unparseable media entry: {item!r}")
    return out


def load_draft(path: Path) -> Draft:
    post = fm.load(path)
    meta = dict(post.metadata)
    return Draft(
        slug=meta.get("slug") or path.stem,
        body=post.content,
        created=_coerce_dt(meta.get("created")),
        status=State(meta.get("status", "draft")),
        publish_at=_coerce_dt(meta.get("publish_at")),
        direct=bool(meta.get("direct", False)),
        thread=bool(meta.get("thread", False)),
        media=_coerce_media(meta.get("media")),
        in_reply_to=meta.get("in_reply_to"),
        tags=list(meta.get("tags") or []),
        source_path=path,
        raw_frontmatter=meta,
    )


def save_draft(draft: Draft, path: Path | None = None) -> Path:
    target = path or draft.source_path
    if target is None:
        raise ValueError("save_draft needs an explicit path or draft.source_path")

    meta = dict(draft.raw_frontmatter)
    meta["slug"] = draft.slug
    meta["status"] = draft.status.value
    if draft.created is not None:
        meta["created"] = draft.created.date().isoformat()
    meta["publish_at"] = draft.publish_at.isoformat() if draft.publish_at else None
    meta["direct"] = draft.direct
    meta["thread"] = draft.thread
    meta["media"] = [m.model_dump(exclude_none=True) for m in draft.media] or None
    meta["in_reply_to"] = draft.in_reply_to
    meta["tags"] = draft.tags or None

    # Drop None-valued optional keys to keep frontmatter tidy.
    meta = {k: v for k, v in meta.items() if v is not None or k == "publish_at"}

    post = fm.Post(draft.body, **meta)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(fm.dumps(post) + "\n", encoding="utf-8")
    return target


def list_drafts(drafts_dir: Path) -> list[Draft]:
    if not drafts_dir.exists():
        return []
    out = []
    for p in sorted(drafts_dir.glob("*.md")):
        if p.name.startswith("_"):
            continue
        try:
            out.append(load_draft(p))
        except Exception as e:
            # Don't crash listing on one bad file.
            print(f"[warn] couldn't load {p.name}: {e}")
    return out
