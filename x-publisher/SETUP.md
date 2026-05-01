# Setup

The repo is scaffolded. To go live you need: a working Python install, X API credentials, and (optionally) a GitHub repo for backup + Actions cron.

## 1. Local install

```bash
cd ~/Documents/Claude/Projects/x-publisher
make install        # creates .venv and pip-installs in editable mode
cp .env.example .env
```

This puts the `xp` command on your PATH (inside the venv). Activate with `source .venv/bin/activate` or use `make` targets which activate it for you.

## 2. X API credentials

You need an X (Twitter) developer app. Free tier is fine for personal posting (1,500 posts/month).

1. Go to https://developer.x.com/en/portal/dashboard
2. Create a project + app (or use an existing one)
3. Under **User authentication settings**:
   - App permissions: **Read and write** (or **Read, write, and Direct messages** if you want DMs later)
   - Type of App: **Web App, Automated App or Bot**
   - Callback URL: `http://localhost:8765/oauth/callback` (placeholder for the future OAuth helper)
4. Generate **API Key, API Secret, Access Token, Access Token Secret** (all four required)
5. Paste them into `.env`:

```bash
X_API_KEY=...
X_API_SECRET=...
X_ACCESS_TOKEN=...
X_ACCESS_TOKEN_SECRET=...
```

## 3. Smoke test

```bash
xp new "Hello from x-publisher"      # creates drafts/<date>-hello-from-x-publisher.md
xp list                              # confirm it shows up
xp approve <slug>                    # mark approved
xp publish <slug>                    # dry-run by default — prints what WOULD happen
xp publish <slug> --live             # actually posts
```

If `--live` errors with auth/rate-limit, the four env vars are wrong or missing.

## 4. Optional: GitHub repo + Actions cron

```bash
bash setup.sh
```

This will:

- Verify `gh` is installed and authed (`brew install gh && gh auth login` if not)
- Create a public GitHub repo named `x-publisher` and push the initial commit
- Print next steps for enabling the GitHub Actions cron

Then add your X API credentials as repository secrets:

```bash
gh secret set X_API_KEY               --body "..."
gh secret set X_API_SECRET            --body "..."
gh secret set X_ACCESS_TOKEN          --body "..."
gh secret set X_ACCESS_TOKEN_SECRET   --body "..."
```

The workflow at `.github/workflows/scheduled-publish.yml` runs every 15 minutes and posts any drafts whose `publish_at` has passed. Edit the cron schedule to taste.

## 5. Optional: wire into entrepreneurial-os

```bash
# In the OS repo:
mkdir -p projects/x-publisher/queue projects/x-publisher/log
echo "XP_OS_REPO=$(cd ../entrepreneurial-os && pwd)" >> ../x-publisher/.env
```

Then drop drafts into `entrepreneurial-os/projects/x-publisher/queue/` and run:

```bash
cd ~/Documents/Claude/Projects/x-publisher
xp run-scheduled --live --from entrepreneurial-os
```

Every published post writes a summary back to `entrepreneurial-os/projects/x-publisher/log/YYYY-MM-DD.md`.

## Daily / weekly workflow

```bash
xp new "..."          # capture
xp submit <slug>      # mark needs-review
# edit the draft in your editor
xp approve <slug>     # mark approved (or set publish_at and let scheduler do it)
xp run-scheduled --live   # post anything due
```

Or commit to the OS, push, and let the GitHub Actions cron run.
