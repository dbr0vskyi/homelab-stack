# When a line never stops at a stop, say so and what leaves there instead

Speech recognition can turn an ordinary word into a line number, and people get line numbers wrong. The tool `tram_departures` then says only "No tram of line 6 leaves this stop in the next 60 minutes." The agent repeats it with confidence. It sounds as if line 6 came later, and the person who never asked for a line gets no tram at all.

The tool should tell "this line never stops here" apart from "no tram of this line in the next hour". In the first case it should also give the next trams of the other lines, so that the answer helps even when the line was misheard. It is issue 25.

## What was measured before the task

A try with the real model, the fixed tram data of the evaluation, 6 questions about a line that is not among the stop's lines (such as "When does tram 6 leave Rondo Mogilskie?"), 10 runs of each:

| The tool's message | Says that the line does not stop there | Names the next tram | Over 25 words |
| --- | --- | --- | --- |
| today's | 0 of 60 | 0 of 60 | 0 |
| "Line 6 never stops at Rondo Mogilskie. These are the next trams of the other lines there." | 60 of 60 | 60 of 60 | 6 |
| the message below | 60 of 60 | 60 of 60 | 0 |

The third message is the one to use, with the line asked for and the stop's name:

> Line 6 never stops at Rondo Mogilskie, and the line may have been misheard. These are the next trams of the other lines there. Say in one short sentence that line 6 does not stop there, and in another which tram leaves next, with its line, headsign and minutes.

In that try the tool's description had one more sentence: "When a line never stops at the stop, the result's message says so and the departures are those of the other lines." A typical answer was "Line 6 does not stop at Rondo Mogilskie. The next tram there is line 4 to Wzgórza Krzesławickie, leaving in 3 minutes."

The run cannot call the real model. The operator measures the finished change, so the documents quote these numbers and say that they come from a try before the change was built.

## Decided

- A line stops at a stop when any trip of that line in the current timetable calls at any platform of the stop, on any date that the timetable covers and also as the trip's last stop. So a night line, or one that runs only at weekends, is not said never to stop there. Today's answer stays for it.
- A line number that no tram has at all is treated the same way as one that never stops there.
- Telling the two cases apart costs no second request for the live feed, and no second call of the tool by the model.
- `homespeaker trams next` keeps what it prints: somebody who types a line number has not been misheard. What the command prints could change later; that is not part of this task.
- The fixed trams of the evaluation hold one hour and no timetable. There, a line that is not among a stop's departures counts as one that never stops there.

The change stays within `src/homespeaker/trams/`, `src/homespeaker/fixed_trams.py`, their tests and their documents: other work changes the gateway and the agent's instructions at the same time. `evals/golden.yaml` is the owner's and stays exactly as it is. Tests never touch the network or a real model. The repository is public: examples use only well-known stops, such as Rondo Mogilskie and Wawel.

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
