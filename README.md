# x-publisher

Managed publishing pipeline for X (Twitter). Drafts as markdown, a review/approve gate, scheduled posting, threads, and media — all driven by a Python CLI, an HTTP webhook, or a scheduled task. Designed to be triggered from `entrepreneurial-os` (or any other orchestrator).

> **Status**: skeleton. Wire in your own X API credentials and you can post. Hosted/managed tier (queue UI, multi-account, analytics) is on the roadmap — see [Hosted](#hosted-managed-version).

---

## What it does

- **Draft**: markdown files with YAML frontmatter under `drafts/` — same convention as the rest of the entrepreneurial-os.
- **Review → approve**: `xp review` lists pending drafts; `xp approve <slug>` flips state. No post goes out without `status: approved` (unless you explicitly use direct mode).
- **Schedule**: `publish_at` in frontmatter; a scheduled runner posts everything due.
- **Threads**: split a draft on `---` to make a thread; replies chain automatically.
- **Media**: attach images/video — paths in frontmatter, uploaded then attached.
- **Triggers**: CLI, FastAPI webhook, or `python -m x_publisher.scheduler` from cron / GitHub Actions / Cowork scheduled task.
- **Dry-run by default**: nothing posts unless `--live` is passed (or `XP_LIVE=1`).

## Install

```bash
git clone https://github.com/kylenzhong/x-publisher.git
cd x-publisher
make install   # creates venv, installs package
cp .env.example .env  # fill in X API credentials
```

See [SETUP.md](SETUP.md) for X API setup steps.

## Quickstart

```bash
xp new "Shipping the v1 of x-publisher today"   # creates a draft
xp list                                          # show all drafts + state
xp review <slug>                                 # show one draft
xp approve <slug>                                # mark approved
xp publish <slug> --live                         # post immediately
xp run-scheduled --live                          # post every approved+due draft
xp serve                                         # start webhook on :8765
```

## Directory layout

```
drafts/                     # one .md per post or thread (frontmatter + body)
src/x_publisher/
  cli.py                    # `xp` command
  workflow.py               # state machine: draft -> review -> approved -> published
  store.py                  # SQLite log of state transitions + post IDs
  models.py                 # Draft, Thread, MediaAttachment dataclasses
  x_client.py               # X API wrapper (tweepy); honors dry-run
  scheduler.py              # picks up due+approved drafts and posts them
  webhook.py                # FastAPI app for trigger-from-anywhere
  triggers/
    entrepreneurial_os.py   # adapter — reads from a sibling OS repo
tests/                      # pytest, all unit-level, no live API calls
scripts/run_scheduled.py    # entrypoint for cron/Actions/Cowork
.github/workflows/scheduled-publish.yml  # GH Actions cron template
```

## How `entrepreneurial-os` triggers it

The OS sees `x-publisher` as a sibling repo (per the multi-repo rule) and triggers it three ways:

1. **CLI** — any OS automation can shell out to `xp publish <slug> --live`.
2. **Webhook** — `POST /trigger/publish` with a JSON body; useful if x-publisher runs as a service.
3. **Scheduled** — a Cowork scheduled task runs `python scripts/run_scheduled.py --live` on whatever cadence you want.

The OS adapter (`src/x_publisher/triggers/entrepreneurial_os.py`) can also pull drafts directly from the OS repo (`../entrepreneurial-os/projects/x-publisher/queue/`) so the OS becomes the source of truth and x-publisher is pure execution.

See [PLAN.md](PLAN.md) for the full architecture.

## Hosted / managed version

The OSS skeleton in this repo handles single-account publishing locally. The hosted version adds:

- multi-account / multi-team
- web UI for review queue, scheduling calendar, analytics
- thread-builder UI with media upload
- audit log + role-based approvals
- managed scheduling (no cron to maintain)
- AI-assisted draft writing + variant generation

**Interested?** Email `kyle@…` or open an issue tagged `hosted`. Pricing: TBD — early-access waitlist below.

→ **[Join the waitlist](https://github.com/kylenzhong/x-publisher/issues/new?title=Hosted+waitlist&labels=hosted)**

## License

MIT. See [LICENSE](LICENSE).

The hosted version is closed-source; the OSS skeleton stays MIT forever.
