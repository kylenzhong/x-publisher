"""`xp` CLI — typer-based."""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from .frontmatter import save_draft
from .models import Draft, State
from .scheduler import build_workflow, default_drafts_dir
from .webhook import serve as serve_app

# Load .env if present (no-op if dotenv missing).
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

app = typer.Typer(add_completion=False, help="x-publisher — managed X publishing pipeline.")
console = Console()


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:60] or "draft"


@app.command("new")
def cmd_new(text: str = typer.Argument(..., help="Initial body text (also seeds the slug)")):
    """Create a new draft from the template."""
    wf = build_workflow(actor="cli")
    today = datetime.utcnow().date().isoformat()
    slug = _slugify(text)
    filename = f"{today}-{slug}.md"
    target = wf.drafts_dir / filename
    if target.exists():
        console.print(f"[yellow]Already exists:[/] {target}")
        raise typer.Exit(1)

    draft = Draft(
        slug=slug,
        body=text + "\n",
        created=datetime.utcnow(),
        status=State.DRAFT,
    )
    draft.source_path = target
    save_draft(draft)
    wf.store.log_transition(slug, None, State.DRAFT, actor="cli", note="new")
    console.print(f"[green]Created[/] {target}")


@app.command("list")
def cmd_list(status: Optional[str] = typer.Option(None, help="Filter by status")):
    """List all drafts with their state."""
    wf = build_workflow(actor="cli")
    state = State(status) if status else None
    drafts = wf.list(state)
    if not drafts:
        console.print("[dim]No drafts.[/]")
        return
    t = Table(show_header=True, header_style="bold")
    t.add_column("slug")
    t.add_column("status")
    t.add_column("publish_at")
    t.add_column("thread")
    for d in drafts:
        t.add_row(
            d.slug,
            d.status.value,
            d.publish_at.isoformat() if d.publish_at else "-",
            "yes" if d.thread else "no",
        )
    console.print(t)


@app.command("review")
def cmd_review(slug: str):
    """Print one draft + state log."""
    wf = build_workflow(actor="cli")
    d = wf.get(slug)
    console.rule(f"[bold]{d.slug}[/]  ({d.status.value})")
    console.print(d.body)
    console.rule("[dim]state log[/]")
    for t in wf.store.transitions_for(slug):
        console.print(
            f"  {t['ts']}  {t['from_state'] or '∅'} → {t['to_state']}  ({t['actor']}) {t['note'] or ''}"
        )


@app.command("submit")
def cmd_submit(slug: str):
    """Mark a draft as needs-review."""
    wf = build_workflow(actor="cli")
    d = wf.submit(slug)
    console.print(f"{slug}: → [cyan]{d.status.value}[/]")


@app.command("approve")
def cmd_approve(slug: str):
    """Approve a draft so it can be published."""
    wf = build_workflow(actor="cli")
    d = wf.approve(slug)
    console.print(f"{slug}: → [green]{d.status.value}[/]")


@app.command("kill")
def cmd_kill(slug: str):
    """Mark a draft as killed (it won't be picked up by the scheduler)."""
    wf = build_workflow(actor="cli")
    d = wf.kill(slug)
    console.print(f"{slug}: → [red]{d.status.value}[/]")


@app.command("retry")
def cmd_retry(slug: str):
    """Re-queue a failed draft."""
    wf = build_workflow(actor="cli")
    d = wf.retry(slug)
    console.print(f"{slug}: → [green]{d.status.value}[/]")


@app.command("publish")
def cmd_publish(
    slug: str,
    live: bool = typer.Option(False, "--live", help="Actually post to X (default: dry-run)"),
):
    """Publish a single draft."""
    wf = build_workflow(actor="cli", live=live)
    r = wf.publish(slug, live=live)
    tag = "DRY-RUN" if r.dry_run else "LIVE"
    if r.posted:
        console.print(f"[green][{tag}] posted[/] {slug} → {r.url}")
        if r.thread_post_ids and len(r.thread_post_ids) > 1:
            console.print(f"  thread of {len(r.thread_post_ids)} posts")
    else:
        console.print(f"[red][{tag}] FAILED[/] {slug}: {r.error}")
        raise typer.Exit(1)


@app.command("run-scheduled")
def cmd_run_scheduled(
    live: bool = typer.Option(False, "--live", help="Actually post to X (default: dry-run)"),
    from_: str = typer.Option(
        None,
        "--from",
        help="Source: 'local' (default) or 'entrepreneurial-os' to pull from XP_OS_REPO/projects/x-publisher/queue/",
    ),
):
    """Publish every approved+due draft."""
    if from_ == "entrepreneurial-os":
        from .triggers.entrepreneurial_os import sync_from_os

        synced = sync_from_os(default_drafts_dir())
        if synced:
            console.print(f"[dim]Synced {synced} draft(s) from entrepreneurial-os queue.[/]")

    wf = build_workflow(actor="cli", live=live)
    results = wf.run_scheduled(live=live)
    if not results:
        console.print("[dim]Nothing due.[/]")
        return
    bad = 0
    for r in results:
        tag = "DRY-RUN" if r.dry_run else "LIVE"
        if r.posted:
            console.print(f"[green][{tag}] posted[/] {r.slug} → {r.url}")
        else:
            console.print(f"[red][{tag}] FAILED[/] {r.slug}: {r.error}")
            bad += 1

    if from_ == "entrepreneurial-os":
        from .triggers.entrepreneurial_os import write_log

        write_log(results)

    if bad:
        raise typer.Exit(1)


@app.command("serve")
def cmd_serve(
    host: str = "0.0.0.0",
    port: int = typer.Option(None, help="Port (default $XP_PORT or 8765)"),
):
    """Start the FastAPI webhook."""
    serve_app(host=host, port=port)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
