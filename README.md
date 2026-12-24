# Homelab Stack

Infrastructure for a Raspberry Pi 5 home server, and the Python project of a home voice assistant that runs on it.

- **Infrastructure**: Docker Compose with PostgreSQL, Tailscale, Redis, Phoenix, Prometheus, Grafana and Pi thermal and Wi-Fi monitoring, plus scripts to set up, run and back it up.
- **homespeaker**: a voice assistant built in milestones. An ESP32-S3 speaker detects its wake word on the device and streams audio to a Python voice gateway on the Pi, which runs speech-to-text and text-to-speech locally and calls the Claude API. The current state has the project, its checks, its settings, the text agent and the voice gateway: `homespeaker ask` answers a typed question, also one about trams or the weather, with Claude, which may use tools, `homespeaker trams next` prints tram departures, `homespeaker eval` measures the agent on golden cases, `homespeaker gateway` answers spoken questions on the speaker, `homespeaker say` speaks a text on it, `homespeaker telegram` answers the approved accounts on Telegram with the smart agent, so it needs the `brain` profile, and sends alerts, `homespeaker brain` runs a larger agent that remembers a conversation, sets reminders and researches on the web, `homespeaker think` asks it from a terminal, and `homespeaker voice-check` runs a WAV recording through speech-to-text, the agent and text-to-speech without a speaker. It also has the speaker's ESPHome firmware in `firmware/`, set up and flashed as the [Speaker Guide](docs/speaker-guide.md) says.

## Quick start

```bash
git clone https://github.com/dbr0vskyi/homelab-stack.git && cd homelab-stack

# Infrastructure
./scripts/setup.sh                 # .env, volumes, services, monitoring

# Python project
uv sync                            # Python 3.14 and the main dependencies
uv sync --extra speech             # also the speech engines, for voice-check and a gateway run here
uv run homespeaker config          # settings it read, secrets masked
uv run homespeaker ask "What day is it?"  # needs ANTHROPIC_API_KEY in .env
make check                         # lint, format, types, shell syntax, tests
make hooks                         # git hooks: secrets and personal details, before commit and push
```

See the [Setup Guide](docs/setup-guide.md).

## Tram departures

The next trams from a Kraków stop in the coming 60 minutes, with live times where the city publishes them:

```bash
uv run homespeaker trams next wawel                    # every line
uv run homespeaker trams next "rondo mogilskie" --line 4  # one line
```

The timetable and the live feed come from [ZTP Kraków](https://gtfs.ztp.krakow.pl/), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The timetable is downloaded once a day into `SPEAKER_DATA_DIR` (default `~/.local/share/homespeaker`).

You can also ask the agent, and measure how well it answers. Both need `ANTHROPIC_API_KEY`:

```bash
uv run homespeaker ask "When is the next tram 8 from Wawel?"
uv run homespeaker eval                                  # run the 20 golden cases
uv run homespeaker eval misheard                         # or another suite
cp evals/reports/latest.json evals/reports/baseline.json # keep this report
# change the instructions, the model or a tool, then:
uv run homespeaker eval --compare evals/reports/baseline.json
```

`eval [suite]` runs a suite of cases from `evals/` (without a name, `voice-agent`: [`evals/golden.yaml`](evals/golden.yaml)) against the real model, with a fixed time, fixed tram data and fixed weather, so run it from the repository root. It exits 0 only when every case passed and, with `--compare`, none newly fails. It starts no further run once the runs made have cost 2 US dollars; `--limit DOLLARS` changes that and `--no-limit` removes it. It writes `evals/reports/latest.json` and `evals/reports/suites/<suite>.json`, which git ignores. Each run overwrites them, so keep the report you compare against under its own name.

Four suites measure the [smart agent](#smart-agent). They run its own code apart from the running service, with a fixed time and data and a fresh memory for each run, and each needs `ANTHROPIC_API_KEY`:

```bash
uv run homespeaker eval chat                             # or background, researcher, voice-research
```

`researcher` and `voice-research` search the real web. The 2 US dollar limit holds for these suites too, so a full run that costs more stops early unless you raise it with `--limit DOLLARS`. The costs were measured on 24 December 2026, with 3 runs of each case and the default models:

| Suite | What it measures | Cost of one full run |
| --- | --- | --- |
| `chat` | a chat message, with background tasks | 0.68 US dollars |
| `background` | a background task | 0.09 US dollars |
| `researcher` | the researcher alone | 0.19 US dollars |
| `voice-research` | a question handed over from the speaker | 0.05 US dollars |

`eval-accept <suite>` keeps a suite's latest report as its committed score, and `eval-check` compares the scores with the repository and the base branch, with no key: see [Evaluation](evals/README.md#the-merge-check).

## Weather

The agent also answers questions about the weather now and up to a week ahead, at home or in a place you name. It needs `ANTHROPIC_API_KEY`:

```bash
uv run homespeaker ask "Do I need an umbrella today?"
uv run homespeaker ask "What is the weather like in Gdańsk tomorrow?"
```

`SPEAKER_HOME_POSITION` in `.env` is the home's position, latitude and longitude with a comma between them: its weather is given when no place is named. Without it, only questions that name a place are answered. It is a secret, and the weather service gets it exactly as set.

The weather comes from [Open-Meteo](https://open-meteo.com/), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The place names come from GeoNames, licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Voice gateway

```bash
uv run homespeaker say "Dinner is ready"       # needs SPEAKER_HOST and SPEAKER_API_KEY
uv run homespeaker voice-check question.wav    # needs ANTHROPIC_API_KEY and the speech extra
docker compose --profile gateway up -d gateway # the gateway itself
```

A spoken question that needs current information the agent does not surely have, such as news or opening hours, is handed over to the [smart agent](#smart-agent), the brain, which runs with `--profile brain`. The text of that question then goes to the brain and to web searches. A hand-over with one search costs 3 to 4 cents, against 0.1 cent for a normal question. The sum added up from the journal leaves out the text agent's model calls of a question whose reply was pending, or that was cancelled while the brain worked on it.

See the [Setup Guide](docs/setup-guide.md#the-voice-gateway).

## Smart agent

```bash
docker compose --profile brain up -d brain     # the service, `homespeaker brain`
uv run homespeaker think "What is new in home automation?"  # ask it from a terminal
```

The Telegram bot answers with the smart agent, so it needs this service, the `brain` profile, to run.

See the [Setup Guide](docs/setup-guide.md#the-smart-agent).

## Stack

| Service | Profile | Purpose |
| --- | --- | --- |
| postgres | default | Memory store for the voice assistant |
| tailscale | `tailscale` | Private remote access; nothing is published to the internet |
| redis | `redis` | Caching |
| phoenix | `tracing` | The trace store: what each question to the agent did and cost |
| prometheus, grafana, node-exporter, thermal-exporter | `monitoring` | Metrics and Pi thermal dashboards |
| watchtower | `watchtower` | Automatic image updates |
| gateway | `gateway` | The voice gateway: speech-to-text, the agent and the voice for the speaker |
| telegram | `telegram` | The Telegram bot: chat with the smart agent (needs the `brain` profile), and alerts |
| brain | `brain` | The smart agent: conversations, reminders and web research |

## Repository layout

```
src/homespeaker/     Python package (voice gateway and agents)
src/homespeaker/evaluation/  evaluation harness: golden cases, checks, reports
evals/               golden cases and check cases (start at evals/README.md)
tests/               pytest suite; network is blocked in tests
docs/specs/          behaviour specs: what the system does (start at overview.spec.md)
docs/adr/            decision records: why it is built this way
docs/templates/      fill-in templates for specs, ADRs and plans
firmware/            ESPHome firmware of the speaker, a uv project of its own
scripts/             setup, manage, backup, Wi-Fi tools (scripts/lib/ holds the modules)
config/              service configuration
```

## How changes are made

Specs come first. A change that alters behaviour edits its spec in `docs/specs/` and, for a decision worth explaining, adds a record in `docs/adr/`, following the rules in `.claude/rules/temperspec/`. Then tests, then code. `make check` and `make firmware-check`, which validates the speaker's configuration, must pass, and CI runs both on every pull request together with a full-history secret scan, the merge check of the evaluation scores (`homespeaker eval-check`) and a check of the pull request's commits for personal values such as email addresses.

## Public repository, private life

This repository is public. It holds code, templates and fake example data only. API keys live in `.env` on the Pi (git-ignored), and personal facts, memory and recordings live outside the repository. gitleaks blocks commits that contain a key. The git hooks and CI also refuse [personal details](docs/setup-guide.md#personal-details).

## Management

```bash
./scripts/manage.sh status         # services and health
./scripts/manage.sh logs postgres  # logs of one service
./scripts/backup.sh                # full backup
./scripts/manage.sh wifi-status    # Wi-Fi state
```

## Documentation

- [Setup Guide](docs/setup-guide.md)
- [Speaker Guide](docs/speaker-guide.md)
- [Prompts Guide](docs/prompts-guide.md)
- [Hardware Setup](docs/hardware-setup.md)
- [Monitoring](docs/monitoring.md)
- [Tailscale](docs/tailscale-setup.md)
- [Wi-Fi Monitoring](docs/wifi-monitoring.md)
- [Evaluation: golden cases](evals/README.md)

## License

MIT
