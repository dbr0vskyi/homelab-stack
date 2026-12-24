# Hand-off: timetable-ahead

## Problem

The first tram question of a day waits while the timetable is downloaded and built. The voice gateway is to do that in the background, at its start and at 00:05 Europe/Warsaw, to try again after failures, to start nothing while somebody is served and never to be harmed by it.

## Gaps closed

- G1: `docs/specs/timetable-ahead.spec.md` (AHEAD-B1, AHEAD-B2, AHEAD-B3, AHEAD-B12)
- G2: `docs/specs/timetable-ahead.spec.md` (AHEAD-B3, AHEAD-B4, AHEAD-B5, AHEAD-B6)
- G3: `docs/specs/timetable-ahead.spec.md` (AHEAD-B7, AHEAD-B8)
- G4: `docs/specs/timetable-ahead.spec.md` (AHEAD-B9, AHEAD-B10, AHEAD-B11, AHEAD-B13, AHEAD-B14)
- G5: `docs/specs/voice-gateway.spec.md` (GATE-B30, GATE-B31, GATE-B32)
- G6: `docs/specs/tram-timetable.spec.md` already states it (TRAM-B28, TRAM-AC34); no change. It also answers acceptance criterion 9
- G7: `docs/specs/tram-timetable.spec.md` already states it (TRAM-B36, TRAM-AC44); no change

## Uncertainties closed

- U1: Assumed: only the gateway's background downloads count towards "one failure, then once an hour", and it waits out a pause from any failure before it starts one (AHEAD-B4, AHEAD-B5, AHEAD-B6). This is option a, the default; the run made no pause, so the owner was not asked. If wrong: after failures that tram questions met, the gateway asks the city's server after 10 minutes where an hour was wanted
- U2: Answered: not in every case through `load` as it is. With no cached copy the error is the cause of `TimetableUnavailableError`; with an earlier copy `load` returns it marked out of date and drops the error; a held-back call gives the same two results with no cause; errors that `load` does not list pass through and record no pause (`src/homespeaker/trams/timetable.py`, lines 235-300). The task keeps the download, its time limits, the pause and the database unchanged and does not list `timetable.py` among the files not to change (`docs/tasks/timetable-ahead.task.md`, lines 14-15), so `load` may be made to report more. AHEAD-B11 asks for the kind in every case; how the gateway gets it is the plan's. The gateway's other warnings name an error by its type (`src/homespeaker/gateway/service.py`, line 270)
- U3: Assumed: the gateway listens for a follow-up from its request to listen until a turn starts, the connection is lost or 10 seconds have passed (AHEAD-B7). No file states an end: the gateway remembers that it asked until the next turn or a lost connection (`src/homespeaker/gateway/follow_up.py`, lines 47-71; `src/homespeaker/gateway/service.py`, lines 142 and 195), and the speaker may start no follow-up turn without telling it (SPK-B30). A follow-up turn that is due starts when the speech has played and a pause of at most 5 seconds has passed (SPK-B28; `src/homespeaker/settings.py`, line 205), and the gateway is only about a quarter of a second ahead of the playing when it has sent the answer (`src/homespeaker/gateway/pacing.py`, lines 16-17). Only the holding back ends: a late follow-up turn is answered as before (FUP-B5, GATE-B13). If wrong: a download may start beside a follow-up turn that comes later than 10 seconds, which that turn does not wait for; the other reading would hold the timetable back for hours behind a muted speaker

## Changed documents

- `docs/specs/timetable-ahead.spec.md`: new
- `docs/specs/voice-gateway.spec.md`: GATE-B30 to GATE-B32, GATE-AC30 to GATE-AC32 and two `Depends on` rows; no existing behaviour reworded
- `docs/specs/overview.spec.md`: its Purpose names the new spec

## Decisions

- U1: default taken a
- The new spec has the file name that the task gives; its title and the prefix `AHEAD` name the capability (see Open questions)
- `tram-timetable.spec.md` is not edited: every behaviour there stays true with a download that no question asked for

## Inferred behaviours

- AHEAD-B6: criterion 4 names the pause only after a failure. That it holds the start and 00:05 downloads too comes from `load`, which holds back any caller (`src/homespeaker/trams/timetable.py`, lines 248-249 and 303-311; TRAM-B36), and from the default of U1
- AHEAD-B4 and AHEAD-B5, "since it started": read; no count of failures is stored, only the time of the last one (`src/homespeaker/trams/timetable.py`, lines 32-35 and 274)
- AHEAD-B12: the task's text asks for the line (`docs/tasks/timetable-ahead.task.md`, line 10), no acceptance criterion does
- AHEAD-B1 and AHEAD-B2, the scenarios with the speaker switched off: triage assumption A2
- AHEAD-B7, "a `say` turn included": triage assumption A1
- AHEAD-B8, the scenarios "the download goes on" and departures asked for in a turn: triage assumptions A4 and A3
- GATE-B30: read (`src/homespeaker/gateway/service.py`, lines 371-377; `src/homespeaker/gateway/turn.py`, lines 242-250 and 509-519)
- GATE-B31: read (`src/homespeaker/gateway/service.py`, lines 240-270; `src/homespeaker/gateway/turn.py`, lines 283-320; `src/homespeaker/unanswered/notes.py`, lines 127-138 for the dropped checks)
- GATE-B32: tested for SIGTERM on an idle gateway (`tests/test_gateway_command.py`, lines 134-158); read for SIGINT and for a stop while the models load (`src/homespeaker/gateway/service.py`, lines 61, 345-358)

## Open questions

- The new spec's file name. The task asks for `docs/specs/timetable-ahead.spec.md` (`docs/tasks/timetable-ahead.task.md`, line 19). That name is also the task id, which `.claude/rules/temperspec/spec.rule.md` forbids in a spec's file name, and the check `ts-dis-specname` fails it. This step cannot delete or move a file. Options: a) keep the task's name and have the check waived; b) rename the file to `docs/specs/background-timetable-download.spec.md`, after its title, and change the path in `docs/specs/overview.spec.md` and in this hand-off. Until answered: a

## Left to the plan

- Each of AHEAD-AC1 to AHEAD-AC15 and GATE-AC30 to GATE-AC32 needs a test with its id above the `def`. Only the idle SIGTERM case of GATE-AC32 has a test today, with no label; none was found for SIGINT, a stop during a turn or a stop while the models load
- A stopping program waits for the threads of `asyncio.to_thread`, so a `load` run that way would hold up the exit (AHEAD-B13); the checks use a daemon thread for this reason (`src/homespeaker/unanswered/notes.py`, lines 159-185)
- With a copy cached, `load` gives a held-back call and a failed download the same result, and the end of the pause is known only inside it (`src/homespeaker/trams/timetable.py`, lines 248-249 and 293-311); AHEAD-B4 to AHEAD-B6 and AHEAD-B11 need the two told apart
- An error that `load` does not list writes no record, so no pause holds back departures asked for after it; the gateway still waits as AHEAD-B4 says
- A download must not begin for a start that is refused (a missing setting, a gateway already running: GATE-AC1; `src/homespeaker/gateway/service.py`, lines 331-342), and must not delay the health check while the models load
- Whether the download at the start begins before the models are loaded, and what a start that then fails for its models does with it
- Two background downloads due at once, such as a held-back one and the 00:05 one: how many requests are made
- A tram question during a background download makes a download of its own (A3); TRAM-B42 keeps each read whole
- Whether a `say` command that waits for the speaker to start its turn counts as a turn already (`src/homespeaker/gateway/service.py`, lines 209-216)
- A restart starts the count of failures anew, while the pause survives it
- A cached copy with an older database layout counts as none (`src/homespeaker/trams/timetable.py`, lines 330-341), so the first start after an upgrade downloads
- A data folder that takes no new file gets no request and counts as a failure (`src/homespeaker/trams/timetable.py`, lines 345-350)
- A system clock that is set after the start (network time after a boot) moves the moment of 00:05
- A stop waits for a turn whose tram question is downloading (GATE-B31); the download has 30 seconds, the service's grace period is 45 (`docker-compose.yml`, line 333)
- Whether anything removes the temporary folder that a stopped download leaves in the data folder (U4; `src/homespeaker/trams/timetable.py`, line 350)
- Whether the INFO line of AHEAD-B12 is also written when today's copy was already there (U5)
- A download that begins before midnight and ends after it, or is still held back at midnight: which date `load` is given (it stores that date, `src/homespeaker/trams/timetable.py`, line 365) and which download is dropped (U6)
- Whether the heading of TRAM-B27 or the Purpose of `tram-timetable.spec.md` became false enough to reword (U7); a reworded behaviour needs its criterion's test
- The tests of `tests/test_gateway_command.py` run the whole gateway, so they would start a download unless it is replaced; tests need a clock they control and wait for no real one (U8)

## Reach

- `src/homespeaker/gateway/service.py` (lines 129-198, 240-270, 314-385): knows whether a turn runs and whether one was asked for, and starts and stops everything the gateway runs
- `src/homespeaker/gateway/follow_up.py` (lines 32-71): asks the speaker to listen and remembers that it did
- `src/homespeaker/gateway/connection.py` (lines 86-131): a lost connection ends the wait for a follow-up turn
- `src/homespeaker/cli.py` (lines 578-595): checks the settings and calls `run`
- `src/homespeaker/trams/board.py` (lines 107-108, 187-198): the query calls `load`; the busiest stops read the cached copy
- `src/homespeaker/trams/tool.py` (lines 100-114): catches the error of `load`
- `src/homespeaker/trams/web.py` (lines 28-76): fetches under `load`, in a daemon thread of its own
- `src/homespeaker/unanswered/store.py` (lines 172-189): `tidied`, the other periodic work of `run`
- `docker-compose.yml` (lines 321-355, 427-438): the data folder shared with the brain, the grace period and the health check

## Reading list

- `docs/specs/timetable-ahead.spec.md` (AHEAD-B1 to AHEAD-B14, AHEAD-AC1 to AHEAD-AC15): the behaviours to build and test
- `docs/specs/voice-gateway.spec.md` (GATE-B18, GATE-B30 to GATE-B32, GATE-AC30 to GATE-AC32): the health check and the stop rules that need tests
- `docs/specs/tram-timetable.spec.md` (TRAM-B27, TRAM-B28, TRAM-B36, TRAM-B42): the rules of `load` that the gateway relies on
- `docs/tasks/timetable-ahead.triage.md` (lines 30-39, 72-77): intent, assumptions A1 to A4 and the owner decision
- `docs/tasks/timetable-ahead.task.md` (lines 12-22): the limits the change keeps
- `src/homespeaker/trams/timetable.py` (lines 32-39, 235-354): `load`, its pause, its record and the date it stores
- `src/homespeaker/trams/web.py` (lines 28-76): the fetch and its time limits
- `src/homespeaker/gateway/service.py` (lines 104-198, 240-270, 314-385): the state of turns, `close` and `run`
- `src/homespeaker/gateway/follow_up.py` (lines 32-71): where the request to listen is made
- `src/homespeaker/gateway/turn.py` (lines 242-250, 283-320, 434-451): how a turn ends, settles and asks to listen
- `src/homespeaker/gateway/connection.py` (lines 86-131): a loop with a replaceable `sleep`
- `src/homespeaker/unanswered/notes.py` (lines 159-185): work in a daemon thread that a stop does not wait for
- `tests/test_gateway_command.py` (lines 60-158): the fakes that run the whole gateway and the stop test
- `tests/fake_device.py` (lines 70-135, 185-200): the fake speaker and its `listen` action
- `tests/test_trams_timetable.py` (lines 95-120, 250-260, 345-466): the fake web, the clocks and the tests of the pause
- `docker-compose.yml` (lines 321-355): the data folder, the grace period and the health check
