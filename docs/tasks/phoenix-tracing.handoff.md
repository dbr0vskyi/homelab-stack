# Hand-off: phoenix-tracing

## Problem

The agent's turns are traced to Langfuse, whose keys nobody has set. The task moves the traces to Arize Phoenix 23.2.0, run by the stack on the Pi, with a cost for each model call and within what the Pi can hold. The specs and two decision records now describe that state; no code, Compose entry, script or guide has changed yet.

## Gaps closed

- G1: `docs/specs/text-agent.spec.md` (AGT-B15, AGT-B18, AGT-B19, AGT-B23 to AGT-B25, AGT-B47) and `docs/specs/settings.spec.md` (CFG-B2)
- G2: `docs/specs/text-agent.spec.md` (AGT-B16, AGT-B17, AGT-B27, AGT-B43 to AGT-B46) and `docs/specs/telegram-bot.spec.md` (TGB-B42)
- G5: `docs/specs/text-agent.spec.md` (AGT-B36, AGT-B48), `docs/specs/agent-evaluation.spec.md` (AEV-B11, AEV-B19), `docs/specs/telegram-bot.spec.md` (TGB-B28, TGB-B29) and `docs/specs/voice-turn.spec.md` (TURN-B19, TURN-B21, TURN-B22, TURN-B38, TURN-B39)
- G8: no new rule needed: `docs/specs/settings.spec.md` (CFG-B5, CFG-AC5) already keeps keys out of traces
- G9: no new rule needed: `docs/specs/voice-turn.spec.md` (TURN-B19, TURN-AC19) already keeps audio out of traces
- G10: no new rule needed: `docs/specs/settings.spec.md` (CFG-B3, CFG-AC3) already ignores a variable that is no setting, so `LANGFUSE_*` lines do no harm
- G11: `docs/specs/settings.spec.md` (CFG-B1, CFG-B2, CFG-B5, CFG-B6)
- G13: `docs/specs/voice-gateway.spec.md` (GATE-B20) and `docs/specs/telegram-bot.spec.md` (TGB-B16)
- G14: `docs/specs/overview.spec.md` (SYS-B1, SYS-AC1)
- G15: `docs/specs/trace-store.spec.md` (TRC-B1 to TRC-B19 and TRC-B22), resting on `docs/research/phoenix-limits-keys-and-cost.rsrch.md`
- G17: `docs/specs/overview.spec.md` (SYS-B10 to SYS-B15)
- G19: `docs/specs/trace-store.spec.md` (TRC-B20, TRC-B21)
- G20: `docs/adr/phoenix-replaces-langfuse.adr.md` and `docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`

## Uncertainties closed

- U1: Assumed: the default, a: `homespeaker eval` stays a command run in the repository that reads `PHOENIX_API_KEY` from `.env`, no service is added, and the Compose secret rule holds for the gateway and the bot. If wrong: a service for the evaluation, with its profile, limits and volumes, has to be added later
- U2: Assumed: the default, a: no `ENABLE_TRACING` switch; Phoenix is started with the Compose command and the profile `tracing`. If wrong: the owner starts Phoenix by hand until a switch is added
- U3: Assumed: the default, a: Phoenix stops storing above 2 GiB of data. If wrong: new traces are refused earlier than wanted, or the data takes more of the disk; one setting changes it
- U4: Answered: yes, on SQLite too: two settings together make Phoenix refuse new traces above a size that it checks each minute, and it deletes nothing to make room (research note F1, F2)
- U5: Answered: a setting bounds the number of waiting spans (`PHOENIX_MAX_SPANS_QUEUE_SIZE`); request bodies are not bounded, and the rest is fixed in the code or unknown (research note F5, F6; `docs/adr/phoenix-replaces-langfuse.adr.md` lists what stays unbounded)
- U6: Answered: the packaged price list holds the default `claude-haiku-5-5`, the only model the code names (`src/homespeaker/settings.py`, line 143), so no price is configured (research note F12); a model set with `SPEAKER_LLM_MODEL` was not checked
- U7: Answered: from environment variables only (research note F7); the image has Python and no shell (F8), so a Python start-up step puts the secret files into the server's environment (`docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`)
- U8: Assumed: a health check run by the image's Python can ask `/healthz`, and the nonroot user can write an empty volume mounted over a folder that the image gives to that user, such as `/home/nonroot` (research note F8 to F10: read, not run). If wrong: Phoenix runs as root, which criterion 8 allows when the volume requires it, or the volume needs a one-time change of owner

## Changed documents

- `docs/specs/trace-store.spec.md`: new, the `phoenix` service and its part of the guide
- `docs/specs/text-agent.spec.md`: what a trace holds and how it is sent, for Phoenix
- `docs/specs/overview.spec.md`: eleven services, the volume and the values that setup writes
- `docs/specs/settings.spec.md`: `PHOENIX_URL` and `PHOENIX_API_KEY`
- `docs/specs/voice-gateway.spec.md`: three keys
- `docs/specs/telegram-bot.spec.md`: three keys, Phoenix, TGB-B42
- `docs/specs/voice-turn.spec.md`: Phoenix, TURN-B38, TURN-B39
- `docs/specs/agent-evaluation.spec.md`: Phoenix, AEV-B19
- `docs/adr/phoenix-replaces-langfuse.adr.md`: new
- `docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`: new
- `docs/adr/gateway-keys-as-compose-secrets.adr.md`: a `Beside:` line only
- `docs/adr/gateway-bounds-its-own-memory.adr.md`: a `Beside:` line only
- `docs/research/phoenix-limits-keys-and-cost.rsrch.md`: new
- `docs/tasks/phoenix-tracing.handoff.md`: new

## Decisions

- U1: default taken a
- U2: default taken a
- U3: default taken a
- Phoenix replaces Langfuse (stated by the task)
- Phoenix's keys reach it as secret files that a Python start-up step reads (`docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`)
- At most 2,000 spans wait to be written (`docs/adr/phoenix-replaces-langfuse.adr.md`)
- The trace store has a spec of its own with the prefix `TRC`, since no spec owned such a service

## Inferred behaviours

- AGT-B46: tested: `src/homespeaker/tracing.py` (lines 127-181), `tests/test_tracing.py` (lines 168-170, 396-413)
- AEV-B19: read: `src/homespeaker/agent_evaluation.py` (lines 45-53)
- TURN-B38 (criterion 5 asks for it too): tested: `tests/test_gateway_tracing.py` (lines 121-135)
- TURN-B39 (criterion 5 asks for it too): read: `src/homespeaker/voice/check.py` (lines 97-103)
- SYS-B10, its part for an enabled gateway: tested: `scripts/lib/services.sh` (lines 51-72), `tests/test_gateway_compose.py` (lines 266-283)
- TRC-B5, the number 2,000: research note F5
- TRC-B6: `docs/tasks/phoenix-tracing.task.md` (lines 10, 12)
- TRC-B12: `docs/tasks/phoenix-tracing.task.md` (line 14)
- TRC-B14: the triage note's assumption A1 and research note F11
- TRC-B22: research note F17
- TRC-B16, that the deletion is weekly: research note F3

## Open questions

- None

## Left to the plan

- U9: what the bot gets as `PHOENIX_URL` (it cannot use `127.0.0.1`) and what a value in `.env` changes for the gateway, the bot and the programs on the host; a `PHOENIX_URL` line in `.env.example` must not give the bot the host's address
- U10: the processor limit's value and the health check's timings
- U11: what the guide says about the first sign-in, a changed password or secret and deleting all traces; what `setup.sh volumes` does without a `.env`, or with a kept value that Phoenix rejects as too short
- U12: the exporter's own log lines on a failed send; today the 5-second limit logs nothing and a failed export gives no reason (`src/homespeaker/tracing.py`, lines 72-89), where AGT-B47 asks for one
- U13: how "no telemetry" and "no internet request of its own" are checked: by the settings in the Compose file, with a check on the Pi if wanted
- U14: whether backup and removal take in `homelab_phoenix_data`; the reset of `scripts/manage.sh` (lines 121-140) removes the Postgres volume and `.env`, not this one, so setup then writes new values while Phoenix keeps the old password and data
- Upgrade: an `.env` without a `PHOENIX_API_KEY` line stops Compose from starting the gateway or the bot until `setup.sh volumes` has added it, and without a line for any of its three secrets it does not start `phoenix` either (`docs/adr/gateway-keys-as-compose-secrets.adr.md`, lines 13 to 14)
- Upgrade: the update of `scripts/manage.sh` (lines 101-108) recreates no service that has a profile, so it does not put a new Phoenix version in place; what a newer version does to a kept database was not read
- Switching off: an emptied `PHOENIX_API_KEY` stops sending until `setup.sh volumes` fills it again (SYS-B12); with the key set and Phoenix stopped, each send is tried and fails
- Empty value: a `.env` edited by hand can hand Phoenix an empty first password, which it takes as `admin` (research note F7) against TRC-B15: whether the start-up step refuses an empty value
- Failure: a stage that fails outside the model is traced as a failed model call (`src/homespeaker/voice/stages.py`, lines 75-85), so AGT-B45 shows such a turn as failed
- Actor: Docker Engine before 28.0.0 lets hosts of the local network reach a port published on loopback (research note F15): whether the guide or setup checks the version
- Limit: the retention policy is made once, and a weekly deletion that falls while Phoenix is stopped is not made up (research note F3, F4): what the guide says

## Reach

- `src/homespeaker/cli.py` (lines 56-87): `ask` prints, then calls `send_trace`
- `src/homespeaker/agent_evaluation.py` (lines 38-53): calls `send_trace` with `evaluation=True` and times the turn without it
- `src/homespeaker/gateway/turn.py` (lines 187-215): traces a spoken turn after its answer, in a thread
- `src/homespeaker/gateway/service.py` (lines 196-224): runs that apart from the turns and waits for it when closing
- `src/homespeaker/telegram/brain.py` (lines 52-71): traces a message in a background task
- `src/homespeaker/voice/check.py` (lines 89-103): prints, then traces
- `src/homespeaker/voice/stages.py` (lines 42-86): gives the stage times
- `src/homespeaker/records.py` (lines 12-88): the records a trace is built from
- `src/homespeaker/redaction.py` (lines 20-26): masks the secrets that the settings hold
- `src/homespeaker/agent.py` (lines 1-10, 129-201): its docstring names Langfuse; makes the model and tool call records
- `src/homespeaker/settings.py` (lines 135-181): the three Langfuse settings and how they are printed
- `scripts/lib/services.sh` (lines 7-72, 104-133): creates volumes and `.env` names, starts services
- `scripts/lib/common.sh` (lines 59-62, 172-183): the password generator and the `.env` line update
- `scripts/lib/environment.sh` (lines 31-50): a message that names the Langfuse keys
- `scripts/lib/docker.sh` (lines 194-198): the image pull of an update
- `scripts/manage.sh` (lines 101-140): update and reset
- `.env.example` (lines 53-56): the Langfuse lines
- `tests/test_tracing.py` (lines 35-459): sets the Langfuse keys and reads `langfuse.*` attributes
- `tests/test_gateway_tracing.py` (lines 24-135): a stand-in for Langfuse behind the gateway
- `tests/test_telegram_bot.py` (lines 752-782): the bot's traces with Langfuse keys
- `tests/test_voice_check.py` (lines 62-216): the traces of `voice-check`
- `tests/test_stages.py` (lines 32-147): the traces of the stages
- `tests/test_agent_evaluation.py` (lines 381-400): the evaluation's mark and the two keys
- `tests/test_cli.py` (lines 88-288): the keys, their masked output and an unreachable Langfuse
- `tests/test_settings.py` (lines 56-318): the Langfuse settings and their defaults
- `tests/test_gateway_privacy.py` (lines 32-33): sets the Langfuse keys
- `tests/test_gateway_compose.py` (lines 137-283): the exact secrets of each service and the exact `.env` text after `setup.sh volumes`
- `tests/test_stack.py` (lines 15-40): the list of ten services

## Reading list

- `docs/specs/trace-store.spec.md` (TRC-B1 to TRC-B22, TRC-AC1 to TRC-AC21): the service, its settings and the guide
- `docs/specs/text-agent.spec.md` (AGT-B15 to AGT-B19, AGT-B23 to AGT-B27, AGT-B36, AGT-B43 to AGT-B48): what a trace holds and how it is sent
- `docs/specs/overview.spec.md` (SYS-B1, SYS-B10 to SYS-B15): the service list and what setup makes
- `docs/specs/settings.spec.md` (CFG-B1, CFG-B2): the two settings
- `docs/specs/telegram-bot.spec.md` (TGB-B16, TGB-B28, TGB-B29, TGB-B42): the bot's keys and tracing
- `docs/specs/voice-gateway.spec.md` (GATE-B20): the gateway's keys
- `docs/specs/voice-turn.spec.md` (TURN-B19, TURN-B21, TURN-B22, TURN-B38, TURN-B39): spoken turns
- `docs/specs/agent-evaluation.spec.md` (AEV-B11, AEV-B19): evaluation runs
- `docs/adr/phoenix-replaces-langfuse.adr.md` (Decision, Risks): the settings of the service and what stays unbounded
- `docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md` (Decision): the secrets and the start-up step
- `docs/research/phoenix-limits-keys-and-cost.rsrch.md` (F1 to F17): Phoenix's settings by name and how its image runs
- `docs/tasks/phoenix-tracing.task.md` (lines 7-14): the image, the ports and the OpenInference attribute names
- `src/homespeaker/tracing.py` (lines 27-182): the code that changes from Langfuse to Phoenix
- `src/homespeaker/settings.py` (lines 135-181): the settings to replace
- `docker-compose.yml` (lines 222-369): Watchtower, the gateway and bot entries, the secrets and volumes
- `scripts/lib/services.sh` (lines 7-72): where volumes and `.env` names are made
- `scripts/lib/common.sh` (lines 59-62, 80-92, 172-183): the generator gives 25 characters and guarantees no digit or lower case letter, and the line update changes existing lines only
- `scripts/lib/environment.sh` (lines 31-50): the message to change
- `.env.example` (lines 53-56): the lines to replace
- `docs/setup-guide.md` (lines 39-99, 153-155): the Langfuse text and remote access
- `docs/tailscale-setup.md` (lines 1-20): Tailscale without Funnel
- `README.md` (lines 60-70): the table of the stack
- `config/gateway/Dockerfile` (lines 19-23): how an empty volume takes its owner
- `tests/test_tracing.py` (lines 35-60, 175-236): how the trace store is replaced at its boundary today
- `tests/test_gateway_compose.py` (lines 137-158, 252-283): assertions that the change breaks
- `tests/test_stack.py` (lines 15-40): the list of services
