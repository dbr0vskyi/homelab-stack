# Homelab stack

## Purpose

The homelab stack is the infrastructure of a Raspberry Pi home server, the Python project of a home voice assistant that runs on it and the firmware of the assistant's speaker. The speaker is described in `speaker-voice.spec.md` (what it hears, plays and shows) and `speaker-setup.spec.md` (how it is built, secured, connected and installed). The infrastructure is a Docker Compose stack with a database, private remote access, metrics and dashboards, plus shell scripts that set up, run, back up and monitor it. The Python project, `homespeaker`, holds the voice gateway and its agents; it is built in milestones, its settings are described in `settings.spec.md`, its text agent in `text-agent.spec.md` and what that agent's model is told in `text-agent-instructions.spec.md`. What a prompt of its agents is, its name and version and the command that lists the prompts are described in `prompts.spec.md`. A question asked of the home speaker is handled as described in `voice-turn.spec.md`, the recording that the gateway takes of it in `question-recording.spec.md`, and the gateway that connects to the speaker and runs as a service of the stack is described in `voice-gateway.spec.md`. How a recording that sounds like a tram question is heard a second time, with the busiest stops as hints, is described in `second-hearing.spec.md`. How the speaker goes on listening after an answer, without the wake word, is described in `follow-up-turn.spec.md`. A spoken question that needs current information is handed to the brain as `voice-hand-over.spec.md` describes. The short memory of a conversation's latest questions and answers, which lets a follow-up question be understood, is described in `conversation-memory.spec.md`. The Telegram bot, which lets approved accounts ask the brain, the home's larger agent, in text and sends alerts, is described in `telegram-bot.spec.md`, what it tells its owner on its own in `owner-alerts.spec.md`, how programs of the home write to people through it in `outbox.spec.md`, and the record of questions that it shares with the gateway in `question-journal.spec.md`. The thumbs-up and thumbs-down buttons that the bot shows under the brain's answers are described in `answer-buttons.spec.md`, and how the answers marked with them are kept, read and deleted in `marked-answers.spec.md`. A finished conversation at the speaker or in a chat is read once for signs that an answer was good or bad, as `conversation-reading.spec.md` describes, how such a finding is kept, read and deleted is described in `answer-findings.spec.md`, and how the reading is measured in `conversation-reading-evaluation.spec.md`. How the home notices the questions that got no useful answer is described in `question-cases.spec.md`, how those cases are kept and read in `case-store.spec.md`, the GitHub issues made from them in `ability-issues.spec.md`, what the check that finds them is given and told in `case-check.spec.md` and how that check is measured in `case-check-evaluation.spec.md`. How the home keeps the feature requests that people agreed to have noted, and how the owner reads and deletes them, is described in `feature-requests.spec.md`. The weather it reports, for the home or a named place, is described in `weather-forecast.spec.md`, the tool through which the text agent asks for it in `weather-forecast-tool.spec.md`, and how the home's position is entered on the server in `home-position-entry.spec.md`. The brain, the larger agent that holds a conversation, researches on the web and takes over questions too hard for the text agent, is described in `brain.spec.md`, what its researcher is told and how its report is made in `brain-research.spec.md`, with its limits in `brain-limits.spec.md`, its records and traces in `brain-records.spec.md`, what it keeps out of them and out of its log in `brain-privacy.spec.md`, how its answers treat the person in `brain-answers.spec.md`, the feature requests that a chat has it note in `brain-feature-requests.spec.md`, the way other programs ask it in `brain-client.spec.md`, the service it runs as in `brain-service.spec.md`, the background tasks it takes long work to in `brain-tasks.spec.md`, which web addresses it lets its page reading open in `brain-web-addresses.spec.md`, which formatting signs it takes out of its models' words in `brain-formatting-signs.spec.md` and its reminders in `reminders.spec.md`. The tram departures it reports are described in `tram-departures.spec.md`, how a stop's name is matched and offered in `stop-names.spec.md`, the copy of the timetable they come from in `tram-timetable.spec.md`, how the voice gateway downloads that copy before anybody asks in `background-timetable-download.spec.md`, and the tool through which the text agent asks for them in `tram-departures-tool.spec.md`. How a tram line that is in no part of the current timetable is told apart from one that only does not stop where it was asked for is described in `absent-tram-line.spec.md`. The service of the stack that keeps the traces of the agent's turns, for the owner to read, is described in `trace-store.spec.md`, and what every trace says of where its question came from, what answering it used and what it cost in `agent-traces.spec.md`. It also holds the harness that measures how its agents answer golden cases, described in `evaluation.spec.md`, with what a case gives before a run and requires stored after it in `evaluation-state.spec.md`, the report of an evaluation in `evaluation-report.spec.md` and the accepted scores and the merge check in `evaluation-scores.spec.md`. The `homespeaker eval` command, which measures the text agent on a suite of cases, the voice agent's unless another is named, is described in `agent-evaluation.spec.md`, the cases that measure the text agent in `agent-cases.spec.md`, and how it measures the brain's prompts on suites of their own in `brain-evaluation.spec.md`. How the report of an evaluation is sent to the trace store's Phoenix, to be read and compared there, is described in `evaluation-in-phoenix.spec.md`. How a second model scores the answers of a saved report on what code cannot check is described in `model-judge.spec.md`, and how that judge is measured against the owner in `judge-check.spec.md`. How the judge scores real answers in the background is described in `answer-judging.spec.md`, and how its results, the thumbs of people and the findings of readings are recorded in `feedback-recording.spec.md`. How every change to the repository is checked, including the scan for secrets, is described in `dev-checks.spec.md`, and what counts as a personal detail that the repository must not hold, and how its check reports one, in `personal-details.spec.md`.

## Depends on

- `settings.spec.md`: the settings the Python project reads
- `dev-checks.spec.md`: the checks that every change passes
- Outside: Docker with Compose v2

## Behaviours

### SYS-B1 The stack defines a fixed set of services

WHEN the Compose file is read with every profile enabled THE stack SHALL define exactly the services `postgres`, `tailscale`, `redis`, `prometheus`, `grafana`, `node-exporter`, `thermal-exporter`, `watchtower`, `gateway`, `telegram`, `brain` and `phoenix`.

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

### SYS-B10 Setup completes the secret lines of an enabled gateway, bot or smart agent

WHEN `scripts/setup.sh` prepares the volumes or starts the services while `ENABLE_GATEWAY`, `ENABLE_TELEGRAM` or `ENABLE_BRAIN` is `true` and `.env` has no line for a secret of `docker-compose.yml` THE script SHALL add a line for it, with an empty value unless the script writes one of its own (SYS-B12).

- GIVEN `.env` without a line for `TELEGRAM_BOT_TOKEN` and `ENABLE_TELEGRAM=true` WHEN `scripts/setup.sh volumes` runs THEN `.env` holds the line `TELEGRAM_BOT_TOKEN=`
- GIVEN `ENABLE_GATEWAY=true` alone and no line for `SPEAKER_API_KEY` WHEN `scripts/setup.sh services` runs THEN `.env` holds the line `SPEAKER_API_KEY=`
- GIVEN a line that holds a value WHEN the script runs THEN that line is as it was

### SYS-B11 Setup creates the trace store's volume

WHEN `scripts/setup.sh` prepares the volumes THE script SHALL create the volume `homelab_phoenix_data` where it is missing.

- GIVEN `.env` that enables no optional service WHEN `scripts/setup.sh volumes` runs THEN the volume exists
- GIVEN the volume holds traces WHEN `scripts/setup.sh volumes` runs again THEN the traces are kept

### SYS-B12 Setup generates the trace store's secrets

WHEN `scripts/setup.sh` prepares the volumes THE script SHALL write to `.env`, for each of `PHOENIX_API_KEY`, `PHOENIX_SECRET` and `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` that has no value there, a random value unlike the other two, of 32 characters or more with a digit and a lower case letter.

- GIVEN `.env` without any of the three WHEN `scripts/setup.sh volumes` runs THEN it holds each with such a value, and no two are alike
- GIVEN the line `PHOENIX_API_KEY=` with no value WHEN the script runs THEN that line holds such a value

### SYS-B13 Setup keeps the values it finds

WHEN `scripts/setup.sh` prepares the volumes THE script SHALL leave every value that `.env` already holds as it was.

- GIVEN a value for `PHOENIX_SECRET` and none for the other two WHEN the script runs THEN that value is unchanged and the others are written
- GIVEN the value of another setting, such as a key added by hand WHEN the script runs THEN that line is as it was

### SYS-B14 Setup prints no secret that it generates

WHEN `scripts/setup.sh` writes a value of SYS-B12 THE script SHALL print no part of it.

- GIVEN `.env` without the three WHEN `scripts/setup.sh volumes` runs THEN neither its output nor its errors hold any of the written values

### SYS-B15 Setup keeps .env to its owner

WHEN `scripts/setup.sh` prepares the volumes THE script SHALL leave `.env` readable by its owner only.

- GIVEN `.env` that the group and others can read WHEN `scripts/setup.sh volumes` has run THEN only its owner can read it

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
- SYS-AC10 (SYS-B10): With `ENABLE_GATEWAY`, `ENABLE_TELEGRAM` or `ENABLE_BRAIN` set to `true`, setup adds a line for each secret name that `.env` lacks, empty unless the script writes a value of its own, and leaves the other lines as they were
- SYS-AC11 (SYS-B11): With no optional service enabled, `scripts/setup.sh volumes` creates the volume `homelab_phoenix_data`
- SYS-AC12 (SYS-B12): After `scripts/setup.sh volumes` on a `.env` without the three names, or with empty ones, each holds 32 characters or more with a digit and a lower case letter, and the three differ
- SYS-AC13 (SYS-B13): Every value that `.env` held before `scripts/setup.sh volumes` is the same after it
- SYS-AC14 (SYS-B14): What `scripts/setup.sh volumes` prints holds none of the values that it wrote
- SYS-AC15 (SYS-B15): After `scripts/setup.sh volumes`, neither the group nor others may read `.env`
