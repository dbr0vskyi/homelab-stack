# Absent tram line

## Purpose

A tram line that is in no part of the current timetable is told apart from a line that only does not stop where it was asked for, so that the person who asks does not conclude that they were misheard or have the wrong stop. In the messages below, N is the line asked for, S the timetable's name of the stop that the result is for (TRAM-B51), and A and B the first and the last date that the timetable covers (ABSENT-B2), each written as the day without a leading zero, the English name of the month and the year, as in `5 April 2027`.

## Depends on

- `tram-departures.spec.md`: how a line number is compared, which dates a service runs on, which lines never stop at a stop and the stop's name
- `tram-departures-tool.spec.md`: what a result holds for a line that never stops at a stop, its messages and the sentences about directions
- `tram-timetable.spec.md`: the earlier copy of the timetable that answers when a download fails
- Outside: ZTP Kraków's tram timetable in the GTFS Schedule format, for its service calendar

## Does not own

- Which trips run on a date, which lines never stop at a stop and which directions a stop has: `tram-departures.spec.md`
- What the tram departures tool says for a line that never stops at a stop and runs at another: `tram-departures-tool.spec.md`
- Which lines the fixed data of an evaluation hold and which dates they cover: `agent-evaluation.spec.md`

## Behaviours

### ABSENT-B1 A line that runs nowhere is said to be absent

WHEN the Python function is called for a stop and a line (TRAM-B43) of which no trip runs (TRAM-B8) on any date that the timetable covers, at any stop, and the service calendar holds a start date, an end date or an added date to give (ABSENT-B2), THE function SHALL say in its result, and in no other, that the line is absent from the timetable.

- GIVEN a line number that no trip has, or a line whose trips run on no date that the timetable covers, WHEN the function is called for that line and a stop, also one that its trips call at, THEN it says that the line is absent, beside saying that it never stops there (TRAM-B44)
- GIVEN a line that runs on one date at another stop and never at the stop asked for WHEN the function is called for them THEN it does not say that the line is absent
- GIVEN a service calendar with no start date, end date or added date, so with no date to give, WHEN the function is called for a stop and a line THEN it does not say that the line is absent, and its result is that of a line that never stops at the stop (TRAM-B44)

### ABSENT-B2 The function gives the dates that the timetable covers

WHEN the Python function says that a line is absent from the timetable (ABSENT-B1) THE function SHALL give in its result, as the first and the last date that the timetable covers, the earliest and the latest of all start dates, end dates and added dates in its service calendar.

- GIVEN a calendar whose earliest date is a start date and whose latest is a date added after every end date WHEN the function is called for an absent line THEN it gives those two dates
- GIVEN a calendar that removes a date later than every start date, end date and added date WHEN the function is called for an absent line THEN the removed date is not the last date
- GIVEN an earlier copy that answers because the download failed (TRAM-B29) WHEN the function is called for an absent line THEN the dates are those of that copy

### ABSENT-B3 With other trams to name the message gives their next one

WHEN the tram departures tool has departures of other lines to give for an absent line THE agent SHALL make the result's message `The current timetable, for A to B, has no line N at any stop. This tool does not know why, and the number may also have been misheard. These are the next trams of the other lines at S. Say in one short sentence, with no stop in it, that line N is not in the current timetable at all, and in another which tram leaves S next, with its line, headsign and minutes.`

- GIVEN a timetable that covers 5 April 2027 to 20 June 2027, an absent line `9` and trams of other lines leaving `Łagiewniki` WHEN the model asks for `lagiewniki` and line `9` THEN the message names `5 April 2027`, `20 June 2027`, line `9` and `Łagiewniki`
- GIVEN `Wierzbowa` taken in place of `vierzbova` WHEN the model asks for `vierzbova` and an absent line THEN the message names `Wierzbowa` and stands beside the name asked for, the stop used and the instruction (TTOOL-B2)
- GIVEN a line that runs only at other stops WHEN the model asks for it at a stop that trams of other lines leave THEN the message is that of TTOOL-B5 and not this one

### ABSENT-B4 With no tram to name the message says that none leaves

WHEN the tram departures tool has no departure to give for an absent line THE agent SHALL make the result's message `The current timetable, for A to B, has no line N at any stop. This tool does not know why, and the number may also have been misheard. No tram leaves S in the next 60 minutes. Say in one short sentence, with no stop in it, that line N is not in the current timetable at all, and in another that no tram leaves S in that time.`, followed only by what TTOOL-B16 or TTOOL-B17 adds.

- GIVEN a stop with no departure in the next 60 minutes and no direction WHEN the model asks for it and an absent line THEN the message is that text and nothing else
- GIVEN a stop with no departure in the next 60 minutes and two directions WHEN the model asks for it and an absent line THEN the message is that text, a space and the sentence of TTOOL-B16

### ABSENT-B5 Only the message tells an absent line apart

WHEN the tram departures tool answers for an absent line THE agent SHALL give in the result, apart from the message of ABSENT-B3 or ABSENT-B4, what it gives for a line that never stops at the stop and runs at another (TTOOL-B4, TTOOL-B15, TTOOL-B18).

- GIVEN a stop that lines `1` and `2` leave, an absent line `9` and a line `3` that runs only at other stops WHEN the model asks for the stop with line `9` and with line `3` THEN the two results differ in their message only
- GIVEN a stop with no departure in the next 60 minutes and two directions WHEN the model asks for it with an absent line and with a line that runs only at other stops THEN both results hold the two directions and no departure
- GIVEN a clearly closest stop taken in place of the name asked for (TTOOL-B1) WHEN the model asks with an absent line and with a line that runs only at other stops THEN both results hold the name asked for, the stop used and the instruction

## Acceptance criteria

- ABSENT-AC1 (ABSENT-B1): With a service calendar that holds a start date, an end date or an added date, the Python function says that a line is absent from the timetable for a number that no trip has and for a line whose trips run on no date that the timetable covers, and not for a line that runs only at other stops, nor for one that stops at the stop asked for
- ABSENT-AC2 (ABSENT-B2): For an absent line the function gives, as the first and the last date, the earliest and the latest of all start dates, end dates and added dates of the calendar, and a removed date counts for neither
- ABSENT-AC3 (ABSENT-B3, ABSENT-B4): For an absent line the tool's message is, word for word, that of ABSENT-B3 when a tram of another line leaves the stop in the next 60 minutes and that of ABSENT-B4 when none does, with the line asked for, the stop's name as the timetable writes it and the two dates written like `5 April 2027`
- ABSENT-AC4 (ABSENT-B3, ABSENT-B4): The messages of ABSENT-B3 and ABSENT-B4 are not given for a line that runs only at other stops, nor for one that stops at the stop only on other dates or only later than 60 minutes from now
- ABSENT-AC5 (ABSENT-B5): Apart from the message, the result for an absent line is that for a line that runs only at other stops, with trams of other lines, with none and with directions, and for a clearly closest stop
