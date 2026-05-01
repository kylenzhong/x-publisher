#!/usr/bin/env bash
# One-time: create the GitHub repo and push.
# Run from the x-publisher/ directory:
#   bash setup.sh

set -euo pipefail

REPO_NAME="x-publisher"
VISIBILITY="${VISIBILITY:-public}"   # set VISIBILITY=private to make it private

# ── Recover any stale git locks ────────────────────────────────────────────
rm -f .git/index.lock .git/HEAD.lock 2>/dev/null || true

# ── Init git if needed ─────────────────────────────────────────────────────
if [ ! -d .git ]; then
  echo "→ Initializing git…"
  git init -q
  git checkout -q -b main 2>/dev/null || git checkout -q main
fi

# ── Stage + commit anything pending ────────────────────────────────────────
if [ -n "$(git status --porcelain)" ]; then
  echo "→ Committing pending files…"
  git add -A
  git commit -q -m "Initial scaffold of x-publisher"
fi

# ── Pre-flight ─────────────────────────────────────────────────────────────
if ! command -v gh >/dev/null 2>&1; then
  echo "✗ GitHub CLI (gh) not installed. Install with: brew install gh"
  exit 1
fi

if ! gh auth status >/dev/null 2>&1; then
  echo "→ Logging into GitHub CLI…"
  gh auth login
fi

# ── Create + push GitHub repo ──────────────────────────────────────────────
if git remote get-url origin >/dev/null 2>&1; then
  echo "✓ git remote 'origin' already configured: $(git remote get-url origin)"
else
  echo "→ Creating $VISIBILITY GitHub repo and pushing…"
  gh repo create "$REPO_NAME" "--$VISIBILITY" --source=. --remote=origin --push
fi

echo
echo "──────────────────────────────────────────────────────────────────"
echo "✓ Setup complete."
echo
echo "Next: add X API credentials as repository secrets so the GH"
echo "Actions cron at .github/workflows/scheduled-publish.yml can post:"
echo "  gh secret set X_API_KEY             --body \"...\""
echo "  gh secret set X_API_SECRET          --body \"...\""
echo "  gh secret set X_ACCESS_TOKEN        --body \"...\""
echo "  gh secret set X_ACCESS_TOKEN_SECRET --body \"...\""
echo
echo "And locally:"
echo "  cp .env.example .env   # fill in the same four"
echo "  make install"
echo "  xp new \"hello\""
echo "──────────────────────────────────────────────────────────────────"
