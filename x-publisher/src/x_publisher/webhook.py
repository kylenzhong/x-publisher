"""FastAPI webhook — trigger the pipeline from anywhere over HTTP."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .frontmatter import save_draft
from .models import Draft, State
from .scheduler import build_workflow

app = FastAPI(title="x-publisher", version="0.1.0")


class TriggerPublish(BaseModel):
    slug: str
    live: bool | None = None


class TriggerScheduled(BaseModel):
    live: bool | None = None


class CreateDraft(BaseModel):
    slug: str
    body: str
    publish_at: datetime | None = None
    direct: bool = False
    thread: bool = False
    tags: list[str] = []
    media: list[dict[str, Any]] = []
    in_reply_to: str | None = None


@app.get("/healthz")
def healthz():
    return {"ok": True, "live_default": os.getenv("XP_LIVE") == "1"}


@app.get("/drafts")
def list_drafts(status: str | None = None):
    wf = build_workflow(actor="webhook")
    state = State(status) if status else None
    return [
        {
            "slug": d.slug,
            "status": d.status.value,
            "publish_at": d.publish_at.isoformat() if d.publish_at else None,
            "thread": d.thread,
            "media": [m.model_dump() for m in d.media],
        }
        for d in wf.list(state)
    ]


@app.get("/drafts/{slug}")
def get_draft(slug: str):
    wf = build_workflow(actor="webhook")
    try:
        d = wf.get(slug)
    except Exception as e:
        raise HTTPException(404, str(e)) from e
    return {
        "slug": d.slug,
        "status": d.status.value,
        "body": d.body,
        "publish_at": d.publish_at.isoformat() if d.publish_at else None,
        "transitions": wf.store.transitions_for(slug),
        "post": wf.store.get_post(slug),
        "errors": wf.store.errors_for(slug),
    }


@app.post("/drafts")
def create_draft(body: CreateDraft):
    wf = build_workflow(actor="webhook")
    draft = Draft(
        slug=body.slug,
        body=body.body,
        created=datetime.utcnow(),
        publish_at=body.publish_at,
        direct=body.direct,
        thread=body.thread,
        tags=body.tags,
        media=body.media,  # type: ignore[arg-type]  pydantic coerces
        in_reply_to=body.in_reply_to,
    )
    target = wf.drafts_dir / f"{datetime.utcnow().date().isoformat()}-{body.slug}.md"
    draft.source_path = target
    save_draft(draft)
    wf.store.log_transition(body.slug, None, State.DRAFT, actor="webhook", note="created")
    return {"slug": body.slug, "path": str(target)}


@app.post("/drafts/{slug}/approve")
def approve(slug: str):
    wf = build_workflow(actor="webhook")
    d = wf.approve(slug)
    return {"slug": slug, "status": d.status.value}


@app.post("/drafts/{slug}/kill")
def kill(slug: str):
    wf = build_workflow(actor="webhook")
    d = wf.kill(slug)
    return {"slug": slug, "status": d.status.value}


@app.post("/trigger/publish")
def trigger_publish(req: TriggerPublish):
    wf = build_workflow(actor="webhook", live=req.live)
    r = wf.publish(req.slug, live=req.live)
    return r.model_dump()


@app.post("/trigger/run-scheduled")
def trigger_scheduled(req: TriggerScheduled):
    wf = build_workflow(actor="webhook", live=req.live)
    results = wf.run_scheduled(live=req.live)
    return {"count": len(results), "results": [r.model_dump() for r in results]}


def serve(host: str = "0.0.0.0", port: int | None = None) -> None:
    import uvicorn

    uvicorn.run(app, host=host, port=port or int(os.getenv("XP_PORT", "8765")))


if __name__ == "__main__":
    serve()
