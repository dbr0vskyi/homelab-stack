# CLAUDE.md

Guidance for Claude Code in this repository.

## What this is

Infrastructure for a Raspberry Pi 5 home server (Docker Compose, shell scripts) and `homespeaker`, the Python project of a home voice assistant. The owner is learning Python: explain choices, prefer the standard way, and keep code readable.

## Specs and decisions (temperspec)

Specs live in `docs/specs/` (start at `overview.spec.md`), decision records in `docs/adr/`, plans in `docs/plans/`, task notes in `docs/tasks/`. Each document follows its rule in `.claude/rules/temperspec/`; templates are in `docs/templates/`. Truth ranking: acceptance criteria, then specs and decision records, then plans, then code. Write or change the spec before the code, and a code change that makes a document false updates that document in the same pull request. Tests carry the criterion id they prove (`# CFG-AC1`).

## Commands

```bash
uv sync                      # install
make check                   # ruff, ruff format --check, mypy, shell syntax, pytest; CI runs it
make firmware-check          # validates the speaker's firmware configuration; CI runs it too
make fix                     # apply ruff fixes and formatting
make hooks                   # once per clone: git hooks for secrets and personal details
make text-check FILE=body.md # check a text for personal details, or standard input
uv run pytest tests/test_settings.py -k defaults
uv run homespeaker config
uv run pre-commit run --all-files
```

## Rules

- **Public repository.** Never commit a secret, a real `.env`, personal data, real names, addresses, calendar or email content, or anything that hints at a location. The same holds for commit messages, branch names and pull requests. Test data is fake. gitleaks runs before every commit and in CI.
- Never push to `main`. Work on a branch and open a pull request.
- Check the text of a pull request, an issue or a comment with `make text-check` before you post it: no hook sees it.
- Python 3.14, src layout, `mypy --strict`. Every function is annotated.
- Tests never touch the network (`pytest-socket` blocks it). Mock the boundary instead.
- Settings come only from `homespeaker.settings.Settings`; secrets are `SecretStr` and are never printed. `PRIVATE_WORDS_FILE` is not a setting: only the check for personal details reads it, from the environment.
- Shell scripts source their modules from `scripts/lib/`; change a function in its module.
- The Pi also runs Tempergraph. Every new service gets a memory limit in `docker-compose.yml`.
- Remote access is Tailscale only. Never add Tailscale Funnel or a public port for the voice gateway.

## Docker

```bash
docker compose up -d                          # postgres
docker compose --profile monitoring up -d     # + Prometheus, Grafana, exporters
docker compose --profile tailscale up -d      # + Tailscale
```

Volumes are external (`homelab_*`), created by `./scripts/setup.sh volumes`.
