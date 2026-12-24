# Triage: timetable-ahead

## Task

Source: `docs/tasks/timetable-ahead.task.md`. The voice gateway downloads the day's tram timetable in the background, at its start and soon after midnight, so that a tram question finds it ready.

The task also sets limits that later steps keep:

- Use `homespeaker.trams.timetable.load`; the download, its time limits, the pause after a failure and the database stay as they are.
- Do not change `src/homespeaker/brain/`, `src/homespeaker/telegram/`, `src/homespeaker/voice/`, the tram tool, any prompt file, any file under `evals/`, `tests/test_trams_speed.py` or the firmware. No new setting and no new dependency.
- The background download is described in a new spec, `docs/specs/background-timetable-download.spec.md`. `tram-timetable.spec.md` and `voice-gateway.spec.md` stay as they are, save where they become false. An old behaviour is reworded only where this change makes it false.
- Tests never touch the network and wait for no real clock. Each criterion of a spec that the change adds or rewords, and each old criterion of a behaviour whose words change, has a test that is not skipped, with the id written out in full in a comment directly above the `def` line, below any decorator.
- Public repository: no names of hosts, users or people, and no hint at where the home is.
- Run the formatter and `make check` before the code is handed over. `tests/test_trams_speed.py` can fail when the machine is busy.

The task reports a measurement on a Mac, with no download: building the database from 454,386 stop times takes 1.5 seconds of one processor, and in a thread it delayed a 20 ms task by 10 ms at most, so a thread is enough.

## Acceptance criteria

1. A gateway that starts without a timetable of the current Warsaw date in its data folder downloads it with no question asked, and connects to the speaker without waiting for it.
2. A gateway that starts with a timetable of the current Warsaw date requests nothing.
3. A running gateway downloads the new day's timetable five minutes after midnight of Europe/Warsaw, also on the two dates on which the clocks change.
4. After one failed download the gateway tries again when the pause of TRAM-B36 is over; after two or more in a row it tries once an hour; it stops trying for that date once a timetable of it is in the folder, also when another program put it there.
5. No background download begins during a turn or while the gateway listens for a follow-up; one that was due begins after it.
6. A turn that asks nothing about trams and begins during a background download is answered without waiting for the download.
7. A failure of a background download, of any kind, leaves the gateway running, connected and healthy, is not spoken, and is one WARNING line that names its kind.
8. A gateway that is told to stop during a background download ends without waiting for it, and no half-written timetable is ever read.
9. A tram question asked after a background download of the same date requests no timetable.

## Intent

- Goal: the first tram question of a day is answered without waiting for the timetable to be downloaded and built
- In scope: a background download by the voice gateway at its start and at 00:05 Europe/Warsaw; retries after a failure; holding a download back while somebody is served; keeping failures and a stop harmless; the new spec
- Out of scope: a download started by the brain or the Telegram bot; a setting that turns the download off; a change to the download, its time limits, its pause or the database; the tram tool, the second hearing and prompts; fetching the live feed ahead; a separate process
- Assumptions:
  - A1: every turn the device starts counts as a turn for criterion 5, a `say` turn included. If wrong: a download may begin while a text is spoken, and the behaviour that holds it back is rewritten
  - A2: the download does not depend on the speaker: it runs also while the gateway is not connected. If wrong: a gateway with no speaker makes requests that are not wanted, and the start behaviour gains a condition
  - A3: a tram question asked while the background download still runs may make a download of its own, as `load` does today. If wrong: a shared download is needed, which changes how `load` is used and the tram tool's wait
  - A4: criterion 5 limits only when a download begins; one that has begun goes on, database building included, while a turn runs. If wrong: a running download must be paused or cancelled

## Existing documents

- `docs/specs/tram-timetable.spec.md`: download on the first query of a day (TRAM-B27), no second request on the same date (TRAM-B28), fallback to the earlier copy (TRAM-B29), time limits (TRAM-B34, TRAM-B35), the pause of 10 minutes in every run (TRAM-B36), no half-written read while another run replaces or downloads (TRAM-B42), busiest stops from the cached copy (TRAM-B52). Says nothing about a download that nobody asked for
- `docs/specs/voice-gateway.spec.md`: the gateway's connection, health check (GATE-B18), `say`, control socket and service. Says nothing about downloads, midnight or how the gateway stops
- `docs/specs/tram-departures.spec.md`: what a query answers, also when a download is held back or no timetable is there (TRAM-B26, TRAM-B37)
- `docs/specs/follow-up-turn.spec.md`: when the gateway asks the speaker to listen again (FUP-B1 to FUP-B4) and what a follow-up turn is
- `docs/specs/speaker-voice.spec.md`: the speaker starts the follow-up turn after the answer and the pause (SPK-B28), and may drop it, for example on mute (SPK-B30)
- `docs/specs/second-hearing.spec.md`: reads the cached timetable and never downloads (HEAR-B5)
- `docs/specs/settings.spec.md`: the data folder `SPEAKER_DATA_DIR` (CFG-B2)

## Uncertainties

- U1 failures: does a download that a tram question made and that failed count among the failures "after one" and "in a row" of criterion 4, or only the gateway's own background tries? Shapes the retry behaviour: when the next try is and when the hourly rhythm begins. Route: owner
- U2 existing behaviour: how does the gateway learn the kind of a failure (criterion 7) through `load`? `load` in `src/homespeaker/trams/timetable.py` returns the earlier copy marked `may_be_out_of_date` and drops the error; only with no copy is the error the cause of `TimetableUnavailableError`; a held-back call looks the same as a failed one; some errors pass through `load` uncaught. `timetable.py` is not on the task's list of files not to change. Shapes what the WARNING line says and whether `load` may report more than it does. Route: code
- U3 life cycle: when does "the gateway listens for a follow-up" end if the speaker drops the follow-up turn? `FollowUps` in `src/homespeaker/gateway/follow_up.py` remembers that it asked until the next turn or a lost connection, and SPK-B30 lets the speaker start none without telling the gateway. Shapes the behaviour that holds a download back: taken literally, a muted speaker could hold it back for hours. Route: code
- U4 side effects: a stop during a download can leave the temporary folder that `_download` makes in the data folder. Detail whether anything removes it. Route: plan
- U5 data: is "a timetable is ready" logged at INFO also when today's copy was already there, at a start or because another program put it there? Detail of the log. Route: plan
- U6 limits: a download that begins before midnight and ends after it, or one still held back at midnight. Detail: which date `load` is given and which try is dropped. Route: plan
- U7 terms: does the heading of TRAM-B27, "The first query of a day downloads the timetable", and the Purpose of that spec become false enough to reword? The `WHEN` sentence stays true. Detail of the spec edit; a reworded behaviour needs its criterion's test. Route: plan
- U8 dependencies: the tests of `tests/test_gateway_command.py` run the whole gateway, so they would start a background download unless it is replaced. Detail of the test set-up and of the clock that tests control. Route: plan

## Gaps

- G1 spec gap: the gateway fetches the day's timetable unasked, at its start without delaying it and five minutes after each Warsaw midnight. Owner: none yet, the task names `docs/specs/background-timetable-download.spec.md`. Searched `docs/specs/` for "timetable", "midnight", "Europe/Warsaw": only query-driven downloads. Findable
- G2 spec gap: retrying an unasked download after failures, until today's timetable is there or the day ends. Owner: `docs/specs/background-timetable-download.spec.md`. TRAM-B36 states only the pause, for queries; no spec states a retry. Findable
- G3 spec gap: holding background work back while a turn runs or a follow-up is listened for, and turns not waiting for it. Owner: `docs/specs/background-timetable-download.spec.md`. Searched `docs/specs/` for "background", "follow-up": no rule on other work. Findable
- G4 spec gap: an unasked download harms nothing: failure leaves the gateway running and healthy and is logged once, a stop does not wait for it and no half-written copy is read afterwards. Owner: `docs/specs/background-timetable-download.spec.md`. TRAM-B42 covers reads during a replacement only, GATE-B18 the health check only. Findable
- G5 existing behaviour: how the gateway stops: on SIGTERM or SIGINT it closes the turn under way, waits for what its turns still do and exits 0 (`run` and `close` in `src/homespeaker/gateway/service.py`). Owner: `docs/specs/voice-gateway.spec.md`. Searched `docs/specs/` for "SIGTERM", "SIGINT", "told to stop": only the bot's stop. Findable
- G6 spec update: a query after a download of the same date requests nothing. `docs/specs/tram-timetable.spec.md` states it. Covered by TRAM-B28 and TRAM-AC34
- G7 spec update: a failed download pauses further ones in every run. `docs/specs/tram-timetable.spec.md` states it. Covered by TRAM-B36 and TRAM-AC44

## Owner decisions

- U1: After a tram question's own download has failed, does that failure count towards the gateway's "one failure, then once an hour" rhythm?
  - Options: a) no, only the gateway's background tries are counted, and it waits out any pause before it tries; b) yes, every failed download of that date counts, whoever made it
  - Default: a
  - If wrong: after failures that questions met, the gateway tries again after 10 minutes where an hour was wanted, so the city's server gets a few more requests

## Route

- Deliver: code
- Route: discovery
