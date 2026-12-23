# Hand-off: phoenix-tracing

## Problem

The agent's turns were traced to Langfuse, whose keys nobody had set, and the task moves the traces to Arize Phoenix 23.2.0, run by the stack on the Pi. The code, Compose entry, script and guide of `docs/plans/phoenix-tracing.plan.md` are built, and nothing was run against a Phoenix. This visit restates the criteria that no test can observe and adds rules that the built code and guide do not all meet (a redirect or a proxy at sending time, what a reset leaves).

## Gaps closed

- G1: `docs/specs/text-agent.spec.md` (AGT-B15, AGT-B18, AGT-B19, AGT-B23 to AGT-B25, AGT-B47, AGT-B49, AGT-B50) and `docs/specs/settings.spec.md` (CFG-B2)
- G2: `docs/specs/text-agent.spec.md` (AGT-B16, AGT-B17, AGT-B27, AGT-B45, AGT-B46, AGT-B51, AGT-B52) and `docs/specs/telegram-bot.spec.md` (TGB-B42)
- G5: `docs/specs/text-agent.spec.md` (AGT-B36, AGT-B48), `docs/specs/agent-evaluation.spec.md` (AEV-B11, AEV-B20), `docs/specs/telegram-bot.spec.md` (TGB-B28, TGB-B29) and `docs/specs/voice-turn.spec.md` (TURN-B19, TURN-B21, TURN-B22, TURN-B38, TURN-B39)
- G8: no new rule needed: `docs/specs/settings.spec.md` (CFG-B5, CFG-AC5) already keeps keys out of traces
- G9: no new rule needed: `docs/specs/voice-turn.spec.md` (TURN-B19, TURN-AC19) already keeps audio out of traces
- G10: no new rule needed: `docs/specs/settings.spec.md` (CFG-B3, CFG-AC3) already ignores a variable that is no setting, so `LANGFUSE_*` lines do no harm
- G11: `docs/specs/settings.spec.md` (CFG-B1, CFG-B2, CFG-B5, CFG-B6)
- G13: `docs/specs/voice-gateway.spec.md` (GATE-B20) and `docs/specs/telegram-bot.spec.md` (TGB-B16)
- G14: `docs/specs/overview.spec.md` (SYS-B1, SYS-AC1)
- G15: `docs/specs/trace-store.spec.md` (TRC-B1 to TRC-B19 and TRC-B23), resting on `docs/research/phoenix-limits-keys-and-cost.rsrch.md`
- G17: `docs/specs/overview.spec.md` (SYS-B10 to SYS-B15)
- G19: `docs/specs/trace-store.spec.md` (TRC-B20 to TRC-B22, TRC-B24, TRC-B25)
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

- `docs/specs/trace-store.spec.md`: new; in this visit TRC-AC6, AC7, AC8, AC12, AC13 and AC14 restated, TRC-B22 and TRC-AC21 made rules of the setup guide, TRC-AC22 to AC26 and TRC-B23 to B25 added, and a scenario on TRC-B16
- `docs/specs/text-agent.spec.md`: what a trace holds and how it is sent, for Phoenix; in this visit AGT-B49, AGT-B50, AGT-AC48 and AGT-AC49 added, AGT-AC16 and AGT-AC50 restated
- `docs/specs/overview.spec.md`: eleven services, the volume and the values that setup writes
- `docs/specs/settings.spec.md`: `PHOENIX_URL` and `PHOENIX_API_KEY`
- `docs/specs/voice-gateway.spec.md`: three keys
- `docs/specs/telegram-bot.spec.md`: three keys, Phoenix, TGB-B42
- `docs/specs/voice-turn.spec.md`: Phoenix, TURN-B38, TURN-B39
- `docs/specs/agent-evaluation.spec.md`: Phoenix, AEV-B20
- `docs/adr/phoenix-replaces-langfuse.adr.md`: new
- `docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`: new
- `docs/adr/gateway-keys-as-compose-secrets.adr.md`: a `Beside:` line only
- `docs/adr/gateway-bounds-its-own-memory.adr.md`: a `Beside:` line only
- `docs/research/phoenix-limits-keys-and-cost.rsrch.md`: new; in this visit F17 sharpened, F18 (the names a cost comes from) and F19 (a reset) added
- `docs/tasks/phoenix-tracing.handoff.md`: new

## Decisions

- U1: default taken a
- U2: default taken a
- U3: default taken a
- Phoenix replaces Langfuse (stated by the task)
- Phoenix's keys reach it as secret files that a Python start-up step reads (`docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`)
- At most 2,000 spans wait to be written (`docs/adr/phoenix-replaces-langfuse.adr.md`)
- The trace store has a spec of its own with the prefix `TRC`, since no spec owned such a service
- TRC-B22 and TRC-AC21 are kept for the setup guide alone: it needs them, as its sign-in step tells the owner that a new password is asked for and that the value in `.env` then does not apply. The task asks for no forced change, so no rule of the store asks for one
- Review finding 4: `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md` is not edited. The decision rule allows no change to an accepted record but a pointer line, and only a record that replaces it whole would change its current state

## Inferred behaviours

- AGT-B46: tested: `src/homespeaker/tracing.py` (lines 178-239), `tests/test_tracing.py` (lines 186-192)
- AGT-B49, AGT-B50: asked by the person at the send-back (review finding 2), in no criterion of the task; read: `src/homespeaker/tracing.py` (line 64) uses `urlopen`, which follows redirects and takes a proxy from the environment
- AEV-B20: read: `src/homespeaker/agent_evaluation.py` (lines 38-53)
- TURN-B38 (criterion 5 asks for it too): tested: `tests/test_gateway_tracing.py` (lines 154-174)
- TURN-B39 (criterion 5 asks for it too): read: `src/homespeaker/voice/check.py` (lines 87-102)
- SYS-B10, its part for an enabled gateway: tested: `scripts/lib/services.sh` (lines 56-75), `tests/test_setup.py` (lines 138-160)
- TRC-B5, the number 2,000: research note F5
- TRC-B6: `docs/tasks/phoenix-tracing.task.md` (lines 10, 12)
- TRC-B12: `docs/tasks/phoenix-tracing.task.md` (line 14)
- TRC-B14: the triage note's assumption A1 and research note F11
- TRC-B16, that the deletion is weekly: research note F3
- TRC-B22: research note F17
- TRC-B23: asked by the person at the send-back; tested: `config/phoenix/start.py` (lines 27-34), `tests/test_trace_store.py` (lines 179-196)
- TRC-B24: asked by the person at the send-back; research note F3
- TRC-B25: asked by the person at the send-back (review finding 3); research note F17, F19

## Open questions

- None

## Left to the plan

- Restated criteria and the tests that can name them now: TRC-AC6, AC7, AC8, AC12 (the settings), AC13 and AC14 (the start-up program's hand-over), AC22 (an empty secret) and AGT-AC50 (the model-call entries, `tests/test_tracing.py` lines 161-185). A test names a criterion only when it observes all of it; the plan's rows and notes that keep these ids out of the tests no longer apply
- The running-service results, which no criterion claims, stay in the plan as open checks, each with how to do it: the user of the process (TRC-B8), a trace read after a recreate (TRC-B9), the health check in the image and the writable volume (TRC-B7, TRC-B9), a trace with no key refused (TRC-B13), the key accepted and another refused (TRC-B14), sign-in with the generated password and not `admin` (TRC-B15), a cost on each model call (AGT-B16), the new password asked at first sign-in, which the guide states (TRC-B22), and what a reset leaves (research note F17, F19; TRC-B25)
- Sending (AGT-B49, AGT-B50): `urlopen` follows a 301, 302 or 303 as a GET that keeps the key, and takes `HTTP_PROXY` and `HTTPS_PROXY`. `tests/conftest.py` refuses `urllib.request.urlopen`, not an opener of one's own, and `tests/test_tracing.py` and `tests/test_cli.py` replace `urlopen`, so another way of sending changes those stand-ins. The DEBUG line for a redirect says why (AGT-B47)
- Guide (TRC-B22, TRC-B24, TRC-B25): the new password and the 37 days are in it; what a reset leaves is not. A store nobody signed in to before a reset has a first password that went with `.env`, so deleting all traces is the way in
- U9: what the bot gets as `PHOENIX_URL` and what a value in `.env` changes (settled by the plan's R12)
- U10: the processor limit's value and the health check's timings (settled by the plan's R11)
- U11: what the guide says about the first sign-in, a changed password or secret and deleting all traces, and what `setup.sh volumes` does without a `.env` or with a short kept value (settled by the plan's R14 and R17)
- U12: the exporter's own log lines on a failed send (settled by the plan's design of its own sender)
- U13: how "no telemetry" and "no internet request of its own" are checked (settled by the plan's R13: the settings in the Compose file)
- U14: whether backup and removal take in `homelab_phoenix_data` (settled by the plan: neither changes; the reset of `scripts/manage.sh` keeps the volume)
- Upgrade: an `.env` without a `PHOENIX_API_KEY` line stops Compose from starting the gateway or the bot until `setup.sh volumes` adds it; the update of `scripts/manage.sh` recreates no service with a profile (both in the plan's R17)
- Failure: a stage that fails outside the model is traced as a failed model call (`src/homespeaker/voice/stages.py`, lines 75-85), so AGT-B45 shows such a turn as failed
- Actor: Docker Engine before 28.0.0 lets hosts of the local network reach a port published on loopback (research note F15; the plan's R17 has the guide check the version)
- Not among the findings the person asked to settle: `write_phoenix_secrets` sees no hand-written `NAME = value` line (code report), and `uv.lock` went to revision 5 while the gateway's image installs with uv 0.13 and `--locked`, a build nothing shows was tried (review finding 5)

## Reach

- `src/homespeaker/cli.py` (lines 56-87): `ask` prints, then calls `send_trace`
- `src/homespeaker/agent_evaluation.py` (lines 38-53): calls `send_trace` with `evaluation=True` and times the turn without it
- `src/homespeaker/gateway/turn.py` (lines 187-215): traces a spoken turn after its answer, in a thread
- `src/homespeaker/telegram/brain.py` (lines 52-71): traces a message in a background task
- `src/homespeaker/voice/check.py` (lines 87-102): prints, then traces
- `src/homespeaker/redaction.py` (lines 20-26): masks the secrets that the settings hold, in the trace and in log lines
- `tests/conftest.py` (lines 18-32): refuses `urllib.request.urlopen` in every test
- `tests/test_tracing.py` (lines 383-491): the sender's tests replace `urlopen`
- `tests/test_cli.py` (lines 266-286): an unreachable Phoenix, with `urlopen` replaced
- `scripts/manage.sh` (lines 120-140): reset names no profile and removes `.env` and the Postgres volume

## Reading list

- `docs/specs/trace-store.spec.md` (TRC-B7 to TRC-B16, TRC-B22 to TRC-B25, TRC-AC1 to TRC-AC26): the restated and new criteria
- `docs/specs/text-agent.spec.md` (AGT-B16, AGT-B47, AGT-B49, AGT-B50, AGT-AC16, AGT-AC50, AGT-AC48, AGT-AC49): the sending rules and the restated criteria
- `docs/plans/phoenix-tracing.plan.md` (section 0, "Proven only on the Pi", R15, R17, rows 1.2, 1.5, 4.1 to 4.5 and 5.1): the plan to edit, whose table of unproven criteria and row notes change
- `docs/tasks/phoenix-tracing.review.md` (findings 1 to 4): what the person asked to settle
- `docs/research/phoenix-limits-keys-and-cost.rsrch.md` (F3, F15, F17 to F19): weekly deletion, first password, cost names and reset
- `src/homespeaker/tracing.py` (lines 39-74, 107-143): the sender that must not follow a redirect or take a proxy, and the DEBUG reasons
- `tests/conftest.py` (lines 18-32): the boundary that tests replace
- `tests/test_tracing.py` (lines 161-192, 383-546): the model-call test that AGT-AC50 fits and the sender's tests
- `tests/test_cli.py` (lines 266-286): the other stand-in of the sender
- `tests/test_trace_store.py` (lines 45-201, 237-310): the tests whose comments name the restated ids, and the guide tests
- `config/phoenix/start.py` (lines 16-37): the hand-over and the refusal of an empty secret
- `docs/setup-guide.md` (lines 144-242): the part on traces, to which the reset is added
- `scripts/manage.sh` (lines 120-140): what a reset runs and removes
