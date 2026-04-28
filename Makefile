.PHONY: help install dev test lint format build serve ship status setup clean

VENV := .venv
PY   := $(VENV)/bin/python
PIP  := $(VENV)/bin/pip
XP   := $(VENV)/bin/xp

help:
	@echo "x-publisher — common tasks"
	@echo ""
	@echo "  make setup       One-time: create GitHub repo and push"
	@echo "  make install     Create venv and install package (editable)"
	@echo "  make test        Run pytest"
	@echo "  make lint        Run ruff"
	@echo "  make format      Run ruff format"
	@echo "  make serve       Start the FastAPI webhook on :8765"
	@echo "  make scheduled   Run the scheduled-publish batch (dry-run; pass LIVE=1 to post)"
	@echo "  make ship        Commit any changes and push to GitHub"
	@echo "  make status      Show dirty files + last commit"
	@echo "  make clean       Remove venv and runtime state"

setup:
	bash setup.sh

$(VENV):
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip

install: $(VENV)
	$(PIP) install -e ".[dev]"

test: install
	$(VENV)/bin/pytest -q

lint: install
	$(VENV)/bin/ruff check src tests

format: install
	$(VENV)/bin/ruff format src tests

serve: install
	$(XP) serve

scheduled: install
	@if [ "$(LIVE)" = "1" ]; then \
		$(XP) run-scheduled --live; \
	else \
		$(XP) run-scheduled; \
	fi

ship:
	@if [ -z "$$(git status --porcelain)" ]; then \
		echo "Nothing to commit."; \
	else \
		git add -A && \
		git commit -m "$$(date +%Y-%m-%d): ship update" && \
		git push; \
	fi

status:
	@echo "── Dirty files ──"
	@git status --short || true
	@echo ""
	@echo "── Last commit ──"
	@git log --oneline -1 || true

clean:
	rm -rf $(VENV) .xp __pycache__ .pytest_cache .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
