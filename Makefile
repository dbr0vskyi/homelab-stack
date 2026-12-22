# One command for the code checks (dev-checks.spec.md, DEV-B1) and one for the
# firmware (DEV-B10). CI runs `make check` and `make firmware-check`.

.PHONY: check lint format-check typecheck shell test firmware-check format fix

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

# Apart from `check`: it installs ESPHome, which is large.
firmware-check:
	bash scripts/firmware-check.sh

# Helpers that change files: not part of `check`.
format:
	uv run ruff format

fix:
	uv run ruff check --fix
	uv run ruff format
