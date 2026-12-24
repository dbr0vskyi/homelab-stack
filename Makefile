# One command for the code checks (dev-checks.spec.md, DEV-B1) and one for the
# firmware (DEV-B10). CI runs `make check` and `make firmware-check`.

.PHONY: check lint format-check typecheck shell test firmware-check format fix hooks text-check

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

# The git hooks of this clone: secrets and personal details (DEV-B22). Run once.
hooks:
	bash scripts/install-hooks.sh

# Check a text for personal details before it is posted (DEV-B18): `FILE=body.md`,
# or standard input. Only a `FILE` given to make counts: one that the shell happens to
# export would be checked in place of the text. The recipe's shell takes the name from
# the environment, so that it is not read as shell code.
text-check:
	@uv run python -m homespeaker.personal_details text "$(if $(filter command line,$(origin FILE)),$$FILE)"

# Helpers that change files: not part of `check`.
format:
	uv run ruff format

fix:
	uv run ruff check --fix
	uv run ruff format
