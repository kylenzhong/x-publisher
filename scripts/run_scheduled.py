#!/usr/bin/env python3
"""Entrypoint for cron / GitHub Actions / Cowork scheduled task.

Usage:
  python scripts/run_scheduled.py              # dry-run
  python scripts/run_scheduled.py --live       # actually post
  XP_LIVE=1 python scripts/run_scheduled.py    # equivalent

Returns non-zero on any failure so the orchestrator can alert.
"""

from __future__ import annotations

import sys

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from x_publisher.scheduler import main  # noqa: E402


if __name__ == "__main__":
    live = "--live" in sys.argv
    sys.exit(main(live=live))
