# Triage: tram-line-not-served

## Task

`docs/tasks/tram-line-not-served.task.md` (issue 25): the tram departures tool tells a line that never stops at a stop apart from a line with no tram in the next 60 minutes, and in the first case also gives the next trams of the other lines.

## Acceptance criteria

1. When the model asks the tool for a stop and a line that never stops there, the result holds the message above, with that line and that stop's name, and the next departures of all lines at that stop, in the same form as when no line is given.
2. When the line stops there but has no departure in the next 60 minutes, the result is the same as today and holds no departure of another line. This is shown for a line that runs only on other dates, for one whose next tram is later, and for one whose trips all end at the stop.
3. When the line has departures in the next 60 minutes, the result is the same as today.
4. When a line that never stops there is asked for, and no other tram leaves in the next 60 minutes either, the result says both, and does not announce trams that it does not hold.
5. When the tool answers for the clearly closest stop to a misheard name, and the line never stops at that stop, the result holds both the message above, with the used stop's name, and what is said today about the stop that was used.
6. One call of the tool fetches the live feed for one answer only, whichever case it is.
7. A line is compared as today, without regard to case and to spaces around it.
8. `homespeaker trams next` prints the same as today for every stop and line.
9. The line in the log about the live feed still names no stop, line or question.
10. The evaluation's fixed trams give the tool the same two cases, and `evals/golden.yaml` is unchanged.

"The message above" (criteria 1 and 5) is this text of the task, with the line asked for and the stop's name in place of `6` and `Rondo Mogilskie`:

> Line 6 never stops at Rondo Mogilskie, and the line may have been misheard. These are the next trams of the other lines there. Say in one short sentence that line 6 does not stop there, and in another which tram leaves next, with its line, headsign and minutes.

Decisions the task states, which hold beside the criteria:

- A line stops at a stop when any trip of that line in the current timetable calls at any platform of the stop, on any date that the timetable covers, and also as the trip's last stop.
- A line number that no tram has at all is treated as one that never stops there.
- Telling the two cases apart costs no second request for the live feed and no second call of the tool by the model.
- `homespeaker trams next` keeps what it prints; changing it is not part of this task.
- In the evaluation's fixed trams, a line that is not among a stop's departures counts as one that never stops there.
- The change stays within `src/homespeaker/trams/`, `src/homespeaker/fixed_trams.py`, their tests and their documents. `evals/golden.yaml` is the owner's and stays as it is. Tests touch no network and no real model. Examples use only well-known stops.
- The documents quote the measured numbers and say that they come from a try before the change was built.

The measured try (real model, fixed tram data, 6 questions about a line not among the stop's lines, 10 runs each; the run cannot call the real model, the operator measures the finished change):

| The tool's message | Says that the line does not stop there | Names the next tram | Over 25 words |
| --- | --- | --- | --- |
| today's | 0 of 60 | 0 of 60 | 0 |
| "Line 6 never stops at Rondo Mogilskie. These are the next trams of the other lines there." | 60 of 60 | 60 of 60 | 6 |
| the message above | 60 of 60 | 60 of 60 | 0 |

In that try the tool's description also had the sentence "When a line never stops at the stop, the result's message says so and the departures are those of the other lines."

## Intent

- Goal: a person whose line number was wrong or misheard hears that the line does not stop there and still learns which tram leaves next, instead of believing that their line comes later
- In scope: the tool's result for a line that never stops at the stop, also for the clearly closest stop; the departure board knowing whether a line stops at a stop; the same two cases in the evaluation's fixed trams; the specs that these make false
- Out of scope: any change to what `homespeaker trams next` prints; the agent's instructions and the gateway; editing `evals/golden.yaml`; suggesting which line was meant; running the real model
- Assumptions:
  - A1: the tool's description gains the sentence the try had, since the measured answers came with it. If wrong: one sentence of the description is removed, and until then the measured numbers would not describe the built change if it were left out
  - A2: "the stop's name" in the message is the timetable's name of the stop, also when the model asked with a part of it, in lower case or without diacritics. If wrong: the message repeats the asked text and its scenarios are rewritten
  - A3: "one call fetches the live feed for one answer only" means one fetch of the feed, whose retries (TRAM-B33, TRAM-B39) stay as they are. If wrong: the retry behaviours would have to change for this tool
  - A4: a timetable that may be out of date still counts as the current timetable for whether a line stops at a stop, and the result keeps its notice (AGT-B30). If wrong: an old copy needs today's answer in place of "never stops", which adds a behaviour

## Existing documents

- `docs/specs/tram-departures-tool.spec.md`: what the tool gives the model. AGT-B28 (departures of the stop and line), AGT-B29 (form of departures), AGT-B30 (notices), AGT-B39 (log line), TTOOL-B1 and TTOOL-B2 (closest stop), AGT-B33 (no departure in 60 minutes; its line wording covers both cases alike). Nothing on a line that never stops there
- `docs/specs/tram-departures.spec.md`: the departure board and `homespeaker trams next`. TRAM-B7 (line filter), TRAM-B11 (a trip ending at the stop is not listed), TRAM-B20 (no departure line), TRAM-B23 (function returns records), TRAM-B33 and TRAM-B39 (live feed requests). Nothing on which lines stop at a stop
- `docs/specs/agent-evaluation.spec.md`: AEV-B4 (tools answer from fixed data as `ask` would), AEV-B13 (golden cases cover "no departure in the next 60 minutes"), AEV-B17 (public names only)
- `docs/specs/text-agent.spec.md`: AGT-B8 (a tool describes itself), AGT-B42 (call the tram tool for every tram question)
- `docs/research/gtfs-service-days-and-live-updates.rsrch.md`: how service dates and live updates of the feed are read
- `docs/plans/m2-tram-agent.plan.md`, `docs/plans/tram-answers-and-hint.plan.md`: plans of earlier tram tool work

No spec in the capability list is marked `Kind: architecture`.

## Uncertainties

- U1 failures: what does the message say when the line never stops there and no tram of any line leaves in the next 60 minutes, since the task's message announces trams and tells the model to name one? Detail of the wording; criterion 4 fixes what it says. Route: plan
- U2 data: does a trip of the timetable whose service is active on no date it covers make its line stop there? Detail of the board's lookup; the task says "on any date that the timetable covers". Route: plan
- U3 failures: what does the tool answer for a line given as an empty or blank text, which no tram has? Detail of an edge of the tool call. Route: plan
- U4 existing behaviour: the golden case `none-line` (line 6 at `Rondo Mogilskie`) is today the fixed data's example of a line with no departure, and `tests/test_golden_cases.py` asserts that it yields no departure; under the decided fixed-data rule it yields other lines' departures. Detail of which tests and documents follow; the case's own expectations and `evals/golden.yaml` stay, and `none-kopiec` still covers "no departure in the next 60 minutes" (AEV-B13). Route: plan

## Gaps

- G1 spec gap: whether a line stops at a stop at all (any trip, any platform, any date the timetable covers, also as the last stop; a line compared without case and outer spaces), and the other lines' departures from the same query, so that one query answers both. Owner: departure board, `docs/specs/tram-departures.spec.md`. Searched `docs/specs/` for "never stops", "does not stop", "not among": nothing; TRAM-B7 and TRAM-B23 give only the departures of the next 60 minutes. Findable
- G2 spec update: the tool's result for a line that never stops at the stop (the message, the departures of all lines, the case with no departure at all, the closest stop, and what the tool's description says of it). Owner: tram departures tool, `docs/specs/tram-departures-tool.spec.md`. AGT-B33 and its second scenario give the "no tram of line" answer for every line without departures, and AGT-B28 gives only the asked line's departures (TRAM-B23). Findable
- G3 spec gap: one call of the tool fetches the live feed for one answer only. Owner: tram departures tool. Searched `docs/specs/tram-departures-tool.spec.md` for "request", "fetch", "once": nothing; TRAM-B33 limits the requests of one query, not the queries of one call. Findable
- G4 existing behaviour: a line is compared without regard to case and to spaces around it (`src/homespeaker/trams/board.py`, lines 132 and 137). Owner: departure board, `docs/specs/tram-departures.spec.md`; TRAM-B7 does not state it. Findable
- G5 spec update: the evaluation's fixed trams count a line that is not among a stop's departures as one that never stops there. Owner: agent evaluation, `docs/specs/agent-evaluation.spec.md`. AEV-B4 says the tool answers as `ask` would from fixed data, and nothing on data that hold one hour and no timetable (`src/homespeaker/fixed_trams.py`). Findable
- G6 spec update: `homespeaker trams next` prints only the asked line's departures, or that there is none. `docs/specs/tram-departures.spec.md` states it. Findable. Covered by TRAM-B7 and TRAM-AC10
- G7 spec update: the log line about the live feed names no stop, line or question. `docs/specs/tram-departures-tool.spec.md` states it. Findable. Covered by AGT-B39 and AGT-AC38

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
