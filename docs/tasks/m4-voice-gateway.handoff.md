# Hand-off: m4-voice-gateway

## Problem

The text agent answers typed questions, and the task adds the voice around it: `homespeaker gateway` holds an encrypted connection to the ESPHome speaker, turns a spoken question into text on the Pi, asks the agent and speaks the answer, with `say`, `voice-check` and a Compose service beside it. None of it exists in code. The connection contract with the firmware, built at the same time, is settled in `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`; follow it in the plan, the code and the fake device.

## Gaps closed

- G1: `docs/specs/voice-turn.spec.md` (TURN-B1 to TURN-B6, TURN-B8 to TURN-B11, TURN-B14, TURN-B15)
- G2: `docs/specs/voice-turn.spec.md` (TURN-B7, TURN-B12, TURN-B13)
- G3: `docs/specs/voice-turn.spec.md` (TURN-B16, TURN-B17); the model is chosen as `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md` says
- G4: `docs/specs/voice-gateway.spec.md` (GATE-B1 to GATE-B8)
- G5: `docs/specs/voice-turn.spec.md` (TURN-B24, TURN-B25) and `docs/specs/voice-gateway.spec.md` (GATE-B10 to GATE-B13)
- G6: `docs/specs/voice-turn.spec.md` (TURN-B18, TURN-B19, TURN-B20)
- G7: `docs/specs/voice-gateway.spec.md` (GATE-B9, GATE-B14 to GATE-B19); `docs/adr/gateway-bounds-its-own-memory.adr.md`
- G8: `docs/specs/overview.spec.md` (SYS-B1, SYS-AC1, Purpose)
- G9: `docs/specs/settings.spec.md` (CFG-B2, CFG-B7)
- G10: `docs/specs/settings.spec.md` (CFG-B8)
- G11: `docs/specs/text-agent.spec.md` (AGT-B37) and `docs/specs/voice-turn.spec.md` (TURN-B21, TURN-B22)
- G12: `docs/specs/text-agent.spec.md` (AGT-B35, AGT-AC34) already states the rule, so this run changes no line for it
- G13: `docs/specs/text-agent.spec.md` (AGT-B38)
- G14: `docs/specs/dev-checks.spec.md` (DEV-B8, DEV-B9)
- G15: `docs/research/esphome-voice-connection.rsrch.md` and `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`, both on the branch before this step and unchanged
- G16: `docs/research/voice-speech-libraries-and-models.rsrch.md`, with one record each for speech-to-text, the voice and the speech detector; no time is measured yet (see Left to the plan)
- G17: owner decision, closed on its default in `docs/specs/voice-turn.spec.md` (TURN-B23, TURN-B26, TURN-B27), with no decision record from this step

## Uncertainties closed

The owner answers below are the person's ruling given for this run.

- U1: Owner: a, a wake word at any moment of a turn ends that turn and starts a new one
- U2: Answered: `say` gives its text to a running gateway through a Unix socket and connects to the device itself only when none runs (`docs/adr/voice-connection-between-gateway-and-speaker.adr.md`, line 44). A busy device does nothing, so `say` does not interrupt (`docs/adr/voice-connection-between-gateway-and-speaker.adr.md`, line 43).
- U3: Owner: a, the recorded part is answered
- U4: Owner: a, the 20 seconds count from the end of the speech
- U5: Owner: a, the turn ends in silence without a call to Claude
- U6: Owner: a, the rejected key is logged once with a clear message and tried again at the longest wait
- U7: Owner: a, every turn that calls the agent is traced and turns without words are not
- U8: Owner: a, healthy while the process runs with its models loaded; an unreachable device is logged and is not unhealthy

## Changed documents

- `docs/specs/voice-turn.spec.md`: new
- `docs/specs/voice-gateway.spec.md`: new
- `docs/specs/settings.spec.md`: CFG-B2, new CFG-B7 and CFG-B8, their criteria, Purpose
- `docs/specs/text-agent.spec.md`: new AGT-B37 and AGT-B38 and their criteria
- `docs/specs/dev-checks.spec.md`: new DEV-B8 and DEV-B9 and their criteria
- `docs/specs/overview.spec.md`: SYS-B1, SYS-AC1, Purpose
- `docs/research/voice-speech-libraries-and-models.rsrch.md`: new
- `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md`: new
- `docs/adr/piper-voice-en-us-ryan-low.adr.md`: new
- `docs/adr/silero-vad-detects-the-end-of-speech.adr.md`: new
- `docs/adr/gateway-bounds-its-own-memory.adr.md`: new

## Decisions

- U1: answered a: drop the earlier turn and start a new one (TURN-B14)
- U3: answered a: answer what was recorded in 15 seconds (TURN-B3)
- U4: answered a: from the end of the speech (TURN-B12)
- U5: answered a: end silently without calling Claude (TURN-B4)
- U6: answered a: log it and keep trying, at the longest wait (GATE-B6, GATE-B7)
- U7: answered a: every turn that called the agent, `voice-check` included (TURN-B21, TURN-B22)
- U8: answered a: unhealthy when the process is stuck or the models are not loaded, whatever the device does (GATE-B18)
- G17: default taken a: Piper runs as a separate program, an optional dependency, with no Piper code in the repository
- A key rejected at the first try gives one log line in all: the line of GATE-B6 stands in place of that of GATE-B5 (operator's ruling)
- Triage A1 is settled: the gateway's agent has the date and time tool and the tram departures tool (operator's ruling). Offering them is the agent's rule (AGT-B9, AGT-B20, AGT-B28), so no behaviour of the turn repeats it
- The Compose service is named `gateway`, because SYS-B1 names every service; the profile and volume names stay the plan's
- The settings are `SPEAKER_HOST` and `SPEAKER_API_KEY` (contract point 6) and `SPEAKER_LANGUAGE`
- aioesphomeapi is pinned to 46.34.0 (operator's ruling)

## Inferred behaviours

- TURN-B8, TURN-B9: contract points 2 and 3 (`docs/adr/voice-connection-between-gateway-and-speaker.adr.md`, lines 41-42)
- TURN-B10, TURN-B11: contract point 1 (`docs/adr/voice-connection-between-gateway-and-speaker.adr.md`, line 40) and finding F3 of the ESPHome research note
- TURN-B17, CFG-B7: the task keeps the language as a setting, English only, and triage assumption A2 refuses any other value
- TURN-B23, TURN-B26, TURN-B27: the default of owner decision G17
- GATE-B1: the address and the Claude key come from triage assumption A3, and `ask` already refuses a missing Claude key (AGT-B2); criterion 9 names the device's key
- GATE-B2, GATE-B3: the task's description, encrypted connection and no port
- GATE-B8: triage assumption A5
- GATE-B9: the operator's ruling that the program bounds its own memory
- GATE-B11, GATE-B12, GATE-B13: contract points 4 and 5 (`docs/adr/voice-connection-between-gateway-and-speaker.adr.md`, lines 43-44)
- CFG-B8: read, the log level is declared (`src/homespeaker/settings.py`, line 86) and nothing in `src/` applies it; criterion 12 needs it
- AGT-B38: tested (`tests/test_cli.py`, lines 97-107) and read (`src/homespeaker/cli.py`, lines 60-63)
- DEV-B8, DEV-B9: the task's description, tests use no sound device or real model and the real-model test is off by default

## Open questions

- None

## Left to the plan

Work the task asks that this step could not do, as it ran no code:

- Time each speech-to-text candidate, the Piper voice and the speech detector on the Mac, idle and under CPU load, with thread counts set where the engine takes one; name the Mac and write the times and the chosen model into the speech-to-text, voice and detector records. Times on the Pi are still to be measured.
- Write the decision record on how Piper (GPL-3.0) is used. The task asks for it, and this step writes none for an owner decision.
- Install the libraries with Python 3.14 (assumption A1 of the Python version record).
- Add the place-name list, holding at least Salwator, Rondo Mogilskie and Bronowice, and the marked real-model test, which cannot download anything because every test has the network blocked (DEV-B7).

Traps found while reading:

- aioesphomeapi writes whole messages, audio included, to its debug log (research F11), which TURN-B18 forbids at any level.
- pipecat-ai 1.19.0 requires `loguru` (its PyPI metadata), which neither a `logging` level nor `redacted_logs` reaches: CFG-B8, TURN-B20 and CFG-B5 need it covered.
- Pipecat's Piper service loads Piper in process (research F8), so drive the command line over pipes (research F7). Piper's command line offers no thread setting.
- The apology of TURN-B12 must exist as audio before text-to-speech can fail.
- Neither Pipecat speech-to-text service passes both hints and a thread count (research F2); Moonshine can be held to one thread only (research F5).
- `say` must reach a gateway inside the container through the socket. If it connects by itself instead, the device refuses it the voice assistant and GATE-B13 ends its turn unspoken.
- `send_trace` blocks for up to 5 seconds, and `run_turn` blocks with no way to cancel. Neither may hold up the answer or the next turn, and an abandoned call is still traced (TURN-B21).
- The tram tool downloads the timetable on the first tram question of a day into `SPEAKER_DATA_DIR`, and a download may take 30 seconds (TRAM-B27, TRAM-B34), which outlasts the 20 seconds of TURN-B12. In the container that folder must be writable by the non-root user, and is lost with the container unless it is in a volume.
- A wake word gives an event and then a start request; the signal of the earlier turn must not end the later one.
- Silero's default stop of 0.2 seconds cuts questions (research F6).
- Git ignores `*.wav` (`.gitignore`, line 77), which touches any committed test recording.
- One test compares the attributes of the trace's root for equality (`tests/test_tracing.py`, lines 100-106), so a stage time put there changes it.

Detail rows of the triage note:

- U9: how models get into an empty volume, and a failed first download
- U10: the end pause and what counts as speech
- U11: profile and volume names and the path of the place-name list
- U12: which WAV formats `voice-check` accepts
- U13: how the fake device speaks the same API with no network (check whether the socket block also stops the Unix socket of `say`)
- U14: the memory limit's value; a CPU share above the default is allowed (operator's ruling)
- U15: keeping `.env` out of an image built from the repository root, which has no `.dockerignore`

Cases no criterion asks for:

- `say`: blank text (`ask` refuses one, AGT-B38); exit code and message when the device is busy, unreachable, refuses the key, has no `speak` action, starts no turn, or a setting is missing
- `voice-check`: a missing or unreadable file, no words, a failed model call or speech stage, no Claude key; exit codes and output form; its second set of models beside a running gateway
- Gateway: a model that fails to load; a key of the wrong form; whether a restored connection is logged; per-try log lines of the client library (GATE-B5); a `.local` address inside a container
- Turns: a wake word while models load; audio still arriving after listening ended; failure and time limit together giving one apology; sentence splitting; the apology's wording; a tool that runs on after the turn is given up; whether answers and `say` texts are logged
- Place-name list: missing, empty or broken file; when it is read; an engine's limit on hint length
- Models: a new model version, a partial download, a removed volume; whether the volume is external like the others
- `README.md` lists the services without the gateway, and `.env.example` lacks the three settings
- The record that removed n8n is to be revisited when the gateway service is added; its decision stands and needs no change

## Reach

- `src/homespeaker/cli.py` (lines 48-84, 189-209): the `ask` pattern (key check, redacted logs, trace after the answer) and where the commands register
- `src/homespeaker/agent.py` (lines 63-151): `default_tools` and the blocking `run_turn` that a turn calls
- `src/homespeaker/agent_evaluation.py` (lines 26-36): calls `default_tools`, `run_turn` and `send_trace` for `homespeaker eval`
- `src/homespeaker/settings.py` (lines 65-115): the new settings; `describe` prints every field
- `src/homespeaker/redaction.py` (lines 20-59): masks keys in text and in `logging` records only
- `src/homespeaker/tracing.py` (lines 50-166): `send_trace` takes no stage times; its root span covers the model calls only
- `src/homespeaker/records.py` (lines 45-79): a successful turn has `seconds`, a failed one has none
- `tests/test_stack.py` (lines 15-38): holds the eight service names; lines 73-89 check `.env.example`
- `tests/conftest.py` (lines 33-46): clears the variable of every setting
- `tests/test_tracing.py` (lines 89-106): compares the attributes of the trace's root for equality
- `scripts/lib/services.sh` (lines 7-86): creates the external volumes and starts optional services, with none for a gateway
- `README.md` (lines 49-57): the table of services by profile

## Reading list

- `docs/specs/voice-turn.spec.md` (TURN-B1 to TURN-B27, TURN-AC1 to TURN-AC27): the turn, speech, privacy, tracing, Piper and `voice-check`
- `docs/specs/voice-gateway.spec.md` (GATE-B1 to GATE-B19, GATE-AC1 to GATE-AC19): connection, `say` and the Compose service
- `docs/specs/text-agent.spec.md` (AGT-B9, AGT-B15 to AGT-B19, AGT-B23, AGT-B35, AGT-B37, AGT-B38): the tools offered, the trace and its stage times, the could-not-finish answer and the blank question
- `docs/specs/settings.spec.md` (CFG-B2, CFG-B4, CFG-B5, CFG-B7, CFG-B8): the three settings and what the log level does
- `docs/specs/dev-checks.spec.md` (DEV-B7 to DEV-B9): no network, no device, real models off by default
- `docs/specs/overview.spec.md` (SYS-B1): the nine service names
- `docs/specs/tram-departures.spec.md` (TRAM-B2, TRAM-B27, TRAM-B34): how names are compared, and the download the tram tool may make during a turn
- `docs/adr/voice-connection-between-gateway-and-speaker.adr.md` (lines 36-45): the contract to follow
- `docs/research/esphome-voice-connection.rsrch.md` (F1 to F9): what the device's API gives a client
- `docs/research/voice-speech-libraries-and-models.rsrch.md` (F1 to F11): libraries, hints, threads, Piper, voices and the debug log
- `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md` (Decision, Assumptions): the rule for the choice and where the times go
- `docs/adr/piper-voice-en-us-ryan-low.adr.md` (Decision, Consequences): the voice and where its times go
- `docs/adr/silero-vad-detects-the-end-of-speech.adr.md` (Decision, Consequences): the detector and where its time goes
- `docs/adr/gateway-bounds-its-own-memory.adr.md` (Decision): the memory bounds and why the limit is not enough
- `docs/tasks/m4-voice-gateway.task.md` (lines 3-9): the models, the Piper licence and the test rules
- `docs/tasks/m4-voice-gateway.triage.md` (lines 9-35, 62-68): criteria, assumptions and the detail rows
- `docs/tasks/m5-speaker-firmware.task.md` (lines 12-18): the device's side
- `docs/adr/python-project-at-the-repository-root.adr.md` (lines 43-55): one package, one lock file, the container builds from the root
- `docs/adr/python-version-3-14.adr.md` (line 52): the open install check of Pipecat
- `src/homespeaker/agent.py` (lines 28-36, 63-151): what a turn calls and the could-not-finish answer
- `src/homespeaker/agent_evaluation.py` (lines 26-36): the other caller of the agent and of `send_trace`
- `src/homespeaker/cli.py` (lines 25-45, 48-84, 189-209): settings errors, the `ask` handler and the parser
- `src/homespeaker/settings.py` (lines 65-115): where the settings go
- `src/homespeaker/tracing.py` (lines 50-166): where stage times go
- `src/homespeaker/redaction.py` (lines 20-59): what log masking covers
- `src/homespeaker/records.py` (lines 45-79): the turn records
- `src/homespeaker/trams/stops.py` (lines 21-26): the case and diacritics folding the model choice compares with
- `pyproject.toml` (lines 1-35, 75-81): dependencies, dependency groups and pytest options
- `docker-compose.yml` (lines 84-90, 183-219, 240-255): limit, locally built service with health check, external volumes
- `config/thermal-exporter/Dockerfile` (lines 24-32): the non-root user precedent
- `scripts/lib/services.sh` (lines 7-86): volumes and optional services
- `.env.example` (lines 40-57): where the settings are listed
- `.gitignore` (lines 72-79): ignored models and recordings
- `Makefile` (lines 20-21): the test target
- `.github/workflows/ci.yml` (lines 28-30): CI installs with the lock file and runs `make check`
- `tests/test_stack.py` (lines 15-38, 73-89): service names and placeholders
- `tests/conftest.py` (lines 16-46): the web guard and the clean environment
- `tests/test_settings.py` (lines 51-61, 240-248): defaults and the printed settings
- `tests/test_dev_checks.py` (lines 81-90): the network block tests
- `tests/test_tracing.py` (lines 40-71, 89-106): how a test traces a turn, and the attributes of the root
- `tests/test_cli.py` (lines 97-107): the test of the blank question, to tag with AGT-AC37
