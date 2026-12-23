# Homelab stack

## Purpose

The homelab stack is the infrastructure of a Raspberry Pi home server, the Python project of a home voice assistant that runs on it and the firmware of the assistant's speaker. The speaker is described in `speaker-voice.spec.md` (what it hears, plays and shows) and `speaker-setup.spec.md` (how it is built, secured, connected and installed). The infrastructure is a Docker Compose stack with a database, private remote access, metrics and dashboards, plus shell scripts that set up, run, back up and monitor it. The Python project, `homespeaker`, holds the voice gateway and its agents; it is built in milestones, its settings are described in `settings.spec.md` and its text agent in `text-agent.spec.md`. A question asked of the home speaker is handled as described in `voice-turn.spec.md`, and the gateway that connects to the speaker and runs as a service of the stack is described in `voice-gateway.spec.md`. A spoken question that needs current information is handed to the brain as `voice-hand-over.spec.md` describes. The short memory of a conversation's latest questions and answers, which lets a follow-up question be understood, is described in `conversation-memory.spec.md`. The Telegram bot, which lets approved accounts ask the same agent in text and sends alerts, is described in `telegram-bot.spec.md`, what it tells its owner on its own in `owner-alerts.spec.md`, how programs of the home write to people through it in `outbox.spec.md`, and the record of questions that it shares with the gateway in `question-journal.spec.md`. How the home notices the questions that got no useful answer is described in `question-cases.spec.md`, how those cases are kept and read in `case-store.spec.md`, the GitHub issues made from them in `ability-issues.spec.md` and how the check that finds them is measured in `case-check-evaluation.spec.md`. The weather it reports, for the home or a named place, is described in `weather-forecast.spec.md`, and the tool through which the text agent asks for it in `weather-forecast-tool.spec.md`. The brain, the larger agent that holds a conversation, researches on the web and takes over questions too hard for the text agent, is described in `brain.spec.md`, with its limits in `brain-limits.spec.md`, its records, traces and logs in `brain-records.spec.md`, the way other programs ask it in `brain-client.spec.md`, the service it runs as in `brain-service.spec.md` and its reminders in `reminders.spec.md`. The tram departures it reports are described in `tram-departures.spec.md`, the copy of the timetable they come from in `tram-timetable.spec.md`, and the tool through which the text agent asks for them in `tram-departures-tool.spec.md`. It also holds the harness that measures how its agents answer golden cases, described in `evaluation.spec.md`. The `homespeaker eval` command, which measures the text agent on the repository's golden cases, is described in `agent-evaluation.spec.md`. How every change to the repository is checked, including the scan for secrets, is described in `dev-checks.spec.md`.

## Depends on

- `settings.spec.md`: the settings the Python project reads
- `dev-checks.spec.md`: the checks that every change passes
- Outside: Docker with Compose v2

## Behaviours

### SYS-B1 The stack defines a fixed set of services

WHEN the Compose file is read with every profile enabled THE stack SHALL define exactly the services `postgres`, `tailscale`, `redis`, `prometheus`, `grafana`, `node-exporter`, `thermal-exporter`, `watchtower`, `gateway`, `telegram` and `brain`.

- GIVEN the Compose file WHEN its services are listed with all profiles THEN the list holds those eleven names and no other
- GIVEN the Compose file WHEN its services are listed with no profile THEN the list holds `postgres` only

### SYS-B2 The tailnet node publishes nothing to the internet

WHEN the `tailscale` service starts THE stack SHALL start it with no serve or funnel configuration.

- GIVEN the Compose file WHEN the `tailscale` service is read THEN it sets no `TS_SERVE_CONFIG`

### SYS-B3 Alerts go to one configurable webhook

WHEN the thermal exporter or the Wi-Fi monitor raises an alert THE stack SHALL send it only to the URL in `ALERT_WEBHOOK_URL`.

- GIVEN `ALERT_WEBHOOK_URL` is empty WHEN the temperature crosses the alert threshold THEN no request is sent
- GIVEN `ALERT_WEBHOOK_URL` holds a URL WHEN the temperature crosses the alert threshold THEN one request is sent to that URL

### SYS-B4 The example environment file holds no real value

WHEN `.env.example` is read THE repository SHALL hold in it only placeholder values for every password, key and token.

- GIVEN `.env.example` WHEN a line names a password, key, secret or token THEN its value is empty or starts with `your_` or `change_me`

### SYS-B5 Grafana loads every dashboard of the repository

WHEN Grafana starts with the repository's provisioning folder THE stack SHALL give it each dashboard as a file whose top level is the dashboard itself, with a title.

- GIVEN a dashboard file WHEN it is read THEN its top level holds a non-empty `title` and its `panels`

### SYS-B6 The README explains tram questions and evaluations

WHEN the repository's `README.md` is read THE repository SHALL explain in one section of it how to ask about trams with `homespeaker ask` and how to run an evaluation with `homespeaker eval` and compare it with an earlier one.

- GIVEN `README.md` WHEN that section is read THEN it shows a tram question put to `homespeaker ask`, a run of `homespeaker eval` and a run of it with `--compare`

### SYS-B7 A missing sensor reading is not reported as zero

WHEN the thermal exporter collects its metrics THE stack SHALL export a temperature, throttling, voltage or frequency metric only while it has a reading for it.

- GIVEN no `vcgencmd` and no other source for a reading WHEN the metrics are collected THEN that metric is absent from the export
- GIVEN no `vcgencmd` WHEN the kernel publishes the CPU frequency and the firmware's mailbox answers with the throttling bitmask THEN both are exported from there
- GIVEN a reading that was exported WHEN it can no longer be read THEN the metric disappears from the export

### SYS-B8 Setup creates the storage of an enabled Telegram bot

WHEN `scripts/setup.sh` prepares the volumes or starts the services while `ENABLE_TELEGRAM` is `true` THE script SHALL create the storage that the `telegram` service shares with the gateway, the volume `homelab_gateway_data` and the folder `~/.local/share/homespeaker/run`.

- GIVEN `ENABLE_TELEGRAM=true` in `.env` and `ENABLE_GATEWAY=false` WHEN `scripts/setup.sh volumes` runs THEN the volume exists and the folder belongs to the user who ran the script
- GIVEN `ENABLE_TELEGRAM=true` in the environment and not in `.env` WHEN `scripts/setup.sh volumes` runs THEN both are created
- GIVEN `ENABLE_TELEGRAM=false` and `ENABLE_GATEWAY=false` WHEN `scripts/setup.sh volumes` runs THEN neither is created

### SYS-B9 Setup starts an enabled Telegram bot

WHEN `scripts/setup.sh` starts the services while `ENABLE_TELEGRAM` is `true` THE script SHALL start the `telegram` service.

- GIVEN `ENABLE_TELEGRAM=true` WHEN `scripts/setup.sh services` runs THEN the `telegram` service is started
- GIVEN `ENABLE_TELEGRAM=false` WHEN `scripts/setup.sh services` runs THEN the `telegram` service is not started
- GIVEN `ENABLE_TELEGRAM=yes` WHEN `scripts/setup.sh services` runs THEN the `telegram` service is not started

### SYS-B10 Setup completes the secret lines of an enabled Telegram bot

WHEN `scripts/setup.sh` prepares the volumes or starts the services while `ENABLE_TELEGRAM` is `true` and `.env` has no line for a secret of `docker-compose.yml` THE script SHALL add that secret's line with an empty value.

- GIVEN `.env` without a line for `TELEGRAM_BOT_TOKEN` WHEN `scripts/setup.sh volumes` runs THEN `.env` holds the line `TELEGRAM_BOT_TOKEN=`
- GIVEN a line that holds a value WHEN the script runs THEN that line is as it was

## Acceptance criteria

- SYS-AC1 (SYS-B1): The services of `docker-compose.yml` with every profile enabled are exactly the eleven of SYS-B1, and with no profile only `postgres`
- SYS-AC2 (SYS-B2): The `tailscale` service of `docker-compose.yml` sets no `TS_SERVE_CONFIG`
- SYS-AC3 (SYS-B3): No file in the repository reads `N8N_WEBHOOK_URL`, and the thermal exporter and the Wi-Fi monitor read `ALERT_WEBHOOK_URL`
- SYS-AC4 (SYS-B4): Every password, key, secret or token line of `.env.example` has an empty value or one that starts with `your_` or `change_me`
- SYS-AC5 (SYS-B5): Every JSON file in `config/grafana/dashboards/` holds a non-empty `title` and at least one panel at its top level
- SYS-AC6 (SYS-B6): One section of `README.md` shows how to ask `homespeaker ask` about trams, how to run `homespeaker eval` and how to compare with `--compare`
- SYS-AC7 (SYS-B7): Without `vcgencmd` the exporter exports the CPU frequency from the kernel's file and every active throttling reason from the firmware's mailbox, and exports no value for a reading it cannot get
- SYS-AC8 (SYS-B8): With `ENABLE_TELEGRAM=true`, `scripts/setup.sh volumes` creates the volume `homelab_gateway_data` and the control socket's folder
- SYS-AC9 (SYS-B9): With `ENABLE_TELEGRAM` set to `true` setup starts the `telegram` service, and with any other value it does not
- SYS-AC10 (SYS-B10): With `ENABLE_TELEGRAM=true`, setup adds an empty line for each secret name that `.env` lacks and leaves the other lines as they were
