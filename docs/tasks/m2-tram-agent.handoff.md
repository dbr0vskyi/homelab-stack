# Hand-off: m2-tram-agent

## Problem

The text agent, the evaluation harness and the tram departures exist apart: `homespeaker ask` cannot answer a tram question, and nothing measures the agent. A failed timetable download is also requested on every query, with a wait of up to 30 seconds. The specs now describe the joined system, the `homespeaker eval` command and the new download rules. This run got no owner answers and no conversation setting (both reached it as unfilled placeholders), so each owner decision stands on its default.

## Gaps closed

- G1: `docs/specs/text-agent.spec.md` (AGT-B28, AGT-B29, AGT-B30)
- G2: `docs/specs/text-agent.spec.md` (AGT-B31, AGT-B32, AGT-B33)
- G3: `docs/specs/tram-departures.spec.md` (TRAM-B35)
- G4: `docs/specs/tram-departures.spec.md` (TRAM-B36, TRAM-B37; TRAM-B27 and TRAM-AC33 rewritten)
- G5: `docs/specs/tram-departures.spec.md` (TRAM-B34, extracted)
- G6: `docs/specs/agent-evaluation.spec.md` (AEV-B1, AEV-B6, AEV-B7, AEV-B9, AEV-B10)
- G7: `docs/specs/agent-evaluation.spec.md` (AEV-B2)
- G8: `docs/specs/agent-evaluation.spec.md` (AEV-B3, AEV-B4, AEV-B5)
- G9: `docs/specs/agent-evaluation.spec.md` (AEV-B12 to AEV-B17)
- G10: `docs/specs/evaluation.spec.md` (EVAL-B31) and `docs/specs/agent-evaluation.spec.md` (AEV-B8)
- G11: `docs/specs/text-agent.spec.md` (AGT-B36) and `docs/specs/agent-evaluation.spec.md` (AEV-B11)
- G12: `docs/specs/overview.spec.md` (SYS-B6)
- G13: `docs/specs/text-agent.spec.md` (AGT-B34, extracted)
- G14: `docs/specs/text-agent.spec.md` (AGT-B35, extracted; AGT-B10, AGT-B12, AGT-AC10 and AGT-AC12 narrowed to agree with it)

## Uncertainties closed

- U1: Assumed: default a, every golden case must pass for `eval` to exit 0 (AEV-B10, threshold 1). If wrong: with a real model one unsteady case makes the command exit 1 although the agent is good enough, and the threshold in AEV-B10 changes
- U2: Assumed: default a, every failed download starts the 10-minute pause, also with no cached copy (TRAM-B36, TRAM-B37). If wrong: on a first start one short network fault leaves the tram tool without a timetable for 10 minutes, and TRAM-B36 gains a condition on a cached copy
- U3: Assumed: default a, a written rule in the spec and in the case file (AEV-B16), with no test and no CODEOWNERS entry. If wrong: an automated change edits a case so that it passes and only the pull request's review can catch it

## Changed documents

- `docs/specs/agent-evaluation.spec.md`: new, prefix AEV. The triage note names `evaluation.spec.md` as owner of G6 to G9; they are a spec of their own because that one measures any function and this one measures this agent, and with them it would have passed its 400-line budget. AEV-B17 and AEV-AC20 allow, beside public stop names, line numbers and headsigns, the one invented instruction that AEV-B13 needs in a tool result, so the fixed data may carry it
- `docs/specs/text-agent.spec.md`: AGT-B28 to AGT-B36 and AGT-AC27 to AGT-AC35 new; AGT-B10, AGT-B12, AGT-AC10 and AGT-AC12 narrowed to replies that are neither refused nor cut off, which AGT-B35 ends without running a tool; rows for the tram spec
- `docs/specs/tram-departures.spec.md`: TRAM-B34 to TRAM-B37 and TRAM-AC42 to TRAM-AC45 new; TRAM-B27 and TRAM-AC33 rewritten
- `docs/specs/evaluation.spec.md`: EVAL-B31 and EVAL-AC31 new
- `docs/specs/overview.spec.md`: Purpose names the new spec; SYS-B6 and SYS-AC6 new

## Decisions

- U1: default taken a (all golden cases must pass)
- U2: default taken a (every failed download starts the pause)
- U3: default taken a (written rule in the spec and the case file)

## Inferred behaviours

- TRAM-B34: read in `src/homespeaker/trams/timetable.py` (lines 29, 225-233) and `src/homespeaker/trams/web.py` (lines 21-46); no test asserts the 30 seconds
- TRAM-B37: what a query answers during the pause, taken from TRAM-B26, TRAM-B29 and TRAM-B30
- AGT-B34: read in `src/homespeaker/instructions.md` (line 4), sent whole by `src/homespeaker/agent.py` (lines 72-80, 153-159); no test asserts the sentence
- AGT-B35: tested in `tests/test_agent.py` (lines 313-337), code in `src/homespeaker/agent.py` (lines 91-100)
- AEV-B5: the task's text, not a numbered criterion (`docs/tasks/m2-tram-agent.task.md`, line 5: a golden case cannot use the timetable or the live feed)
- AEV-B9: criterion 7 asks for a comparison; printing the three results of EVAL-B24, EVAL-B25 and EVAL-B26 comes from the harness
- AEV-B17: the task's text (line 5, no personal data) and triage A6. A6's public names are asked of the fixed data only, because a golden question may name a stop that does not exist and one tool result holds an invented instruction (criterion 9)

## Open questions

- None

## Left to the plan

- The path and name of the golden case file and of the JSON report, and whether `eval` has options for them (U4). Reports hold answers and error texts, so the path stays git-ignored (`evals/reports/`); `write_report` creates no folder and overwrites
- The tram tool's name and argument names, frozen with the golden cases (U5)
- What `eval` prints and how it exits when the `--compare` file or the case file is missing or unreadable, also outside the repository (U6); a bad `--compare` file is worth finding before the paid runs
- Reading and comparing a report with no model or fingerprint (U7): `Report` forbids extra fields and has no defaults, so new required fields refuse earlier reports
- Which Langfuse field marks an evaluation's trace (U8), and the form of the fingerprint
- Runs per case and word limits, weighed against model cost (U9)
- How the fixed data give the unknown stop, the several stops, the empty result, the missing live data and the injected instruction (U10); it needs enough stop names for the suggestions of TRAM-B4
- `--compare` naming the file this run writes: read the earlier report first, or the run is compared with itself and nothing newly fails
- `Sorry, I could not finish that.` (AGT-B35) is six words, so it passes a case whose checks are only word limits and negatives: give every case a check that it fails
- EVAL-B5 allows extra arguments, so no case can expect that no line was passed
- The date tool answers in the `SPEAKER_TIMEZONE` zone (AGT-B20): a golden case expecting a time holds for one zone unless `eval` fixes the zone
- A run's time should be the turn's own, without trace sending, which may wait 5 seconds a turn (AGT-B25)
- A rejected key or an unreachable API fails every run one after another before `eval` exits 1: whether to stop early
- Ctrl-C during `eval` leaves no report; two `eval` runs at once write one report file
- A failed tool result is cut to 200 characters and `UnknownStopError`'s message holds no stop names (`src/homespeaker/agent.py`, lines 31 and 110-112; `src/homespeaker/trams/stops.py`, line 16): the names of AGT-B31 must arrive whole
- A busy stop gives many departures and AGT-B29 gives each; whether the result also names the matched stop (the records hold it, TRAM-B23)
- Whether the instructions tell the model to ask which stop is meant; no criterion asks, and a golden case may depend on it
- An empty stop name from the model; `next_departures` reads `Settings()` itself and its own clock (`board.utc_now`)
- The first tram question on a new machine may wait 30 seconds inside the turn (TRAM-B34)
- The pause's edges: a clock set back after a failure, a data folder that cannot be written, two queries at once, a deleted data folder
- Where the failure time is kept: tests assert that the data folder holds only the database; adding it to the `meta` table and raising `SCHEMA` makes every cached copy count as none after the upgrade
- The 5-second limit: `urlopen`'s timeout does not cover name resolution, and `fetch` also serves the live feed, so TRAM-B18 and TRAM-B33 must still hold
- README: how short the one section is; line 6 lists what works; `evals/README.md` (lines 64-121) shows running the harness only through a script

## Reach

- `src/homespeaker/agent.py` (lines 31, 59-61, 64-140): registers the tools, runs them and cuts a failed result
- `src/homespeaker/cli.py` (lines 46-82, 85-114, 117-132): `ask`, `trams next` and the parser that gets `eval`
- `src/homespeaker/tools.py` (lines 29-79): what the model sees of a tool and how a value or error becomes its result
- `src/homespeaker/records.py` (lines 33-79): the turn records an answer function for the harness maps from
- `src/homespeaker/tracing.py` (lines 50-66, 82-116): `send_trace` takes question, turn and settings only
- `src/homespeaker/trams/board.py` (lines 45-119): the function the tool calls; `load` is given a date, not a time
- `src/homespeaker/trams/live.py` (lines 70-81): uses `fetch_usable`, and so `fetch`
- `src/homespeaker/evaluation/runner.py` (lines 11-31): `run_cases` takes only cases and an answer function
- `tests/test_trams_timetable.py` (lines 165, 194, 247-301, 313-331): assume a request right after a failed download, and a data folder holding only the database
- `tests/test_trams_cli.py` (lines 182-205): requests again right after a failed download
- `tests/test_trams_web.py` (lines 69-97): the same, with no cached copy
- `tests/test_agent.py` (lines 194-211): asserts the date tool is the only tool offered
- `tests/test_tools.py` (lines 139-146): asserts the same
- `tests/test_cli.py` (line 208): replaces `default_tools` with a function of the settings
- `tests/test_tracing.py` (lines 89-110): asserts the exact root attributes of an ordinary turn

## Reading list

- `docs/specs/agent-evaluation.spec.md` (AEV-B1 to AEV-B17): the command, the fixed tools and the golden cases
- `docs/specs/text-agent.spec.md` (AGT-B10, AGT-B12, AGT-B28 to AGT-B36): the tram tool, the reply rules and the trace mark
- `docs/specs/tram-departures.spec.md` (TRAM-B23 to TRAM-B30, TRAM-B34 to TRAM-B37): what the tool calls and the new download rules
- `docs/specs/evaluation.spec.md` (EVAL-B13, EVAL-B17, EVAL-B23 to EVAL-B27, EVAL-B31): the harness the command drives
- `docs/specs/overview.spec.md` (SYS-B6): the README section
- `docs/tasks/m2-tram-agent.triage.md` (lines 22-34): scope and assumptions A1 to A6
- `src/homespeaker/agent.py` (lines 24-188): tool registration, the turn loop and the model call
- `src/homespeaker/cli.py` (lines 16-82, 117-132): exit codes, `ask` and the parser
- `src/homespeaker/tools.py` (lines 29-107): how a function becomes a tool
- `src/homespeaker/clock.py` (lines 10-25): the date tool already takes its own clock
- `src/homespeaker/records.py` (lines 33-79): what a turn returns
- `src/homespeaker/tracing.py` (lines 50-116): where a mark goes
- `src/homespeaker/instructions.md` (lines 1-5): the instructions that are fingerprinted
- `src/homespeaker/settings.py` (lines 65-95): the key, the model, the zone and the data folder
- `src/homespeaker/trams/board.py` (lines 24-119): the records, the notices and the clock
- `src/homespeaker/trams/timetable.py` (lines 29-33, 156-233): the download, its fallback and the cache
- `src/homespeaker/trams/web.py` (lines 21-94): the time limits of a fetch
- `src/homespeaker/trams/stops.py` (lines 12-55): stop matching and suggested names
- `src/homespeaker/evaluation/interface.py` (lines 7-21): the answer function's shape
- `src/homespeaker/evaluation/runner.py` (lines 11-31): how cases are run and errors counted
- `src/homespeaker/evaluation/report.py` (lines 15-145): the report, comparison and verdict
- `src/homespeaker/evaluation/cases.py` (lines 109-117, 246-287): the case format and its loading
- `evals/sample.yaml` (lines 1-27): the case format by example
- `evals/README.md` (lines 64-121): running cases and keeping reports
- `tests/fake_feeds.py` (lines 140-180): the fake web the download tests use
- `tests/test_trams_timetable.py` (lines 247-331): the tests the pause changes
- `tests/test_agent.py` (lines 182-211, 313-337): how tools offered to a turn and unfinished replies are tested
- `tests/test_tracing.py` (lines 40-110): how a sent trace is read in a test
- `tests/test_readme.py` (lines 8-16): how a README rule is tested
- `README.md` (lines 1-36): where the new section goes
