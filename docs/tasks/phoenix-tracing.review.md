# Review: phoenix-tracing

## Findings

1. `docs/research/phoenix-limits-keys-and-cost.rsrch.md:111` not blocking: nothing was run against Phoenix, and no test in the change can show what needs a running image (a cost and a kind per entry, AGT-AC50 and AGT-AC51; the volume writable by the non-root user, the health check and the start-up step in the image; TRC-AC7, the read after a recreate in TRC-AC8, TRC-AC13, TRC-AC14 and TRC-AC21). These need a check on a running service
2. `src/homespeaker/tracing.py:64` not blocking: `urlopen` follows a 301, 302 or 303 answer to a POST as a GET without the body and keeps the `Authorization` header. With a `PHOENIX_URL` that redirects (a proxy from http to https, say), the trace can be lost while the send counts as a success and no DEBUG line says why, and the key goes to the redirect's target
3. `docs/setup-guide.md:181` not blocking: the line on `manage.sh reset` says only that the volume stays. The reset removes `.env` and runs `docker compose down` without the `tracing` profile, so a running `phoenix` is not named. After a new setup the programs get a new key that a Phoenix not yet recreated refuses, and the kept store does not take the new first password once the old one was changed
4. `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md:9` not blocking: its current state still says that a turn's tokens and failure go to Langfuse when its keys are set (AGT-B15), which the change makes false
5. `uv.lock:2` not blocking: the lock file's `revision` goes from 3 to 5, which the change of one dependency does not call for. The gateway image reads this file with uv 0.13 and `--locked` (`config/gateway/Dockerfile`), and nothing in the change shows that build was tried

## Examined


1. `src/homespeaker/tracing.py:146` one trace per turn with question, answer, model calls with model, provider and tokens, tool calls with input and output, stages with times, each with its OpenInference kind; the default address is in `settings.py`; the cost shown by Phoenix rests on the research note and was not run (finding 1)
2. `src/homespeaker/tracing.py:212` a failed model call and the turn's entry get the error status with the redacted cause, and line 235 marks a failed tool call; proved by `tests/test_tracing.py:224` and `tests/test_tracing.py:196`
3. `src/homespeaker/tracing.py:91` without the key `send_trace` returns before anything is built; proved by `tests/test_tracing.py:416`
4. `src/homespeaker/tracing.py:159` the project is `homespeaker-evaluation` for an evaluation and `homespeaker` otherwise; proved by `tests/test_tracing.py:267`
5. `src/homespeaker/tracing.py:98` sending is in a daemon thread joined for at most 5 seconds, errors are caught, and the DEBUG reason holds fixed text, a status or a type name; the callers in `cli.py`, `voice/check.py`, `gateway/turn.py` and `telegram/brain.py` send after or beside the answer; proved by `tests/test_tracing.py:461` and `tests/test_tracing.py:523`
6. `src/homespeaker/tracing.py:168` question, answer, arguments, outputs, tool names and causes pass through `redact`; the bot passes only the message text; no audio is given to the sender; proved by `tests/test_tracing.py:338` and the account test in `tests/test_telegram_bot.py`
7. `tests/test_trace_store.py:314` no tracked file outside the records and tests names Langfuse, which a search of the tree agrees with apart from decision records; old `LANGFUSE_*` lines are ignored by the settings (`src/homespeaker/settings.py:113`)
8. `docker-compose.yml:241` profile `tracing`, pinned non-root tag, 1G and one processor, health check in Python, external volume, Watchtower label, span queue bound; `docs/adr/phoenix-replaces-langfuse.adr.md` names what stays unbounded; `scripts/lib/services.sh:25` creates the volume
9. `docker-compose.yml:251` only `127.0.0.1:6006` is published; `docs/setup-guide.md:220` adds one Serve entry on port 8446 with its removal and no Funnel, and the Tailscale container uses the host's network
10. `docker-compose.yml:255` login on, 30 days retention, telemetry and external resources off, storage blocking above 2 GiB; what Phoenix does with these settings was not run
11. `scripts/lib/services.sh:85` writes the three values only where missing or empty, prints none, sets mode 600; `gateway` and `telegram` get only `PHOENIX_API_KEY` as a secret, and `config/phoenix/start.py` reads Phoenix's three from files, with the difference recorded in `docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`
12. `docs/setup-guide.md:148` the start, the first sign-in with where the password is, opening a trace and deleting all traces are given
13. `Makefile:6` `make check` runs lint, format check, mypy, shell syntax and pytest; it was not run, as this step has no shell
