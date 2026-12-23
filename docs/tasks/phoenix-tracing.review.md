# Review: phoenix-tracing

## Findings

1. `src/homespeaker/tracing.py:130` not blocking: with a Phoenix that never answers, the gateway, the bot and the evaluation can log two DEBUG lines for one trace. The sending thread's socket time-out is also 5 seconds but starts after `join` does, so `send_trace` logs "no answer from Phoenix in 5 seconds" and the thread then logs "no answer from Phoenix in time". The test of this case uses a blocking fake exporter, so it does not show the second line.
2. `docker-compose.yml:284` not blocking: the health check, the start-up program as the service's command, the external volume with the non-root user and Phoenix's cost of a model call are not shown against the real image. The tests replace `urlopen` and `os.execve`, and the research note says nothing was run. Criterion 8 ("a health check that works in that image") and the cost part of criterion 1 need a check on a running service.
3. `docs/setup-guide.md:224` not blocking: after "The next `./scripts/setup.sh volumes` fills it again", the guide does not say that the value is a new one and that a running `phoenix` refuses it until it is recreated. A later full `setup.sh` run recreates the gateway and the bot but not `phoenix`, and the refusal shows only at DEBUG. The general advice to recreate after a change is some lines above.

## Examined


1. `src/homespeaker/tracing.py:197` read the span building: question and answer on the `AGENT` entry, `LLM` entries with model, provider and tokens, `TOOL` entries with input and output, `CHAIN` entries for stages, one trace per turn; a running Phoenix and its cost were not checked
2. `src/homespeaker/tracing.py:243` a failed model call sets the error status with the redacted cause on the call and on the turn; line 266 marks a failed tool call as an error
3. `src/homespeaker/tracing.py:119` `send_trace` returns before building or sending when no key is set; `tests/test_tracing.py:417` checks that nothing is sent
4. `src/homespeaker/tracing.py:190` the resource attribute names `homespeaker-evaluation` for an evaluation and `homespeaker` otherwise; `src/homespeaker/agent_evaluation.py:45` passes `evaluation=True`
5. `src/homespeaker/tracing.py:128` the wait is limited to 5 seconds and each failure is logged at DEBUG with fixed text, a status or a type name; `tests/test_tracing.py:464` covers the reasons
6. `src/homespeaker/tracing.py:199` every text put in a span passes `redact`, and no account, chat name or audio is an input of the builder; `tests/test_telegram_bot.py:768` checks the account number and name
7. `src/homespeaker/settings.py:137` the Phoenix settings replace the Langfuse ones and unknown `.env` lines are ignored; a search of `src`, `scripts`, `docs/specs`, `.env.example` and `.github` found no Langfuse
8. `docker-compose.yml:241` the `phoenix` service has the profile, pinned tag, 1G and processor limits, health check, volume and Watchtower label; `scripts/lib/services.sh:25` creates the volume and `docs/adr/phoenix-replaces-langfuse.adr.md:57` lists what is unbounded
9. `docker-compose.yml:251` the only published port is `127.0.0.1:6006`; `docs/setup-guide.md:234` adds one Serve entry on port 8446, with its own removal and no Funnel
10. `docker-compose.yml:255` login, 30 days of retention, telemetry and external resources off, the span queue bound and the storage threshold are set as environment values; their effect in a running Phoenix was not checked
11. `scripts/lib/services.sh:85` values are written only where missing or empty, none is printed and `.env` gets mode 600; the programs get `PHOENIX_API_KEY` as a secret and `docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md:1` records Phoenix's difference
12. `docs/setup-guide.md:144` the part on traces gives the start, the first sign-in and the place of the password, how to open a trace and how to delete all traces
13. `Makefile:6` read what `make check` runs; it was not run, as this step has no shell

## Earlier review

1. `docs/research/phoenix-limits-keys-and-cost.rsrch.md:111` not blocking: nothing was run against Phoenix, and no test in the change can show what needs a running image (a cost and a kind per entry, AGT-AC50 and AGT-AC51; the volume writable by the non-root user, the health check and the start-up step in the image; TRC-AC7, the read after a recreate in TRC-AC8, TRC-AC13, TRC-AC14 and TRC-AC21). These need a check on a running service
2. `src/homespeaker/tracing.py:64` not blocking: `urlopen` follows a 301, 302 or 303 answer to a POST as a GET without the body and keeps the `Authorization` header. With a `PHOENIX_URL` that redirects (a proxy from http to https, say), the trace can be lost while the send counts as a success and no DEBUG line says why, and the key goes to the redirect's target
3. `docs/setup-guide.md:181` not blocking: the line on `manage.sh reset` says only that the volume stays. The reset removes `.env` and runs `docker compose down` without the `tracing` profile, so a running `phoenix` is not named. After a new setup the programs get a new key that a Phoenix not yet recreated refuses, and the kept store does not take the new first password once the old one was changed
4. `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md:9` not blocking: its current state still says that a turn's tokens and failure go to Langfuse when its keys are set (AGT-B15), which the change makes false
5. `uv.lock:2` not blocking: the lock file's `revision` goes from 3 to 5, which the change of one dependency does not call for. The gateway image reads this file with uv 0.13 and `--locked` (`config/gateway/Dockerfile`), and nothing in the change shows that build was tried
