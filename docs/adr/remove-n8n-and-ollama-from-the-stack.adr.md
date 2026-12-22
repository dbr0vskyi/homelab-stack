# Remove n8n and Ollama from the stack

## Context

The repository started as an n8n and Ollama automation stack. The smart speaker plan (owner's plan document, "Repo restructure") replaces those experiments with a Python voice gateway and keeps the infrastructure. The cleanup has to happen before the Python project lands, so the repository describes one system.

## Current state

`docker-compose.yml` defines `n8n` and `ollama` next to the infrastructure services. `workflows/`, `config/n8n/`, `config/ollama/`, `scripts/lib/{ollama,workflows,executions}.sh`, two Python parsers in `scripts/lib/`, `scripts/diagnose-universal.sh`, `.claude/commands/` and fourteen reports in `docs/investigations/` exist only for n8n workflows. The thermal exporter and the Wi-Fi monitor post alerts to `N8N_WEBHOOK_URL`, and `config/tailscale/tailscale.json` serves n8n's port through Tailscale serve, with a Funnel step in `scripts/setup.sh`.

## Forces

- C1 (constraint): keep the infrastructure and the Tailscale setup. Source: owner, project thread 2026-12-19
- C2 (constraint): do not disturb Tempergraph on the Pi, and lose no data. Source: owner, project thread 2026-12-19
- C3 (constraint): the voice gateway is never exposed with Tailscale Funnel. Source: architecture document, "Security"
- F1: a smaller repository is easier to learn from and to keep true
- F2: history of the experiments may be useful later

## Options considered

### Delete the n8n and Ollama parts, keep the rest

How it works: delete the files listed above, remove the two services, trim the scripts that remain, rename the alert webhook to a neutral `ALERT_WEBHOOK_URL`, and drop the serve and Funnel configuration.
For: one system to read (F1); git history keeps every deleted file (F2); C1, C2 and C3 hold.

### Move the experiments to an `archive/` folder

How it works: same service removal, but the files move to `archive/` instead of being deleted.
For: visible without git (F2). Against: dead code that searches and tests keep finding, and docs that stop being true (F1).

### Keep n8n as an optional profile

How it works: put `n8n` and `ollama` behind a Compose profile.
Against: the owner asked for them to be removed, and the scripts would keep two systems alive (F1).

## Decision

We will delete the n8n and Ollama parts and keep the rest.

## Decision rationale

C1: Postgres, Tailscale, Redis, monitoring, Wi-Fi, backup, setup and manage stay. C2: no volume is deleted and nothing is run on the Pi by this change; the external volumes `homelab_n8n_data` and `homelab_ollama_data` stay until the owner removes them. C3: the serve configuration only proxied n8n, and the Funnel step only existed for its webhooks, so both go. F1 is met; F2 is met by git history (the last commit with the experiments is `de22bfe`).

## Consequences

The Compose stack is infrastructure only until the gateway service is added. Alerts need a receiver; the home Telegram bot of a later milestone becomes it. `setup.sh` no longer creates TLS certificates for n8n's port, though the certificate helpers stay for the gateway.

## Risks

- The Pi's running n8n and Ollama containers become orphans after the next `docker compose up`. Limited by: the PR description lists the commands to remove them. Noticed by: `docker ps`.
- The Pi's `.env` still uses the database name and user `n8n`. Limited by: the Compose file keeps reading `POSTGRES_DB` and `POSTGRES_USER` from `.env`, so the existing database keeps working. Noticed by: the Postgres health check.

## Assumptions

- A1: nothing outside this repository calls the n8n webhooks. Check: Tailscale Funnel status on the Pi. If wrong: that caller gets errors once n8n stops.

## Revisit when

The voice gateway service is added to the Compose file.
