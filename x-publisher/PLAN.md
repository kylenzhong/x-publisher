# x-publisher — Architecture Plan

A managed publishing pipeline for X (Twitter). Drafts as markdown, a review/approve gate, scheduled posting, threads, media. Triggered from CLI, HTTP webhook, scheduled task, or the `entrepreneurial-os` adapter.

---

## 1. Vision

One tool, three jobs:

1. **Capture and stage content** in the same markdown-as-source-of-truth shape as the entrepreneurial-os, so any draft is grep-able, diff-able, version-controlled.
2. **Gate publishing through a review/approve workflow** — nothing goes live without explicit approval (unless explicitly bypassed for direct scheduled mode).
3. **Be triggerable from anywhere** — CLI, HTTP, cron, GitHub Actions, Cowork scheduled task, or the entrepreneurial-os runner.

The OSS skeleton in this repo is single-account and runs locally. The hosted/paid version layers a web UI, multi-account, AI-assisted drafting, audit log, and analytics on top of the same core.

---

## 2. System Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  drafts/  (YAML frontmatter + markdown body)                 │
│    one .md per post or thread                                │
│    status: draft | needs-review | approved | scheduled |     │
│            published | failed | killed                       │
└────────────────────┬─────────────────────────────────────────┘
                     │ read by
                     ▼
┌──────────────────────────────────────────────────────────────┐
│  workflow.py  (state machine)                                │
│    enforces: draft -> needs-review -> approved -> published  │
│    direct mode bypasses needs-review/approved if configured  │
└────────────────────┬─────────────────────────────────────────┘
                     │ calls
                     ▼
┌──────────────────────────────────────────────────────────────┐
│  x_client.py  (X API wrapper, tweepy)                        │
│    - upload_media(path) -> media_id                          │
│    - post(text, media_ids, in_reply_to) -> post_id           │
│    - dry_run honored everywhere; --live opts in              │
└────────────────────┬─────────────────────────────────────────┘
                     │ records
                     ▼
┌──────────────────────────────────────────────────────────────┐
│  store.py  (SQLite at .xp/state.db)                          │
│    - state transitions, post IDs, errors, retry counts       │
│    - feeds the CLI's `xp list` and webhook's status endpoint │
└──────────────────────────────────────────────────────────────┘

Triggers (any of these can drive the pipeline):
   xp CLI  ─────┐
   webhook ─────┼──>  workflow.publish(slug)
   scheduler ───┤
   OS adapter ──┘
```

Why markdown + git: every draft is a file. You can grep the queue, diff a revision, blame who changed what, revert a bad post (well — at least its source). Same substrate as entrepreneurial-os.

---

## 3. Directory Structure

```
x-publisher/
├── README.md
├── CLAUDE.md
├── PLAN.md
├── SETUP.md
├── LICENSE                    # MIT
├── Makefile
├── setup.sh                   # one-time: gh repo create + push
├── .env.example
├── .gitignore
├── pyproject.toml
│
├── src/x_publisher/
│   ├── __init__.py
│   ├── cli.py                 # `xp` command (typer)
│   ├── models.py              # Draft, Thread, MediaAttachment
│   ├── store.py               # SQLite state log
│   ├── workflow.py            # state machine + publish orchestration
│   ├── x_client.py            # tweepy wrapper
│   ├── scheduler.py           # picks up due+approved, posts them
│   ├── webhook.py             # FastAPI app
│   ├── frontmatter.py         # parse markdown-with-frontmatter
│   └── triggers/
│       ├── __init__.py
│       └── entrepreneurial_os.py
│
├── drafts/
│   ├── _TEMPLATE.md           # canonical frontmatter shape
│   └── .gitkeep
│
├── scripts/
│   └── run_scheduled.py       # cron / Actions / Cowork entrypoint
│
├── .github/workflows/
│   └── scheduled-publish.yml  # GitHub Actions cron template
│
├── tests/
│   ├── test_workflow.py
│   ├── test_store.py
│   └── test_frontmatter.py
│
└── .xp/                       # gitignored runtime state
    └── state.db
```

---

## 4. Draft schema

```yaml
---
slug: 2026-04-28-shipping-x-publisher
created: 2026-04-28
status: draft              # draft | needs-review | approved | scheduled | published | failed | killed
publish_at: null           # ISO8601 — required if you want the scheduler to pick it up
direct: false              # if true, bypass needs-review (still requires --live)
thread: false              # if true, body sections separated by `\n---\n` become a thread
media:                     # optional
  - path: ./media/banner.png
    alt: "Banner showing the x-publisher logo"
in_reply_to: null          # optional X post URL or ID — treats this draft as a reply
tags: [launch]
---

# Shipping x-publisher today

Single-tweet body lives here. For threads, set `thread: true` and split with `---`:

---

This becomes the second tweet in the thread.

---

This is the third.
```

A draft that fails posting flips to `status: failed` and the error is appended in a `# Errors` section at the bottom of the file. The store also keeps a structured copy.

---

## 5. State machine

```
                  approve()
draft ──> needs-review ───────> approved ──┐
  │                                        │
  │ direct=true                            │ publish_at <= now
  ├────────────────────────────────────────┤
  │                                        ▼
  │                                    scheduled
  │                                        │
  │                                        ▼
  └──────────────────────────────────> published
                                            │
                                            │ on error
                                            ▼
                                         failed (retryable)
```

- `draft` → `needs-review`: `xp submit <slug>` (or auto, if you save with `status: needs-review`)
- `needs-review` → `approved`: `xp approve <slug>`
- `approved` → `published`: `xp publish <slug> --live` or scheduler when `publish_at <= now`
- `direct: true` skips needs-review and goes straight to publishable
- `failed` → `approved` again via `xp retry <slug>`

All transitions logged in `.xp/state.db` for audit.

---

## 6. Trigger surfaces

### CLI (`xp`)

Typer-based. Subcommands:

| Command | What |
|---|---|
| `xp new "<text>"` | Scaffold a draft from `_TEMPLATE.md` |
| `xp list [--status STATE]` | Show all drafts with state |
| `xp review <slug>` | Print one draft + state log |
| `xp submit <slug>` | draft → needs-review |
| `xp approve <slug>` | needs-review → approved |
| `xp publish <slug> [--live]` | post now |
| `xp run-scheduled [--live]` | post every approved+due draft |
| `xp retry <slug>` | failed → approved (re-queues) |
| `xp kill <slug>` | mark killed (won't be picked up) |
| `xp serve [--port 8765]` | run the FastAPI webhook |

### HTTP webhook (FastAPI)

| Route | What |
|---|---|
| `POST /trigger/publish` `{ "slug": "..." }` | publish one draft |
| `POST /trigger/run-scheduled` | run the scheduled batch |
| `POST /drafts` `{ frontmatter, body }` | create draft from JSON |
| `GET /drafts` | list with state |
| `GET /drafts/{slug}` | one draft + state log |
| `POST /drafts/{slug}/approve` | approve |
| `GET /healthz` | health |

The webhook is optional — most users will trigger via CLI or scheduler. It exists so the OS (or any orchestrator) can fire publishes without shelling out.

### Scheduled (`scripts/run_scheduled.py`)

Single entrypoint for cron / GitHub Actions / Cowork scheduled task. Reads `drafts/`, runs `xp run-scheduled --live`, exits non-zero on any failure (so the orchestrator can alert).

### Entrepreneurial-OS adapter

`src/x_publisher/triggers/entrepreneurial_os.py` knows how to:
- read drafts from `<os-repo>/projects/x-publisher/queue/*.md`
- copy them into `drafts/`, preserving frontmatter
- publish them
- write a summary back to `<os-repo>/projects/x-publisher/log/YYYY-MM-DD.md`

This makes the OS the source of truth and x-publisher pure execution. Configurable via `XP_OS_REPO` env var.

---

## 7. Storage

Two stores:

- **drafts/** — markdown files, the human-editable queue
- **.xp/state.db** — SQLite, the audit log + machine state

Schema (SQLite):

```sql
CREATE TABLE state_transitions (
  id INTEGER PRIMARY KEY,
  slug TEXT NOT NULL,
  from_state TEXT,
  to_state TEXT NOT NULL,
  ts TEXT NOT NULL,
  actor TEXT,                   -- "cli" | "webhook" | "scheduler" | "os-adapter"
  note TEXT
);

CREATE TABLE posts (
  slug TEXT PRIMARY KEY,
  post_id TEXT,                 -- X post ID (for threads, the root)
  url TEXT,
  posted_at TEXT,
  is_thread INTEGER,
  reply_count INTEGER
);

CREATE TABLE errors (
  id INTEGER PRIMARY KEY,
  slug TEXT NOT NULL,
  ts TEXT NOT NULL,
  error TEXT
);
```

---

## 8. X API access

Uses tweepy + X API v2. Required env vars (see `.env.example`):

```
X_API_KEY=
X_API_SECRET=
X_ACCESS_TOKEN=
X_ACCESS_TOKEN_SECRET=
X_BEARER_TOKEN=          # optional — used for read endpoints if added
```

Free-tier quota (as of 2026): 1,500 posts/month, sufficient for most personal use. Bring-your-own-key — x-publisher doesn't proxy through any service. Hosted version handles this differently (managed app + per-user OAuth).

---

## 9. Build phases

### MVP (this commit)

- Skeleton with all the files above, dry-run-by-default
- CLI works end-to-end on dry-run
- Tests pass (no live network)
- `entrepreneurial-os` integration: project README + queue dir convention

### v0.2

- Real OAuth helper (`xp auth`) instead of expecting the four env vars
- `xp watch` mode: re-run scheduler every N seconds
- Better error messages on rate-limit / auth failure

### v0.3

- Variant generation: `xp variants <slug>` — produce N rephrasings via Claude API
- Optimal-time hint: read your post analytics, recommend `publish_at`
- Per-account state files (multi-account)

### v1.0 (hosted tier)

- Web UI for the review queue and scheduling calendar
- Multi-tenant
- Stripe-gated
- Audit log + role-based approvals
- Managed scheduling (no cron)

---

## 10. Risks & tradeoffs

- **X API rate limits**: free tier is 1,500/mo and stricter on read. Hosted tier needs paid app credentials.
- **Bring-your-own-keys is a real friction**: until OAuth helper lands, users must register an X dev app. Document clearly.
- **Markdown drafts mean editing in any editor**: great for power users, less great for non-technical teammates. The hosted UI solves this.
- **No retry queue in v1**: failed posts flip to `failed` state and require explicit `xp retry`. Auto-retry with backoff is v0.2.
- **Threads + media interaction**: media on threads is per-tweet. Frontmatter `media` accepts a per-segment list when `thread: true` (see template).

---

## Summary

OSS Python skeleton for X publishing with a real review/approve gate, scheduled posting, threads, and media. Triggerable from CLI, HTTP, cron, or the entrepreneurial-os adapter. Hosted tier on the roadmap. Sibling repo to entrepreneurial-os; matches its conventions.
