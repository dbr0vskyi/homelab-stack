# Triage: line-not-in-timetable

## Task

`docs/tasks/line-not-in-timetable.task.md`: the tram tool tells a line that does not stop at a stop apart from a line that is nowhere in the current timetable.

## Acceptance criteria

1. For a line of which no trip runs on any date that the timetable covers, at any stop, the tool's result holds the first message of this task when a tram of another line leaves the stop in the next 60 minutes and the second when none does, with the line, the timetable's name of the stop and the first and the last date that the timetable covers.
2. For a line that runs on some date at another stop and never stops at the one asked for, the messages are those of today, word for word; and a line that stops there on other dates or at other times gets what it gets today.
3. Apart from the message, the result of criterion 1 holds what it would hold for a line that never stops at the stop, also when a clearly closest stop is taken in place of the name asked for, and the directions with their sentence when no tram leaves.
4. In an evaluation a call for line 6 at a stop that it does not serve gives the message of today, and one for a line that the fixed data do not name gives a message of this task with the dates 9 March 2026 and 7 June 2026; every case's other results stay as they are.

"The first message of this task" and "the second" are these two, word for word, in which N is the line asked for, S the timetable's name of the stop, and A and B the first and the last date that the timetable's service calendar covers, written like `9 March 2026`:

> The current timetable, for A to B, has no line N at any stop. This tool does not know why, and the number may also have been misheard. These are the next trams of the other lines at S. Say in one short sentence, with no stop in it, that line N is not in the current timetable at all, and in another which tram leaves S next, with its line, headsign and minutes.

> The current timetable, for A to B, has no line N at any stop. This tool does not know why, and the number may also have been misheard. No tram leaves S in the next 60 minutes. Say in one short sentence, with no stop in it, that line N is not in the current timetable at all, and in another that no tram leaves S in that time.

The sentence about directions (TTOOL-B16, TTOOL-B17) follows the second as it follows today's. The first date of the calendar is the earliest, and the last the latest, of all start dates, end dates and added dates in it.

## Intent

- Goal: a person who asks for a line that runs nowhere, for example a suspended one, learns that the current timetable does not have it, and does not conclude that they were misheard or have the wrong stop
- In scope: the Python function `next_departures` saying whether the line is in the timetable at all and the calendar's first and last date; the tool's two new messages; the fixed departures of an evaluation saying which lines are in them; the new spec `docs/specs/absent-tram-line.spec.md` and the old behaviours and criteria that the change makes false; tests labelled with the criterion ids
- Out of scope: finding or saying why a line does not run; any prompt, `brain/`, `telegram/`, `gateway/`, `tracing.py`, `evals/`, `tests/test_trams_speed.py` or firmware change; the tool's description; the output of `homespeaker trams next`; a new setting or dependency; running the evaluation suites; further requests for the timetable or the live feed
- Assumptions:
  - A1: the smart agent and the brain's evaluation, which use the same tool and fixed departures, get the new messages too with no change under `brain/`. If wrong: a second path through the tool keeps the old message and `brain/`, which the task forbids to change, would be involved
  - A2: A and B are those of the copy of the timetable that answers, also when it is one that may be out of date. If wrong: the dates need a rule of their own for an old copy
  - A3: "every case's other results" means the tool results of the evaluations for every other call: stops, departures, directions and messages of the fixed data. If wrong: the test of criterion 4 compares too little or too much
  - A4: the new spec is named in the Purpose of `docs/specs/overview.spec.md`, as the spec rule asks of every component spec. If wrong: one line of the overview is taken out again

## Existing documents

- `docs/specs/tram-departures.spec.md`: the departure board. TRAM-B43 (how line numbers compare), TRAM-B44 and TRAM-B45 (a line that never stops at a stop, on any date the timetable covers), TRAM-B46 to TRAM-B49 (directions), TRAM-B8 (which dates a service is active). Says nothing about whether a line is anywhere in the timetable or which dates the calendar covers
- `docs/specs/tram-departures-tool.spec.md`: the tool. TTOOL-B4 to TTOOL-B6 (the result and the messages for a line that never stops there), TTOOL-B8 and TTOOL-B10 to TTOOL-B14 (the description), TTOOL-B15 to TTOOL-B17 (directions)
- `docs/specs/agent-evaluation.spec.md`: AEV-B4 (fixed data), AEV-B19 and AEV-AC23 (a line with no fixed departure at a stop never stops there), AEV-B42 (fixed directions)
- `docs/specs/tram-timetable.spec.md`: how the cached copy is downloaded and replaced; TRAM-B29 and TRAM-B36 when an earlier copy answers
- `docs/specs/case-check.spec.md`: CASE-B37 names a line that the tram data does not hold as `trams: line not served`; the change leaves it true
- `docs/plans/tram-line-not-served.plan.md`: the plan of the task that brought TRAM-B44; no decision record or research note states a rule about these messages

## Uncertainties

- U1 data: what are A and B for a calendar that holds no start date, end date or added date (only removed dates)? Detail: a degenerate timetable in which no line runs. Route: plan
- U2 names: by which fields does the function give the tool whether the line is in the timetable and the two dates, and are the dates given for other calls too? Detail: only the tool and the fixed departures read them. Route: plan

## Gaps

- G1 spec gap: whether a line is anywhere in the timetable, and the first and last date its service calendar covers, as the departure board says them; owner `docs/specs/absent-tram-line.spec.md` (new, named by the task), no spec owns it yet. Searched `docs/specs/`, `docs/adr/` and `docs/research/` for "not in the timetable", "suspend", "calendar covers", "first and the last date", "timetable covers": only TRAM-B44, TRAM-B48 and TRAM-AC63, which are about one stop's trips. Findable
- G2 spec gap: what the tram tool says for a line that is in no part of the timetable, with and without other trams to name; owner `docs/specs/absent-tram-line.spec.md` (new), no spec owns it yet. Searched `docs/specs/` for "never stops", "misheard": only TTOOL-B5 and TTOOL-B6, which give one message for both cases. Findable
- G3 spec update: the messages of a line that never stops at the stop hold only for a line that is in the timetable; `docs/specs/tram-departures-tool.spec.md` states them for every such line (TTOOL-B5, TTOOL-B6, TTOOL-AC7, TTOOL-AC8, TTOOL-AC9, and the mention of TTOOL-B6 in TTOOL-AC18). Findable
- G4 spec update: which lines the fixed data of an evaluation hold (those of their departures and line `6`) and the dates they cover (9 March 2026 to 7 June 2026); `docs/specs/agent-evaluation.spec.md` answers every line with no fixed departure at a stop as one that never stops there (AEV-B19 with its scenario for line `9`, AEV-AC23). Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
