# Notes for future Claude sessions

This is a sibling repo of `entrepreneurial-os/` (per the multi-repo rule in `~/Documents/Claude/Projects/CLAUDE.md` if present). Read this before doing work here.

## What this is

Python skeleton for a managed X (Twitter) publishing pipeline. Triggered by:
- the `xp` CLI
- the FastAPI webhook (`xp serve`)
- `python scripts/run_scheduled.py` from cron / GitHub Actions / Cowork scheduled task
- the entrepreneurial-os adapter (`src/x_publisher/triggers/entrepreneurial_os.py`)

## Layout

- `src/x_publisher/` — the package
- `drafts/` — markdown-with-frontmatter drafts (the actual content queue)
- `scripts/` — entrypoints for cron / Actions / Cowork
- `tests/` — pytest, no live network
- `.github/workflows/scheduled-publish.yml` — example GitHub Actions cron

## Conventions (match entrepreneurial-os)

- Every draft has YAML frontmatter (`status`, `publish_at`, `media`, `thread`, `slug`, `created`)
- Filenames kebab-case, dated files prefixed `YYYY-MM-DD-`
- Status: `draft | needs-review | approved | scheduled | published | failed | killed`
- Style: terse, no-fluff, no emoji unless useful

## Build / dev / ship

```bash
make install     # venv + editable install
make test        # pytest
make lint        # ruff
make ship        # commit + push (no auto-deploy unless you wire one up)
make serve       # start the FastAPI webhook on :8765
```

## Dry-run vs live

Nothing posts to X unless `--live` is passed (or `XP_LIVE=1`). All tests assume dry-run; the X client's `_post` is the only function that actually hits the API.

## What's done vs. what's pending

- ✅ Skeleton: CLI, store, workflow, x_client, scheduler, webhook, OS trigger adapter, drafts/_TEMPLATE.md, tests
- ⏳ Real X API auth flow (currently expects the four `X_*` env vars; OAuth helper not written)
- ⏳ Web UI / hosted tier (intentionally absent — that's the paid version)
- ⏳ Wire the entrepreneurial-os adapter into the OS's automation runner
- ⏳ GitHub Actions cron is a template — fill in secrets at setup time

## Style

Match Kyle's voice from entrepreneurial-os: terse, no-fluff, technical, no emoji except where genuinely useful.
