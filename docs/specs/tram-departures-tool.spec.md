# Tram departures tool

## Purpose

The tram departures tool is what the text agent offers the model for questions about trams: it takes a stop name and an optional line and gives the next trams that leave that stop, or says why it cannot. Agent, turn, model call and tool have the meanings of `text-agent.spec.md`, stop and stop name those of `tram-departures.spec.md`, and likeness, and when a stop name contains a text, those of `stop-names.spec.md`.

## Depends on

- `text-agent.spec.md`: the agent, its model calls and turns, how a tool is offered and the date and time tool
- `tram-departures.spec.md`: the departures, the directions, which lines never stop at a stop, the notices, the requests for the live feed and the errors of the departure board
- `stop-names.spec.md`: which stop names are offered for a name that selects no stop, and how alike a stop name is to an asked one
- `absent-tram-line.spec.md`: which lines are absent from the timetable

## Does not own

- How a tool is described, offered, run and traced, and what a failed tool call does to a turn: `text-agent.spec.md`
- Which departures and directions a stop has, which lines stop at it, how a line number is compared, how the live feed is requested and when live data or a timetable is unavailable: `tram-departures.spec.md`
- Which stop a name selects, how alike two names are and which stop names are offered: `stop-names.spec.md`
- What the result's message says for a line that is absent from the timetable: `absent-tram-line.spec.md`

## Behaviours

### AGT-B28 The agent can tell the next trams

WHEN the agent makes a model call THE agent SHALL offer the model the tram departures tool, which takes a stop name and an optional line and gives the departures that TRAM-B23 returns for them, or for the stop that TTOOL-B1 takes in place of the name, except as TTOOL-B4 says for a line that never stops there.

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

### AGT-B31 The tram departures tool asks which stop of several is meant

WHEN the tram departures tool is asked for a name that no stop has as its whole name and several stop names contain THE agent SHALL give the model, in that call's result, the names that `homespeaker trams next` would print for it (TRAM-B4), no departures and the instruction to ask which of these stops is meant and to choose none itself.

- GIVEN a name that two stop names contain and none equals WHEN the model asks the tool for it THEN the result holds both names and no departure

### TTOOL-B9 A name only like stops is said to be no stop's, with those names

WHEN the tram departures tool is asked for a name that no stop name contains, that has similar stop names (TRAM-B41) and in place of which no stop is taken (TTOOL-B1) THE agent SHALL give the model the names `homespeaker trams next` would print (TRAM-B4), no departure and the instruction to say that no stop has the name and ask whether one of these is meant or, for a name that is clearly another place, to say only that no tram stop has it.

- GIVEN a name that no stop name contains, with two stop names at likenesses by spelling of 0.86 and 0.81 to it WHEN the model asks the tool for it THEN the result holds both names and no departure
- GIVEN a name of 3 letters and a digit that no stop name contains and one stop name is similar to WHEN the model asks the tool for it THEN the result holds that stop name and no departure
- GIVEN a name of a place that is no stop and that some stop names are similar to WHEN the model asks the tool for it THEN the result holds those names, and its instruction says to say only that no tram stop has it when the name is clearly another place

### TTOOL-B1 The tool answers for the clearly closest stop

WHEN the tram departures tool is asked for a name that no stop name contains and that has at least 4 letters, not counting digits, spaces and signs, and one stop's likeness by spelling to it (TRAM-B40) is at least 0.8 and at least 0.1 above every other stop's, THE agent SHALL answer for that stop, with the line asked for, as it would for the stop's own name.

- GIVEN a stop `Wierzbowa` that lines 4 and 10 leave, and no other stop similar to `vierzbova` WHEN the model asks for `vierzbova` and line `4` THEN the result holds the departures of line 4 from `Wierzbowa`
- GIVEN one stop at a likeness by spelling of 0.8 to a name and every other at 0.7 or less by spelling WHEN the model asks the tool for that name THEN the result holds that stop's departures
- GIVEN a stop `Stara Olszyna`, at a likeness of 1 by sound and 5/7 by spelling to `olshina`, and no other similar stop WHEN the model asks the tool for `olshina` THEN the result holds that stop name and no departure

### TTOOL-B2 An answer for the closest stop says which stop it is for

WHEN the tram departures tool answers for a stop taken in place of the name asked for (TTOOL-B1) THE agent SHALL put in that result, and in no other, the name asked for, the name of the stop used and the instruction to name that stop in the answer or, when the model takes the name asked for to be another place, to say instead that no tram stop has it.

- GIVEN `Wierzbowa` taken in place of `vierzbova` WHEN the model asks for `vierzbova` THEN the result holds `vierzbova` as the name asked for, `Wierzbowa` as the stop used and the instruction
- GIVEN a stop asked for by its own name WHEN the tool answers THEN the result holds no name asked for, no stop used and no instruction
- GIVEN a stop taken in place of the name asked for, and no tram from it in the next 60 minutes WHEN the tool answers THEN the result says so (AGT-B33) beside the name asked for and the stop used

### TTOOL-B18 Every result with departures names its stop

WHEN a result of the tram departures tool holds `departures`, also as an empty list, THE agent SHALL put in it, as `stop`, the timetable's name of the stop that the result is for (TRAM-B51).

- GIVEN no tram from `Łagiewniki` in the next 60 minutes WHEN the model asks for `lagiewniki` THEN the result holds `Łagiewniki` as `stop` beside an empty `departures`
- GIVEN `Wierzbowa` taken in place of `vierzbova` WHEN the model asks for `vierzbova` THEN the result holds `Wierzbowa` as `stop`, beside what TTOOL-B2 puts in it
- GIVEN a line that never stops at a stop, with other lines leaving it, WHEN the model asks for both THEN the result holds the stop's name as `stop`

### TTOOL-B3 A name like no stop is answered as final

WHEN the tram departures tool is asked for a name that no stop name contains or is similar to (TRAM-B4) THE agent SHALL give the model, in that call's result, words saying that no tram stop in the current timetable has this name or a similar one, that the timetable holds only stops that trams serve now and that no other name is to be tried.

- GIVEN no stop name that contains or is similar to `Kalinowa` WHEN the model asks the tool for it THEN the result says all three and holds no stop name and no departure
- GIVEN one stop name similar to the asked name WHEN the model asks the tool for it THEN the result does not say that no stop has this name or a similar one

### AGT-B32 The tram departures tool says when there is no timetable

WHEN the tram departures tool is asked while no timetable is available (TRAM-B26) THE agent SHALL continue the turn with a result that says in words that the timetable is not available.

- GIVEN an empty data folder and a failing download WHEN the model asks the tool THEN the result says the timetable is not available and the turn ends with an answer

### AGT-B33 The tram departures tool says when no tram leaves

WHEN the tram departures tool is asked for a stop, or for a stop and a line that stops there (TRAM-B44), and no departure asked for leaves in the next 60 minutes THE agent SHALL continue the turn with a result whose message is `No tram leaves in the next 60 minutes.` when no line is asked for and `No tram of line N leaves this stop in the next 60 minutes.` for a line asked for as N, followed only by what TTOOL-B16 or TTOOL-B17 adds.

- GIVEN a stop whose next departure is 2 hours away WHEN the model asks the tool for it THEN the result says no tram leaves in the next 60 minutes and the turn ends with an answer
- GIVEN a line that stops there and has no departure from the stop in that time WHEN the model asks for that stop and line THEN the result says that no tram of that line leaves the stop in the next 60 minutes, as other lines may, and holds no departure of another line
- GIVEN a line whose trips all end at the stop WHEN the model asks for that stop and line THEN the result says the same, and not that the line never stops there

### TTOOL-B4 A line that never stops there gets the other lines' departures

WHEN the tram departures tool is asked for a line that never stops at the stop it answers for (TRAM-B44) THE agent SHALL give the model, as the result's departures, those of every line at that stop (TRAM-B45), as it gives them when no line is asked for (AGT-B29).

- GIVEN lines `1` and `2` that leave a stop in the next 60 minutes and a line `9` that never stops there WHEN the model asks for the stop and line `9` THEN the result holds the departures of lines `1` and `2`
- GIVEN a line that stops at the stop, with no departure in the next 60 minutes while other lines leave WHEN the model asks for the stop and that line THEN the result holds no departure

### TTOOL-B5 The result says that the line never stops there

WHEN the tram departures tool has departures of other lines to give for a line that never stops at the stop (TTOOL-B4) and is not absent (ABSENT-B1) THE agent SHALL make the result's message, with the line asked for as N and the stop's name as S: `Line N never stops at S, and the line may have been misheard. These are the next trams of the other lines there. Say in one short sentence that line N does not stop there, and in another which tram leaves next, with its line, headsign and minutes.`

- GIVEN a stop `Łagiewniki` that other lines leave and a line `9` that runs only at other stops WHEN the model asks for `lagiewniki` and line `9` THEN the message names line `9` and `Łagiewniki`
- GIVEN `Wierzbowa` taken in place of `vierzbova` and a line that runs only at other stops WHEN the model asks for them THEN the message names `Wierzbowa` and stands beside the name asked for, the stop used and the instruction (TTOOL-B2)

### TTOOL-B6 With no tram to name the message announces none

WHEN the tram departures tool is asked for a line that never stops at the stop and is not absent (ABSENT-B1), and no tram of any line leaves that stop in the next 60 minutes, THE agent SHALL make the result's message one that names the line and the stop, says that the line never stops there and that no tram leaves that stop in that time, and announces no departure.

- GIVEN a stop with no departure in the next 60 minutes and a line that runs only at other stops WHEN the model asks for them THEN the result holds no departure, and its message names the line and the stop, says both and does not ask the model to name a tram
- GIVEN the same stop taken in place of the name asked for WHEN the model asks THEN that message stands beside the name asked for, the stop used and the instruction (TTOOL-B2)

### TTOOL-B15 One to three directions are in the result

WHEN the departure board gives one, two or three directions (TRAM-B46) for a call of the tram departures tool THE agent SHALL give them in that call's result, and in no other result, as the list `directions`, in the order of TRAM-B49.

- GIVEN a stop with no departure in the next 60 minutes and three directions WHEN the model asks for it THEN the result holds all three in `directions`
- GIVEN a stop with no departure in the next 60 minutes and four directions WHEN the model asks for it THEN the result holds no `directions`
- GIVEN a line that never stops at a stop that no tram leaves in the next 60 minutes, with two directions, WHEN the model asks for the stop and line THEN the result holds both in `directions`

### TTOOL-B16 With directions the message asks to name them

WHEN a result of the tram departures tool holds `directions` (TTOOL-B15) THE agent SHALL end the result's message, after a space, with `Say so for the directions given, which are where such trams run at other times.`

- GIVEN a stop with directions and no departure WHEN the model asks for it with no line THEN the message is `No tram leaves in the next 60 minutes. Say so for the directions given, which are where such trams run at other times.`
- GIVEN a stop with directions that no tram leaves in the next 60 minutes WHEN the model asks for it and a line that runs only at other stops THEN the message of TTOOL-B6 is followed by that sentence

### TTOOL-B17 With more than three directions the message sums them up

WHEN the departure board gives more than three directions (TRAM-B46) for a call of the tram departures tool THE agent SHALL end the result's message, after a space, with `That holds for every direction, so say 'in any direction'.`

- GIVEN a stop with no departure and four directions WHEN the model asks for it with no line THEN the message is `No tram leaves in the next 60 minutes. That holds for every direction, so say 'in any direction'.`
- GIVEN a stop and line with three directions and no departure WHEN the model asks for them THEN the message does not hold that sentence

### TTOOL-B7 One call fetches the live feed at most once

WHEN the model calls the tram departures tool once THE agent SHALL fetch the live feed at most once for that call, whatever the result says, with the requests that TRAM-B33 and TRAM-B39 allow for one fetch.

- GIVEN a live feed that arrives at once WHEN the model asks for a line that never stops at the stop THEN the feed is requested once
- GIVEN a live feed that arrives at once WHEN the model asks for a misheard name and a line that never stops at the closest stop THEN the feed is requested once
- GIVEN a live feed whose every request fails WHEN the model asks for a line that never stops at the stop THEN it is requested 3 times and no more

### TTOOL-B8 The description tells of a line that never stops there

WHEN the agent offers the model the tram departures tool THE agent SHALL say in the tool's description (AGT-B8): `When a line never stops at the stop, the result's message says so and the departures are those of the other lines.`

- GIVEN any question WHEN the turn calls the model THEN the description of the offered tool holds that sentence

### TTOOL-B10 The description holds its texts and nothing else

WHEN the agent offers the model the tram departures tool THE agent SHALL send as its description (AGT-B8) the texts of TTOOL-B11, TTOOL-B12, TTOOL-B13, TTOOL-B14 and TTOOL-B8, in that order, and no other text.

- GIVEN any question WHEN the turn calls the model THEN the description of the offered tool, each run of spaces and line breaks read as one space, is those five texts joined by single spaces

### TTOOL-B11 The description says what the tool gives and takes

WHEN the agent offers the model the tram departures tool THE agent SHALL say in the tool's description: `Get the next trams that leave a Kraków stop in the next 60 minutes. Give the stop as the person said it, and a line only when one was named.`

- GIVEN any question WHEN the turn calls the model THEN the description of the offered tool holds those two sentences

### TTOOL-B12 The description says what a result holds

WHEN the agent offers the model the tram departures tool THE agent SHALL say in the tool's description: `Each departure holds its line, headsign, departure time, minutes from now until it leaves and whether that time is live or scheduled. At a busy stop only the soonest are in full: later_departures holds the minutes from now of all the others by line, and last_departure the last of all.`

- GIVEN any question WHEN the turn calls the model THEN the description of the offered tool holds those two sentences

### TTOOL-B13 The description says what to do with another stop

WHEN the agent offers the model the tram departures tool THE agent SHALL say in the tool's description: `A result with stop_used is for another stop, because no stop has the name asked for: name the stop_used stop in the answer, or, when the name asked for is clearly another place, say instead that no tram stop has it.`

- GIVEN any question WHEN the turn calls the model THEN the description of the offered tool holds that sentence

### TTOOL-B14 The description says what to do when no stop is selected

WHEN the agent offers the model the tram departures tool THE agent SHALL say in the tool's description: `When a result holds stop_names instead of departures, ask which of them is meant, and do not choose one yourself. When no stop has the name and it is clearly another place, say only that no tram stop has it. When a result says that no tram stop has the name or a similar one, do not call this tool with another name.`

- GIVEN any question WHEN the turn calls the model THEN the description of the offered tool holds those three sentences

## Acceptance criteria

- AGT-AC27 (AGT-B9, AGT-B28): A model call offers the tram departures tool beside the date and time tool, and the tool called with a stop and a line that stops there gives that line's departures from that stop
- AGT-AC28 (AGT-B29): The tram departures tool's result holds for each of the 5 soonest departures and for the last one the line, the headsign, the departure time, the minutes from now and live or scheduled, and for every other one its minutes from now under its line and headsign
- AGT-AC29 (AGT-B30): The tram departures tool's result tells whether the live data was unavailable and whether the timetable may be out of date
- AGT-AC38 (AGT-B39): The tram departures tool logs one INFO line that says whether the live feed was used, and why when it was not, and that names neither the stop nor the line
- AGT-AC30 (AGT-B31): For a name that fits several stops, the tool's result holds the stop names that `homespeaker trams next` would print, no departure and the instruction to ask which one is meant
- TTOOL-AC14 (TTOOL-B9): For a name with similar stop names and no stop taken in its place, the tool's result holds the stop names that `homespeaker trams next` would print, no departure and the instruction to say that no stop has the name and ask whether one is meant, or for a clearly other place to say only that no tram stop has it
- TTOOL-AC1 (TTOOL-B1): For a name of at least 4 letters that no stop name contains, with one stop at a likeness by spelling of at least 0.8 and at least 0.1 above every other, the tool's result holds that stop's departures, of the line asked for when one is given that stops there
- TTOOL-AC13 (TTOOL-B1): A name that sounds like one stop's name, at a likeness by spelling below 0.8 to it, gives no departure of that stop and no stop used
- TTOOL-AC2 (TTOOL-B1, TTOOL-B9): A misspelling between two stop names, a name of a place that is no stop but like some stop names, and a name of fewer than 4 letters like a stop name each give those stop names and no departure
- TTOOL-AC3 (TTOOL-B1, AGT-B31): A name that several stop names contain gives their names and no departure, also when one of them is the closest to it
- TTOOL-AC4 (TTOOL-B2): The result for a stop taken in place of the name asked for holds that name, the name of the stop used and the instruction, also when no tram leaves in the next 60 minutes
- TTOOL-AC5 (TTOOL-B2): The result for a stop asked for by its whole name, or by a part that only one stop name contains, holds no name asked for, no stop used and no instruction
- TTOOL-AC6 (TTOOL-B3): For a name that no stop name contains or is similar to, the result says that no tram stop in the current timetable has it or a similar one, that the timetable holds only stops trams serve now and that no other name is to be tried, and holds no stop name
- AGT-AC31 (AGT-B32): With no timetable available the tool's result says so in words and the turn ends with an answer
- AGT-AC32 (AGT-B33): With no departure asked for in the next 60 minutes, of the stop or of a line that stops there, the tool's result holds the message of AGT-B33 and no departure, and the turn ends with an answer
- TTOOL-AC7 (TTOOL-B4, TTOOL-B5): For a line that runs only at other stops, asked for at a stop that other lines leave in the next 60 minutes, the result holds the departures it would hold with no line given and the message of TTOOL-B5, with the line asked for and the stop's name as the timetable writes it
- TTOOL-AC8 (TTOOL-B6): For a line that runs only at other stops, asked for at a stop with no tram of any line in the next 60 minutes, the result holds no departure and a message that names the line and the stop, says that the line never stops there and that no tram leaves in that time, and announces no departure
- TTOOL-AC9 (TTOOL-B5, TTOOL-B6, TTOOL-B2): For a clearly closest stop and a line that runs only at other stops, the result holds the message of TTOOL-B5, or of TTOOL-B6 when no tram leaves it, with the name of the stop used, beside the name asked for, the stop used and the instruction
- TTOOL-AC10 (TTOOL-B7): With a live feed that arrives at once, one call of the tool requests it once, for a line that stops at the stop, for one that never does and for a clearly closest stop
- TTOOL-AC11 (TTOOL-B8): The description of the tool that a model call offers holds the sentence of TTOOL-B8
- TTOOL-AC12 (AGT-B33): A line that runs only on other dates, one whose next tram is more than 60 minutes away and one whose trips all end at the stop each get the result of AGT-AC32, not that of a line that never stops there
- TTOOL-AC15 (TTOOL-B10, TTOOL-B11, TTOOL-B12, TTOOL-B13, TTOOL-B14, TTOOL-B8): The description of the tool that a model call offers is, each run of spaces and line breaks read as one space, the texts of TTOOL-B11, TTOOL-B12, TTOOL-B13, TTOOL-B14 and TTOOL-B8 in that order and nothing else
- TTOOL-AC16 (TTOOL-B15, TTOOL-B16): With no departure and one to three directions, of a stop with no line, of a line that stops there and of a line that never stops there, the result holds them in `directions` and its message ends with the sentence of TTOOL-B16
- TTOOL-AC17 (TTOOL-B15, TTOOL-B17): With no departure and more than three directions the result holds no `directions` and its message ends with the sentence of TTOOL-B17
- TTOOL-AC18 (TTOOL-B15, AGT-B33, TTOOL-B6): With no departure and no direction the result holds no `directions` and its message is that of AGT-B33, or of TTOOL-B6 for a line that runs only at other stops, with neither the sentence of TTOOL-B16 nor that of TTOOL-B17
- TTOOL-AC19 (TTOOL-B15): With a departure to give, of the stop, of the line or of the other lines for a line that never stops there, the result holds no `directions` and its message holds neither the sentence of TTOOL-B16 nor that of TTOOL-B17
- TTOOL-AC20 (TTOOL-B18): Every result that holds `departures`, with a departure and without, for a whole stop name, a part of one, a clearly closest stop and a line that never stops there, holds the timetable's name of the stop in `stop`
