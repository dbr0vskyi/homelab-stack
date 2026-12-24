---
task: timetable-ahead
complexity: complex
status: planned
specs: [docs/specs/background-timetable-download.spec.md, docs/specs/voice-gateway.spec.md, docs/specs/tram-timetable.spec.md]
---

# Plan: the day's tram timetable before anybody asks

## 0. Hand-off

- Triage note: `docs/tasks/timetable-ahead.triage.md`; hand-off: `docs/tasks/timetable-ahead.handoff.md`
- Specs read: the three of the front matter. Decision record read: `docs/adr/gateway-bounds-its-own-memory.adr.md` (kept: one background download at a time, built row by row as today).
- Why this design: one loop in the gateway looks once a second at the clock and starts `load` in a daemon thread when a download is due. It computes no long sleep, so clock changes, a clock set after boot, a copy from another program, a pause and a turn under way are all conditions of one check. A daemon thread is what a stop does not wait for (`asyncio.to_thread` would be waited for).
- Complexity: four phases, more than six test rows, two heavy phases.
- Opened beyond the reading list: `tests/conftest.py` and `tests/fake_feeds.py` (blocked web, `FakeWeb`), `tests/test_gateway_follow_up.py` (helpers), a search of `tests/` for who runs the whole gateway, `src/homespeaker/clock.py` (`utc_now`), `README.md` and a search of `docs/setup-guide.md` (documents to update), `Makefile` and `tempergraph.commands.json` (commands), the decision record above.

### Design

**`src/homespeaker/trams/timetable.py`** (what `load` tells; its download, limits, pause and database stay)

- `load(data_dir, today, clock=_utc_now, *, on_failure: Callable[[Exception], None] | None = None)`: the existing `except` branch also calls `on_failure(error)`. A success and a held-back call do not call it; an error the branch does not list passes through as now.
- `held_back(data_dir: Path, now: datetime) -> bool` replaces the private `_held_back`; `load` uses it.
- `is_cached(data_dir: Path, day: date) -> bool`: whether the usable copy was downloaded on `day`.

**New `src/homespeaker/gateway/timetable_ahead.py`**

- `async def keep_timetable_ahead(data_dir: Path, *, busy: Callable[[], bool], clock: Callable[[], datetime] = utc_now, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None`, running until cancelled. `TICK_SECONDS = 1.0`, `FIRST_OF_DAY = time(0, 5)`, `LATER_RETRY = timedelta(hours=1)`; `PAUSE` and `WARSAW` come from `timetable.py`.
- State: `started_on` (Warsaw date at the start), `failed_at: datetime | None`, `failures: int`.
- A download is due when all hold, asked in this order: today (Warsaw, of `clock()`) is `started_on` or the Warsaw time is at least `FIRST_OF_DAY`; not (`failed_at` is of today and `timedelta() <= now - failed_at < delay`), with `delay` `PAUSE` after one failure and `LATER_RETRY` after more (a clock set back holds nothing, as in `held_back`); not `busy()`; not `is_cached(data_dir, today)`; not `held_back(data_dir, now)`.
- A due download is awaited, so only one is ever under way. It is a `threading.Thread(daemon=True, name="timetable-ahead")` that calls `load(data_dir, today, clock=clock, on_failure=errors.append)` and hands the first error, or `None`, to a future through `loop.call_soon_threadsafe`. `TimetableUnavailableError` is ignored there (a failure is already in `errors`; a held-back call has none). Every other exception is that error. `call_soon_threadsafe` is under `suppress(RuntimeError)` (closed loop), and a cancelled future is left alone, as in `Notes._check`.
- Any exception of a check or of starting the thread is a failure too, so the loop never ends and never warns every second.
- On a failure: `logger.warning("The background timetable download failed: %s", type(error).__name__)`; with `now = clock()`, `failures` is one more when `failed_at` is of the same Warsaw date, else 1; `failed_at = now`.
- With no error and `is_cached(data_dir, today)`: `logger.info("A tram timetable is ready")`. With neither (another run's pause began in between) nothing is logged or counted.

**`src/homespeaker/gateway/follow_up.py`**: `FollowUps(device, settings, clock: Callable[[], float] = time.monotonic)`, `LISTEN_SECONDS = 10.0`; `ask` notes the time where it sets `_asked`; a property `listening` is `_asked` and `clock() - asked time < LISTEN_SECONDS`. `take_asked` is unchanged, so a late follow-up turn is still answered (FUP-B5).

**`src/homespeaker/gateway/service.py`**

- `GatewayService` hands its `clock` to `FollowUps` and gets a property `is_serving`: `_turn is not None` or `follow_ups.listening`. A `say` command that still waits for its turn does not count.
- `run`: beside the `connection` task, after the models are loaded, make a task of `keep_timetable_ahead(settings.data_dir, busy=...)`, reading `is_serving` from a local name that mypy knows is not `None`. It goes into `tasks`, so the `finally` cancels it right after `stop_turn`, and not into the `asyncio.wait`, so its end never ends the gateway. A refused start, a failed model load and a stop during the load start none; the health check is as before.

**Tests**

- New `tests/test_gateway_timetable_ahead.py`, with `FakeWeb` and made-up feeds. A fake time object is the loop's `clock` and `sleep`: `sleep` counts its calls and yields; a helper waits for two more calls, so a "not before" is asserted after the loop has looked at the new time. A download is held with a `threading.Event` with a timeout (replace `homespeaker.trams.timetable.fetch`, or `_build` for "still being made"); the test releases it and joins the threads named `timetable-ahead`.
- AHEAD-AC3: an ordinary night, and both 00:05s around each clock change (the change date and the day after), 29 March and 25 October 2026.
- AHEAD-AC8: `gateway(claude, clock=...)` of `tests/fake_device.py` with `offer_listen`, and the loop given `busy=lambda: rig.service.is_serving`; cover a turn, a `say` turn, the 10 seconds, a follow-up turn and a lost connection.
- AHEAD-AC10: one error `load` lists (a file that is no zip) and one it does not (a `fetch` that raises `ZeroDivisionError`).
- `Fakes` in `tests/test_gateway_command.py` replaces `service.keep_timetable_ahead` with a coroutine that returns at once, so no other whole-gateway test downloads; the one test there that uses `gateway_env` without `Fakes` does the same. The new file's whole-gateway tests (AC1, AC9, AC10, AC11, AC14, AC15) set the real function back.
- GATE-AC30 to GATE-AC32 go in `tests/test_gateway_command.py`; they guard what the gateway does today (GATE-B30 to GATE-B32), so their rows carry `Guard` text. The idle SIGTERM test gets `# GATE-AC32`; add SIGINT and a stop while the models load (hold `load_gate` until the control socket is gone). For GATE-AC31 hold the model call until the socket is gone, then release it; `phoenix` comes from `tests/test_gateway_tracing.py`.
- Each test has its ids directly above `def`, below decorators, written in full with the task's number (`# AHEAD-AC1, AC 1`); the one that proves AC 9 has `# TRAM-AC34, AC 9`. Run the new tests 10 times in a row before reporting them.
- Run `make fix`, then `make check`. `make check` runs every test, so no test that pins an edited spec or file is left out.

### Detail rows and lines left to the plan

- U4, a temporary folder of a stopped download: no code. Python removes a `TemporaryDirectory` at a normal exit, `load` never reads one, and no behaviour asks for more (R11).
- U5: no INFO line when today's copy was already there; AHEAD-B12 is about a download that put one (R10).
- U6, midnight: `load` gets the Warsaw date at which the download begins; a retry pending at midnight is dropped for the 00:05 one; one under way runs on, and its failure counts for the date on which it fails (R3, R4).
- U7: `tram-timetable.spec.md` stays; the `WHEN` sentence of TRAM-B27 stays true and its heading is a short name.
- U8: the `Fakes` replacement and the injected `clock` and `sleep` (Tests above).
- Criterion ids in tests: Tests above. Daemon thread: R11. Telling a held-back call from a failure: `on_failure` and `held_back` (R5, R9). An error `load` does not list: the loop's own retry times (R4).
- Refused start, health check, download after the models: the `run` item above (R1, R7). Two downloads due at once: one loop, one request (R3).
- A tram question during a background download: its own download, as today; nothing to build (TRAM-B42).
- A `say` command waiting for its turn: not a turn (R6). A restart: the count starts anew and the pause holds through its file (R4, R5).
- An older database layout: not cached, so downloaded (R1). A data folder that takes no new file: `load` reports the `OSError`, warned and retried, no request (R4, R9).
- A clock set after the start: read every second (R3). A stop waiting for a turn's own download: GATE-B31 as today, 30 seconds within the 45 of the service (R13).
- Reach: `connection.py`, `cli.py`, `board.py`, `tool.py`, `web.py`, `store.py` and `docker-compose.yml` need no change.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A gateway that starts with no timetable of today's Warsaw date cached downloads it into the data folder unasked, also with the speaker off | AHEAD-B1, AHEAD-AC1 |
| R2 | AC 2 | With today's copy cached, whoever downloaded it, no background download starts | AHEAD-B3, AHEAD-AC2 |
| R3 | AC 3 | A running gateway downloads each new date's timetable at 00:05 of Europe/Warsaw, also over both clock changes | AHEAD-B2, AHEAD-AC3 |
| R4 | AC 4 | After the first failure of a date the next try is one pause later; after each further one, an hour later | AHEAD-B4, AHEAD-B5, AHEAD-AC4, AHEAD-AC5 |
| R5 | AC 4 | Tries end once the date's copy is there, also from another program; a held-back download starts when the pause is over | AHEAD-B3, AHEAD-B6, AHEAD-AC6, AHEAD-AC7 |
| R6 | AC 5 | No download starts during a turn or in the 10 seconds after a request to listen; a due one starts afterwards | AHEAD-B7, AHEAD-AC8 |
| R7 | AC 1, AC 6 | Neither the connection nor a turn that asks nothing about trams waits for a download | AHEAD-B8, AHEAD-AC9 |
| R8 | AC 7 | After a failure of any kind the gateway runs on, connected and healthy, and speaks nothing about it | AHEAD-B9, AHEAD-B10, AHEAD-AC10, AHEAD-AC11 |
| R9 | AC 7 | Each failure writes one WARNING line naming the error's kind, also with an earlier copy; a held-back download writes none | AHEAD-B11, AHEAD-AC12 |
| R10 | AC 1 | A download that put a timetable into the folder writes one INFO line that one is ready | AHEAD-B12, AHEAD-AC13 |
| R11 | AC 8 | SIGTERM or SIGINT ends the command without waiting for a download, and no half-written timetable is left to read | AHEAD-B13, AHEAD-B14, AHEAD-AC14, AHEAD-AC15 |
| R12 | AC 9 | Departures asked for after a background download of the same date request no timetable | TRAM-B28, TRAM-AC34 |
| R13 | AC 8 | A stop still ends the turn under way, waits for what turns do and exits 0, proven by tests | GATE-B30, GATE-B31, GATE-B32, GATE-AC30, GATE-AC31, GATE-AC32 |

## 2. Phases

### Phase 1: What the timetable tells its caller

Goal: `load` reports the error of each failed download, and a caller can ask whether downloads are held back and whether a date's copy is cached, with the download, its limits, the pause and the database unchanged (R5, R9).
Weight: light

### Phase 2: The background loop

Goal: `keep_timetable_ahead` downloads at its start and at 00:05, retries after failures, waits for the pause and for `busy`, and logs each outcome (R1 to R6, R8 to R10, R12).
Weight: heavy (many-tests)

### Phase 3: The gateway runs it

Goal: the running gateway starts the loop once its models are loaded, holds it back while somebody is served, is never held up or harmed by it and stops without waiting for it, and the other whole-gateway tests download nothing (R1, R6 to R9, R11).
Weight: heavy (many-tests)

### Phase 4: The stop rules of the gateway

Goal: tests prove what a stop does with a turn, with what turns still do and with the exit code, with no change of code (R13).
Weight: light

## 3. Verification

- `uv run pytest`
- `make check`

## 4. Docs to update

- None: discovery wrote the new behaviour into the specs, and what `README.md`, the setup guide and `tram-timetable.spec.md` say about the download stays true.
