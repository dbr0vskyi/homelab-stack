# The tram tool says when a line is in no part of the timetable

Today a line that does not stop at a stop gives one message, `Line N never stops at S, and the line may have been misheard`, also when no tram of that line runs anywhere, for example because the line is suspended for months. The person then thinks that they were misheard or have the wrong stop. The tool must tell the two cases apart:

- **The line runs elsewhere:** the message stays as it is today, word for word (TTOOL-B5, TTOOL-B6).
- **The timetable has no such line at all:** no trip of the line (TRAM-B43) runs on any date that the timetable covers, at any stop. The result holds the same departures, directions and other fields as in the first case, with one of these two messages instead, in which N is the line asked for, S the timetable's name of the stop, and A and B the first and the last date that the timetable's service calendar covers, written like `9 March 2026`. That first date is the earliest and that last date the latest of all start dates, end dates and added dates in the calendar:

> The current timetable, for A to B, has no line N at any stop. This tool does not know why, and the number may also have been misheard. These are the next trams of the other lines at S. Say in one short sentence, with no stop in it, that line N is not in the current timetable at all, and in another which tram leaves S next, with its line, headsign and minutes.

> The current timetable, for A to B, has no line N at any stop. This tool does not know why, and the number may also have been misheard. No tram leaves S in the next 60 minutes. Say in one short sentence, with no stop in it, that line N is not in the current timetable at all, and in another that no tram leaves S in that time.

The second one is for a stop that no tram leaves in the next 60 minutes; the sentence about directions (TTOOL-B16, TTOOL-B17) follows it as it follows today's. The Python function `next_departures` gives the tool what it needs: whether the line is in the timetable at all, and the two dates.

The wording was tried with the real model, with questions about lines that run nowhere: keep it word for word. All 51 answers that the voice agent gave itself said that the line is not in the timetable, 44 of them that this holds for every stop, and all of them named the stop; with today's message none did. None invented a reason. Asked "why", the voice agent hands over to the smart agent, which looks for the reason on the web and says when it finds none; no prompt needs a change for that.

The fixed departures of an evaluation (`src/homespeaker/fixed_trams.py`) hold no timetable, so they say themselves which lines are in it: those of their departures and, in addition, line `6`, which a case asks for at a stop that it does not serve. That case then gets the message it gets today. Every other line is in no part of the fixed timetable, which covers 9 March 2026 to 7 June 2026.

The tool's description says today that the message tells when a line never stops at the stop. That stays true, and the description stays word for word. The output of `homespeaker trams next` stays as it is.

## Limits

- Do not change `src/homespeaker/brain/`, `src/homespeaker/telegram/`, `src/homespeaker/tracing.py`, `src/homespeaker/gateway/`, any prompt file, any file under `evals/`, `tests/test_trams_speed.py` or the firmware. No new setting and no new dependency. The scores and reports of the evaluation suites are measured by the operator after the run: run no suite.
- The question whether the line is in the timetable is asked only when the line never stops at the stop, so every other call reads what it reads today. No call requests the live feed or the timetable more often than today.
- Put the criterion's label comment directly above the test's `def` line, below any decorator, with the id written out in full (`# TRAM-AC44`), not as a range.
- Every criterion of a spec that this change adds or rewords, and every old criterion of a behaviour whose words it changes, needs a test that carries its id: the run's last check looks for that. Before the code is handed over, compare the specs with the base commit and see that each such id stands above a test that is not skipped.
- Describe the new behaviour in a new spec, `docs/specs/absent-tram-line.spec.md`; `tram-departures.spec.md` is nearly at its size limit. Reword an old behaviour or criterion only where this change makes it false, as for the message of TTOOL-B5 and TTOOL-B6 and the fixed data of AEV-B19.
- Tests never touch the network. Every criterion below is proved by a test, none by a command that somebody runs.
- Test data are fake, with public stops such as Wawel, Rondo Mogilskie or Rondo Grzegórzeckie. This repository is public: no names of hosts, users or people, and no hint at where the home is.
- `tests/test_trams_speed.py` can fail when the machine is busy.
- Run the formatter and `make check` before the code is handed over.

## Acceptance criteria

1. For a line of which no trip runs on any date that the timetable covers, at any stop, the tool's result holds the first message of this task when a tram of another line leaves the stop in the next 60 minutes and the second when none does, with the line, the timetable's name of the stop and the first and the last date that the timetable covers.
2. For a line that runs on some date at another stop and never stops at the one asked for, the messages are those of today, word for word; and a line that stops there on other dates or at other times gets what it gets today.
3. Apart from the message, the result of criterion 1 holds what it would hold for a line that never stops at the stop, also when a clearly closest stop is taken in place of the name asked for, and the directions with their sentence when no tram leaves.
4. In an evaluation a call for line 6 at a stop that it does not serve gives the message of today, and one for a line that the fixed data do not name gives a message of this task with the dates 9 March 2026 and 7 June 2026; every case's other results stay as they are.
