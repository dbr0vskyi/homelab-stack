# Homelab Stack - Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- A "thank you" that ends a talk at the speaker can count as a sign that the answer before it was good
- The reading of conversations looks more closely at answers that were cut off, and `homespeaker reading-eval` prints what it cost
- `homespeaker rejudge` leaves out answers whose trace may hold only a "still working" notice, and marks an answer as judged without earlier exchanges only when there were some or their number is not known
- The smart agent has Claude judge some real answers in the background, 1 in 10 at random and each with a bad sign, at most 10 a day and 7.50 US dollars a month; `SPEAKER_CASE_DAYS=0` turns the judging off
- Scores, thumbs and findings are recorded on the answer's trace in Phoenix and, without words, in a history that is kept for a year. `homespeaker feedback` prints the history, and `homespeaker rejudge` judges the answers that Phoenix still holds
- Messages of one Telegram conversation share a random session name in Phoenix
- The smart agent, the Telegram bot and the gateway have to be updated together
- A finished conversation of two or more questions is sent to Claude once more as a whole, to find signs that an answer was good or bad; what it finds stays on the Pi for 30 days. `homespeaker findings` lists, shows and deletes it, and `SPEAKER_CASE_DAYS=0` turns the reading off
- `homespeaker reading-eval` measures the reading on made-up conversations
- Spoken answers about trams say where each tram goes; when no tram leaves, they name up to 3 directions or say "in any direction"
- A spoken question that sounds like one about trams is heard a second time, with the busiest stops of the cached timetable as hints
- A part of a stop name counts only from the start of a word
- Answers about trams name the stop, and the tram tool's result with departures holds it as `stop`
- The tram tool's result holds `directions` when no departure can be given
- The speaker is friendlier: it asks one short question back when a wish depends on taste, and says what a temperature is like for a person
- The weather tool gives the feels-like temperature when it differs from the temperature by 3 degrees or more
- The weather forecast sends the home's position exactly as `SPEAKER_HOME_POSITION` has it
- A spoken question that was written down wrongly is taken for what it most likely meant, or the speaker asks back
- For an unknown stop the speaker offers up to 3 stop names that are alike by spelling or by sound
- After "Hey Jarvis" stops an answer, speech that is over within 0.28 s is not taken for a question
- `homespeaker eval [suite]` runs a suite of `evals/` (`voice-agent` by default, or `misheard`, which adds the instructions of a spoken question); a case of a suite runs 3 times by default
- The evaluation report has the suite, prompts, models, fingerprints, date and, for each run, the question, answer, tool calls with results and a score per expectation; `eval` starts no further run once it has cost 2 US dollars (`--limit`, `--no-limit`)

### Removed

- n8n, Ollama, their workflows, scripts, timeout patch, investigation reports and slash commands (ADR `remove-n8n-and-ollama-from-the-stack`)
- Tailscale serve configuration and Funnel commands
- `scripts/diagnose-universal.sh` and the broken `scripts/test-thermal-monitoring.sh`

### Added

- `homespeaker eval-send` and `homespeaker eval --send` send a saved evaluation report to Phoenix as a dataset and an experiment
- Evaluation suites: a case file names its `suite` and `prompts`, and a case may have `must_pass`, `covers` and `judge`
- Four suites of the smart agent beside `voice-agent` and `misheard`: `chat`, `background`, `researcher` and `voice-research`, run on its own code apart from the service
- A case may give `reminders`, `tasks` and a stand-in researcher's `report`; new kinds of expectation for stored reminders, background tasks, the researcher and `not_matches`, and `part: spoken`
- Every answer of a suite is checked for Markdown signs and for the sentence of an unfinished run, and a spoken part for its length, links and symbols
- The evaluation report counts each call at its own model's prices, with the prompt cache and web searches
- A report with a run whose model could not be asked is not accepted as a score
- `homespeaker eval-accept` keeps a suite's latest report as its committed score in `evals/scores/`
- `homespeaker eval-check` checks the committed scores with no key and no request, and CI runs it on every pull request
- `SECURITY.md`: how to report a vulnerability privately
- Dependabot opens weekly pull requests for actions, Python packages and Docker images
- `./scripts/setup.sh position` asks for the home's position without showing it and stores it in `.env`
- `homespeaker brain`: a larger agent on Claude Sonnet, built with Deep Agents, that remembers a conversation, sets reminders and researches on the web, within limits on requests, time and cost. Compose service `brain` in a profile of its own; `ENABLE_BRAIN=true` makes the scripts start it
- `homespeaker think` asks the running service from a terminal
- Settings `ENABLE_BRAIN` (read by the scripts) and `SPEAKER_BRAIN_MODEL`
- `SPEAKER_RESEARCHER_MODEL` setting: the model that researches on the web for the smart agent, `claude-haiku-5-5` by default, for existing installs too
- A Claude Haiku 5.5 call with more than 100,000 input tokens is counted at its higher prices in the traces, the limits and the evaluation report; the month's spending alerts still take the lower ones
- The journal records the tokens read from and written to the prompt cache and the number of web searches
- The agent answers questions about the weather, at home or in a named place, with a weather tool (data: Open-Meteo, place names: GeoNames, both CC BY 4.0)
- `SPEAKER_HOME_POSITION` setting: the secret position whose weather is given when no place is named
- `homespeaker telegram`: a Telegram bot that answers approved accounts with the same agent, and tells when the speaker is down, what failed yesterday and when the month's Claude cost passes a set amount. Compose service `telegram` in a profile of its own; `ENABLE_TELEGRAM=true` makes the scripts start it
- Settings `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ACCOUNTS` and `SPEAKER_SPEND_ALERTS`
- The speaker understands follow-up questions, such as "and the one after that?": it remembers the last 4 questions and answers, in memory only, until 5 minutes pass without a new one
- A case of the evaluation may list `earlier` questions and answers
- The speaker listens for "Hey Jarvis" instead of "Okay Nabu"
- Talking on: after an answer the speaker listens again, so a follow-up question needs no "Hey Jarvis". Settings `SPEAKER_FOLLOW_UP_SECONDS`, `SPEAKER_FOLLOW_UP_PAUSE_MS` and `SPEAKER_FOLLOW_UP_TURNS`; 0 seconds or 0 turns turns it off
- `SPEAKER_PLACE_NAMES`: more place names that speech-to-text gets as hints
- The evaluation report gives the tokens used and what they cost
- `homespeaker gateway`: hears questions from the speaker, asks the agent and speaks the answer, with Whisper `base.en`, Silero VAD and Piper on the machine itself
- `homespeaker say` speaks a text on the speaker, and `homespeaker voice-check` runs a WAV recording through the gateway's stages without a speaker
- Compose service `gateway` in a profile of its own; `ENABLE_GATEWAY=true` makes the scripts start it. Its keys reach it as Compose secrets
- Settings `SPEAKER_HOST`, `SPEAKER_API_KEY` and `SPEAKER_LANGUAGE`, and keys read from files in `/run/secrets`
- `homespeaker` Python project: uv, Python 3.14, ruff, mypy strict, pytest with network blocked
- `homespeaker config` command and settings with masked secrets
- `make check`, pre-commit hooks with gitleaks, and CI with a full-history secret scan
- Behaviour specs in `docs/specs/` and decision records in `docs/adr/`
- Evaluation harness: golden cases in YAML, text and JSON reports, comparison of two reports and a pass or fail verdict (`evals/README.md`)
- `homespeaker trams next` command: the next trams from a Kraków stop, with live times (data: ZTP Kraków, CC BY 4.0)
- `next_departures`, a typed Python function that returns the same departures
- `SPEAKER_DATA_DIR` setting: the folder that caches the timetable
- `homespeaker ask` answers tram questions with a tram departures tool
- `homespeaker eval` command: runs the golden cases against the agent with a fixed time, fixed tram data and fixed weather, writes a report and compares it with an earlier one (`--compare`)
- 20 golden cases for the agent (`evals/golden.yaml`)
- Timetable download limits: with a cached copy a download that receives nothing for 5 seconds is given up, and after a failed download none is tried for 10 minutes
- Firmware of the home speaker (ESPHome, `firmware/`): wake word on the device, voice turns with the gateway, LED ring, mute and volume buttons
- `make firmware-check`, which CI runs beside `make check`
- Speaker guide: flash backup, flashing over USB and over the air, logs and restore (`docs/speaker-guide.md`)

### Fixed

- The Grafana thermal dashboard loads again: its file held the dashboard one level too deep
- The thermal exporter no longer reports 0 for a reading it cannot get; CPU frequency comes from the kernel and throttling from the Pi's firmware, the container is no longer privileged, and the dashboard drops the core voltage and memory split panels

### Changed

- The speaker's wake word cutoff for "Hey Jarvis" is 0.90 instead of the model's 0.97, chosen by offline measurement; on the speaker 18 of 20 test phrases were heard instead of 12; flash the speaker again to get it
- The agent says that it has no live times only when the live feed could not be used, not whenever a tram has no live time yet
- For a busy stop the agent's tool gives the 5 soonest departures and the last one in full and the others as minutes by line, so that the answer comes sooner
- The log says for each tram query whether the live feed was used and how long it took
- Speech-to-text uses 2 threads instead of 4, which is quicker on a busy Pi and takes less processor time
- Speech-to-text takes about half the processor time, gets the place names listed after an example question, which makes it write "tram" and the names right more often, and drops words it made up from noise
- A stalled request for the live tram feed is followed by another after 0.4 seconds instead of 1
- For a misheard stop name that has a clearly closest stop, the agent's tram tool gives that stop's departures and says which stop they are for
- For a stop name that is like no stop, the agent's tram tool tells the model to try no other name
- The example question that speech-to-text gets names no place, so that an unclear name is less often heard as the first of the place names
- Speech-to-text runs as a process of its own that is replaced when a recording takes it over 12 seconds, so that a stuck one no longer holds up later questions
- For a stop name that is like no stop in the timetable, the tram command and the agent's tool say so instead of naming unrelated stops
- The voice gateway comes first on a busy processor, through a systemd slice of its own (`config/systemd/speaker.slice`)
- Examples and test questions use one set of well-known places
- The agent answers in at most 25 words, and says in one short sentence when it has no live tram times
- A model reply may take 4,096 tokens instead of 1,024, so that a long departure board no longer ends in "I could not finish that"
- Alerts from the thermal exporter and the Wi-Fi monitor go to `ALERT_WEBHOOK_URL`
- Postgres defaults to database and user `homelab` (an existing `.env` keeps its values)

### Changed

- **Docker Compose**: Removed deprecated `version: '3.8'` specification for Docker Compose v2 compatibility
- **Setup Script**: Enhanced Docker daemon detection and automatic startup on macOS
- **Setup Script**: Improved error handling with detailed failure messages and recovery instructions
- **Setup Script**: Added automatic Docker Desktop startup for macOS users
- **Setup Script**: Enhanced volume creation with better error handling and status messages
- **Setup Script**: Improved service startup sequence with proper error checking and conditional optional services

### Fixed

- **Setup Script**: Docker daemon availability check now properly detects and starts Docker Desktop on macOS
- **Setup Script**: Better handling of Docker volume creation with existing volume detection
- **Setup Script**: More robust service startup with individual error handling for each service
- **Setup Script**: Fixed compatibility with modern Docker installations by replacing deprecated `docker-compose` commands with `docker compose`

### Added

- Initial release of homelab automation stack
- Optimization for Raspberry Pi 5 16GB RAM configuration
- Docker Compose configuration for ARM64 and Apple Silicon
- n8n workflow automation platform
- PostgreSQL database with persistence
- Ollama local LLM integration
- Telegram Bot API integration
- Notion API integration
- Gmail API integration (optional)
- OpenAI API fallback support
- Tailscale secure remote access (optional)
- Redis caching layer (optional)
- Watchtower automatic updates (optional)

### Infrastructure

- Automated setup script with security key generation
- Comprehensive backup and restore system
- Management script for common operations
- Health monitoring and logging
- Docker volume management
- Network security configuration

### Documentation

- Complete setup and configuration guide
- API integration documentation
- Hardware setup guide for Pi 5 and macOS
- Troubleshooting and optimization guides
- Sample workflow templates

### Workflows

- Telegram → LLM → Notion task creation
- Daily Gmail → LLM → Telegram summary delivery
- Automated email processing and intelligent summarization
- Telegram notification system with priority handling

## [1.0.0] - 2024-01-01

### Added

- Initial stable release
- Production-ready configuration
- Comprehensive documentation
- Sample workflows and templates
