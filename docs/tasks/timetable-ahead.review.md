# Review: timetable-ahead

## Findings

1. `docs/specs/voice-gateway.spec.md:227` not blocking: GATE-B30 to GATE-B32, GATE-AC30 to GATE-AC32 and two `Depends on` rows are added for how the gateway already stops with its turns, which this change does not alter or make false. By `documents.rule.md` rule 6 this is a collateral spec edit that should be reported as such.
2. `tests/test_gateway_timetable_ahead.py:833` not blocking: the AHEAD-AC15 test stops the gateway while `fetch` is held, before any part of a database is written (the AHEAD-AC14 case that holds `_build` also holds it before it runs). No test shows that a stop with a half-built database leaves the cached copy whole. The code builds in a temporary folder and moves the file over (`src/homespeaker/trams/timetable.py:364`).
3. `tests/test_gateway_timetable_ahead.py:142` not blocking: `lines` counts only records of the `homespeaker.gateway.timetable_ahead` logger, so the tests of "one WARNING line" would still pass if `load`, `fetch` or a library wrote a second warning for the same failure. None does in the code read.
4. `docs/specs/background-timetable-download.spec.md:83` not blocking: no test asks for departures while a background download is under way, so this example of AHEAD-B8 is unproven. TRAM-B42, which it cites, speaks of two runs of the program, while here both downloads run in one.

## Examined


1. `src/homespeaker/gateway/service.py:376` the download task starts beside the connection task once the models are loaded and is not awaited before connecting; `tests/test_gateway_timetable_ahead.py:154` and `:707` show the request at the start, with the speaker off too
2. `src/homespeaker/gateway/timetable_ahead.py:67` nothing is requested when a copy of today is cached; `tests/test_gateway_timetable_ahead.py:167` and `:662` show it
3. `src/homespeaker/gateway/timetable_ahead.py:64` a date later than the start date is due from 00:05 Warsaw wall-clock time; `tests/test_gateway_timetable_ahead.py:194` covers an ordinary night and the dates around both clock changes
4. `src/homespeaker/gateway/timetable_ahead.py:92` the pause after the first failure of a date, one hour after later ones, and the cache check that ends the retries; `tests/test_gateway_timetable_ahead.py:223`, `:259`, `:276` and `:302` show these
5. `src/homespeaker/gateway/timetable_ahead.py:66` `busy` is asked before each start with no await between it and the thread start; it covers a turn and the 10 seconds after `listen` (`src/homespeaker/gateway/follow_up.py:67`), which is longer than the largest pause of 5 seconds plus the paced audio; `tests/test_gateway_timetable_ahead.py:504`, `:531`, `:555` and `:677` show it
6. `src/homespeaker/gateway/timetable_ahead.py:122` the download runs in its own thread, so turns do not wait for it; `tests/test_gateway_timetable_ahead.py:723` answers a turn while `fetch` is held
7. `src/homespeaker/gateway/timetable_ahead.py:80` one WARNING with the error type, for listed errors through `on_failure` and unlisted ones caught in the thread; `load`, `fetch` log nothing of their own; `tests/test_gateway_timetable_ahead.py:348`, `:376`, `:746` and `:774` show it
8. `src/homespeaker/gateway/timetable_ahead.py:122` the thread is a daemon, the awaiting task is cancelled at a stop (`src/homespeaker/gateway/service.py:389`), and the database is built aside and moved in one step (`src/homespeaker/trams/timetable.py:368`); `tests/test_gateway_timetable_ahead.py:795` and `:816` show the stop, see findings 2
9. `tests/test_gateway_timetable_ahead.py:451` departures asked for after a background download of the same date make no second timetable request
