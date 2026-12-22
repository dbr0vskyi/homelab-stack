# One command for every check (dev-checks.spec.md, DEV-B1).
# CI runs `make check` too, so a green `make check` here means a green CI.

.PHONY: check lint format-check typecheck shell test format fix

check: lint format-check typecheck shell test

lint:
	uv run ruff check

format-check:
	uv run ruff format --check

typecheck:
	uv run mypy

shell:
	bash scripts/check-shell-syntax.sh

test:
	uv run pytest

# Helpers that change files: not part of `check`.
format:
	uv run ruff format

fix:
	uv run ruff check --fix
	uv run ruff format
