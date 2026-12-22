# Setup Guide

How to install the homelab stack on a Raspberry Pi 5 (or a Mac for development).

## Prerequisites

- Raspberry Pi 5 (Raspberry Pi OS or another Debian-based system), or an Apple Silicon Mac
- Docker with Compose v2
- [uv](https://docs.astral.sh/uv/) for the Python project

```bash
# Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER   # log out and back in

# uv
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Infrastructure

```bash
git clone https://github.com/dbr0vskyi/homelab-stack.git
cd homelab-stack

./scripts/setup.sh            # full setup: .env, volumes, services, monitoring

# or step by step
./scripts/setup.sh prereq     # check prerequisites
./scripts/setup.sh env        # create .env with generated passwords
./scripts/setup.sh volumes    # create the Docker volumes
./scripts/setup.sh services   # start the services
./scripts/setup.sh ssl        # optional: TLS certificates (Tailscale or self-signed)
```

`setup.sh env` copies `.env.example` to `.env` and fills in a random Postgres password. Add the remaining keys by hand. `.env` is git-ignored: never commit it.

## The Python project

```bash
uv sync                       # installs Python 3.14 and every dependency
uv run homespeaker config     # shows the settings it read, secrets masked
make check                    # lint, types, shell syntax, tests
uv run pre-commit install     # secret scan and lint before each commit
```

### Asking the text agent

```bash
uv run homespeaker ask "<question>"
```

`ask` needs `ANTHROPIC_API_KEY` in `.env`. Two more things are optional:

- `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY`: with both set, each question is traced in Langfuse after the answer is printed, also when the model call failed.
- `SPEAKER_LLM_MODEL`: the Claude model the agent uses.

## Monitoring

Prometheus, Grafana and the exporters run in the `monitoring` profile, enabled by `setup.sh`.

- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000` (credentials in `.env`)

See [monitoring.md](monitoring.md).

## Remote access

Remote access is through Tailscale only, from devices in your tailnet. Nothing is published to the internet with Tailscale Funnel. See [tailscale-setup.md](tailscale-setup.md).

## Management

```bash
./scripts/manage.sh status
./scripts/manage.sh logs postgres
./scripts/backup.sh
./scripts/restore.sh <backup-file>
```

Run any script without arguments to see all options.

## Troubleshooting

| Problem | Solution |
| --- | --- |
| Postgres unhealthy | `docker compose logs postgres` |
| Certificate warnings | `./scripts/setup.sh ssl` with MagicDNS enabled |
| `homespeaker config` exits 2 | The output names the invalid variable; fix it in `.env` |
| `homespeaker ask` exits 2 | The output names the missing key or the invalid variable; fix it in `.env`. It also exits 2 for an empty question |
| `homespeaker ask` exits 1 | The model call failed; the printed line names the cause, such as a rejected key or no connection. An API that stays silent for 15 seconds is tried once more, then counts as no connection |
