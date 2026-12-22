# Tram departures tool

## Purpose

The tram departures tool is what the text agent offers the model for questions about trams: it takes a stop name and an optional line and gives the next trams that leave that stop, or says why it cannot. Agent, turn, model call and tool have the meanings of `text-agent.spec.md`, and stop, stop name and likeness those of `tram-departures.spec.md`.

## Depends on

- `text-agent.spec.md`: the agent, its model calls and turns, how a tool is offered and the date and time tool
- `tram-departures.spec.md`: the departures, the notices, the stop names, how alike a stop name is to an asked one and the errors of the departure board

## Does not own

- How a tool is described, offered, run and traced, and what a failed tool call does to a turn: `text-agent.spec.md`
- Which departures a stop has, which stop a name selects, which stop names are offered and when live data or a timetable is unavailable: `tram-departures.spec.md`

## Behaviours

### AGT-B28 The agent can tell the next trams

WHEN the agent makes a model call THE agent SHALL offer the model the tram departures tool, which takes a stop name and an optional line and gives the departures that TRAM-B23 returns for them, or for the stop that TTOOL-B1 takes in place of the name.

- GIVEN any question WHEN the turn calls the model THEN the model is offered the tram departures tool and the date and time tool of AGT-B20
- GIVEN a stop that lines 4 and 10 leave from WHEN the model asks the tool for that stop and line `4` THEN the result holds departures of line 4 only (TRAM-B7)

### AGT-B29 The tram departures tool gives each departure's facts

WHEN the tram departures tool finds departures THE agent SHALL give the model, for each of the 5 soonest and for the last one, its line, headsign, departure time, minutes from now until it leaves and whether that time is live or scheduled, and for each of the others its line, headsign and minutes from now.

- GIVEN two departures in the next 60 minutes, one with live data and one without WHEN the tool runs THEN the result holds these facts of both, the soonest first (TRAM-B6)
- GIVEN 100 departures of 9 lines WHEN the tool runs THEN the result holds the 5 soonest and the last one in full and the others as minutes from now, grouped by line and headsign

### AGT-B30 The tram departures tool gives the notices

WHEN the tram departures tool answers for a stop THE agent SHALL tell the model whether the live data was unavailable and whether the timetable may be out of date (TRAM-B24).

- GIVEN an unavailable live feed and a timetable downloaded today WHEN the tool runs THEN the result says that the live data is unavailable and not that the timetable may be out of date
- GIVEN a live feed that was used and holds nothing yet about the trams that leave next WHEN the agent answers THEN the answer does not say that live times are missing
- GIVEN both notices and no departure in the next 60 minutes WHEN the tool runs THEN the result says both

### AGT-B39 The log says whether the live feed was used

WHEN the tram departures tool answers for a stop THE agent SHALL log one line at INFO level that says whether the live feed was used, why when it was not, and how long that took, and nothing of the stop, the line or the question.

- GIVEN a live feed that is 30 seconds old WHEN the tool runs THEN one line says that the feed was used, with the seconds of its download and its parsing and its age
- GIVEN a live feed that cannot be fetched WHEN the tool runs THEN one line says that it was not used and why

### AGT-B31 The tram departures tool offers stop names for a name that selects none

WHEN the tram departures tool is asked for a name for which `homespeaker trams next` would print stop names (TRAM-B4) and in place of which no stop is taken (TTOOL-B1) THE agent SHALL give the model, in that call's result, those up to 5 stop names, no departures and the instruction to ask which of these stops is meant and to choose none itself.

- GIVEN a name that two stop names contain and none equals WHEN the model asks the tool for it THEN the result holds both names and no departure
- GIVEN a name that no stop name contains, with two stop names at likenesses of 0.86 and 0.81 to it WHEN the model asks the tool for it THEN the result holds both names and no departure
- GIVEN a name with one similar stop name that is not clearly the closest WHEN the agent answers THEN it asks whether that stop is meant and gives no departure
- GIVEN a name of 3 letters and a digit that no stop name contains and one stop name is similar to WHEN the model asks the tool for it THEN the result holds that stop name and no departure

### TTOOL-B1 The tool answers for the clearly closest stop

WHEN the tram departures tool is asked for a name that no stop name contains and that has at least 4 letters, not counting digits, spaces and signs, and one stop's likeness to it (TRAM-B40) is at least 0.8 and at least 0.1 above every other stop's, THE agent SHALL give the model that stop's departures, for the line asked for, as it would for the stop's own name.

- GIVEN a stop `Wierzbowa` that lines 4 and 10 leave, and no other stop similar to `vierzbova` WHEN the model asks for `vierzbova` and line `4` THEN the result holds the departures of line 4 from `Wierzbowa`
- GIVEN one stop at a likeness of 0.8 to a name and every other at 0.7 or less WHEN the model asks the tool for that name THEN the result holds that stop's departures

### TTOOL-B2 An answer for the closest stop says which stop it is for

WHEN the tram departures tool answers for a stop taken in place of the name asked for (TTOOL-B1) THE agent SHALL put in that result, and in no other, the name asked for, the name of the stop used and the instruction to name that stop in the answer or, when the model takes the name asked for to be another place, to say instead that no tram stop has it.

- GIVEN `Wierzbowa` taken in place of `vierzbova` WHEN the model asks for `vierzbova` THEN the result holds `vierzbova` as the name asked for, `Wierzbowa` as the stop used and the instruction
- GIVEN a stop asked for by its own name WHEN the tool answers THEN the result holds no name asked for, no stop used and no instruction
- GIVEN a stop taken in place of the name asked for, and no tram from it in the next 60 minutes WHEN the tool answers THEN the result says so (AGT-B33) beside the name asked for and the stop used

### TTOOL-B3 A name like no stop is answered as final

WHEN the tram departures tool is asked for a name that no stop name contains or is similar to (TRAM-B4) THE agent SHALL give the model, in that call's result, words saying that no tram stop in the current timetable has this name or a similar one, that the timetable holds only stops that trams serve now and that no other name is to be tried.

- GIVEN no stop name that contains or is similar to `Kalinowa` WHEN the model asks the tool for it THEN the result says all three and holds no stop name and no departure
- GIVEN one stop name similar to the asked name WHEN the model asks the tool for it THEN the result does not say that no stop has this name or a similar one

### AGT-B32 The tram departures tool says when there is no timetable

WHEN the tram departures tool is asked while no timetable is available (TRAM-B26) THE agent SHALL continue the turn with a result that says in words that the timetable is not available.

- GIVEN an empty data folder and a failing download WHEN the model asks the tool THEN the result says the timetable is not available and the turn ends with an answer

### AGT-B33 The tram departures tool says when no tram leaves

WHEN no departure that the tram departures tool is asked for leaves in the next 60 minutes THE agent SHALL continue the turn with a result that says so in words.

- GIVEN a stop whose next departure is 2 hours away WHEN the model asks the tool for it THEN the result says no tram leaves in the next 60 minutes and the turn ends with an answer
- GIVEN a line with no departure from the stop in that time WHEN the model asks for that stop and line THEN the result says that no tram of that line leaves the stop in the next 60 minutes, as other lines may

## Acceptance criteria

- AGT-AC27 (AGT-B9, AGT-B28): A model call offers the tram departures tool beside the date and time tool, and the tool called with a stop and a line gives that line's departures from that stop
- AGT-AC28 (AGT-B29): The tram departures tool's result holds for each of the 5 soonest departures and for the last one the line, the headsign, the departure time, the minutes from now and live or scheduled, and for every other one its minutes from now under its line and headsign
- AGT-AC29 (AGT-B30): The tram departures tool's result tells whether the live data was unavailable and whether the timetable may be out of date
- AGT-AC38 (AGT-B39): The tram departures tool logs one INFO line that says whether the live feed was used, and why when it was not, and that names neither the stop nor the line
- AGT-AC30 (AGT-B31): For a name that fits several stops, and for a name with similar stop names and no stop taken in its place, the tool's result holds the stop names that `homespeaker trams next` would print, no departure and the instruction to ask which one is meant
- TTOOL-AC1 (TTOOL-B1): For a name of at least 4 letters that no stop name contains, with one stop at a likeness of at least 0.8 and at least 0.1 above every other, the tool's result holds that stop's departures, of the line asked for when one is given
- TTOOL-AC2 (TTOOL-B1, AGT-B31): A misspelling between two stop names, a name of a place that is no stop but like some stop names, and a name of fewer than 4 letters like a stop name each give those stop names and no departure
- TTOOL-AC3 (TTOOL-B1, AGT-B31): A name that several stop names contain gives their names and no departure, also when one of them is the closest to it
- TTOOL-AC4 (TTOOL-B2): The result for a stop taken in place of the name asked for holds that name, the name of the stop used and the instruction, also when no tram leaves in the next 60 minutes
- TTOOL-AC5 (TTOOL-B2): The result for a stop asked for by its whole name, or by a part that only one stop name contains, holds no name asked for, no stop used and no instruction
- TTOOL-AC6 (TTOOL-B3): For a name that no stop name contains or is similar to, the result says that no tram stop in the current timetable has it or a similar one, that the timetable holds only stops trams serve now and that no other name is to be tried, and holds no stop name
- AGT-AC31 (AGT-B32): With no timetable available the tool's result says so in words and the turn ends with an answer
- AGT-AC32 (AGT-B33): With no departure asked for in the next 60 minutes the tool's result says so in words and the turn ends with an answer
