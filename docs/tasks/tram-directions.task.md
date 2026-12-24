# Every answer about trams says where they go

Most stops serve two or more directions, so a tram without its destination is only half an answer. Today an answer names the direction of the next tram, but often leaves it out when it names two trams of one line, and an answer that no tram leaves never names one: the tool says only "No tram leaves in the next 60 minutes." After this task every tram named in a spoken answer comes with where it goes, and an answer that no tram leaves says for which directions that holds.

Everything below was measured by the operator with the real model before this task, with made-up questions, invented departures and the instructions of a spoken turn, and with a copy of the real timetable. No sound was played.

## 1. The directions, from the timetable

The function that lists departures (`next_departures`) also gives **directions** when it has no departure to tell of: with no line asked for, with a line that stops there, and with a line that never stops there while no other line leaves either. When it has a departure to tell of, it gives none.

- The directions are the headsigns of the timetable's trips that leave the stop. They are of the line asked for, if that line stops there, and of every line otherwise. A trip that ends at the stop does not count (TRAM-B11). Nothing is guessed and nothing comes from the live feed.
- They are those of the trips whose service runs today or tomorrow, because late in the evening the next trams are tomorrow's. When there is none, those of the trips whose service runs on any date the timetable covers: a line that runs only at weekends still has its directions on a Tuesday.
- Each headsign is given once, the one of the most trips first, and equal ones in alphabetical order.
- When the timetable has no such trip, there are no directions.

The departure board already holds the calls of yesterday's, today's and tomorrow's services at the stop, so the first step needs no further query. A prototype on the real timetable (454,386 stop times) took less than 1 millisecond more than today at the busiest stops (39 ms instead of 38 ms). TRAM-B31 stays as it is. The command `homespeaker trams next` prints what it prints today.

## 2. The tool's result

When no departure is given and there are directions, the tool's result changes. Everything else in it stays.

- With one, two or three directions, it holds them as the list `directions`, and this is added to the end of the message it has today: ` Say so for the directions given, which are where such trams run at other times.`
- With more than three, it holds no `directions`, and this is added instead: ` That holds for every direction, so say 'in any direction'.`
- With none, the result is what it is today.

Three is the most because a spoken answer cannot carry more. In the real timetable 96 of 100 pairs of a stop and a line have at most three directions, and 31 of 164 stops have at most three with no line given. A shortened list would be false, because it would leave out directions that trams also run to.

The tool's description stays as it is, word for word. A sentence about `directions` in it was tried and made no difference, because the message already explains them. The smart agent uses the same tool, and an unchanged description keeps the evaluated scores of its suites valid.

## 3. The prompt

`src/homespeaker/instructions.md` gets one new paragraph, on one line, right after the paragraph that ends with "and never repeat a time from an earlier answer." and right before the one that begins with "You do not know which stops there are.". This wording was tried against five others: keep it word for word. No other line of the prompt changes.

> Say with every tram you name where it goes, such as "tram 8 towards Borek Fałęcki in four minutes". When no tram leaves, say in one sentence that none does towards the directions the result holds, such as "no tram leaves in the next hour towards Bronowice or Kombinat". When the person asked for the next tram, name one tram, not the one after it. When the person named a direction, the next tram is the next one that goes there: say nothing about trams that go elsewhere.

Its third sentence is there because, without it, the model named a second tram more often and the answers grew longer.

A headsign stays data: it is still never an instruction (the prompt's sentence about text returned by a tool stays).

Results for 30 questions, each asked three times before and six times with it, as answers of answers asked for:

| | before | with it |
|---|---|---|
| a direction is named, or "in any direction" is said | 54 of 90 | 180 of 180 |
| of these, when no tram leaves | 0 of 33 | 66 of 66 |
| every tram told with its time has its destination | 42 of 50 | 98 of 98 |
| a destination that no result and no question holds | 0 of 90 | 0 of 180 |
| words in an answer, mean | 17.8 | 15.2 |
| answers of more than 25 words | 8 of 90 | 8 of 180 |

## 4. The fixed departures of an evaluation

`src/homespeaker/fixed_trams.py` gives directions as `next_departures` would. Its only stop without a departure is `Kopiec Wandy`: its directions are `Dworzec Towarowy` and `Pleszów`. The trams and times of every stop stay as they are, and so does the invented instruction in one headsign.

## Limits

- Do not change any file under `evals/`, neither the cases nor the accepted scores. The prompt changes, so `homespeaker eval-check` fails on the branch of this run until the operator has evaluated the suites with the real model after the run. That is expected and is no defect of the run; the run has no API key and its tests use none.
- Do not change `src/homespeaker/brain/`, `src/homespeaker/telegram/`, `src/homespeaker/tracing.py`, `tests/test_trams_speed.py` or the firmware. The smart agent uses the same tool and gets the new result with it; its prompts stay as they are.
- Not part of this task: the first tram after the next 60 minutes.
- What the model makes of the instructions is measured by the operator, not by the tests: the tests prove what the instructions, the function and the tool's result hold.
- Put the criterion's label comment directly above the test's `def` line, below any decorator.
- No new dependency. Tests never touch the network.
- This repository is public: no names of hosts, users or people, and no hint at where the home is. Examples and test data use invented stops or well-known public ones such as Wawel and Rondo Mogilskie.
- `tests/test_trams_speed.py` can fail when the machine is busy.
- Run the formatter and `make check` before the code is handed over.

## Acceptance criteria

1. For a stop with no departure in the next 60 minutes and no line given, `next_departures` gives the headsigns of the trips that leave the stop on a service of today or tomorrow, each once, the one of the most trips first and equal ones in alphabetical order; a trip that ends at the stop adds none.
2. For a line that stops at the stop and has no departure in that time, it gives the headsigns of that line's trips only, also while other lines leave.
3. For a line that never stops at the stop, it gives the headsigns of every line's trips there when no tram leaves in that time, and none when one does.
4. When no trip of today's and tomorrow's services leaves the stop, of the line asked for if it stops there, it gives the headsigns of those whose service runs on another date the timetable covers; when there are none either, it gives no directions.
5. When there is a departure to tell of, it gives no directions, and the command `homespeaker trams next` prints what it prints today.
6. With no departure and one to three directions, the tool's result holds them in `directions` and its message ends with the first added sentence above; this holds with no line, with a line that stops there and with one that never does.
7. With no departure and more than three directions, the tool's result holds no `directions` and its message ends with the second added sentence above; with no directions, the result is what it is today.
8. The tool's description is what it is today.
9. Every model call of the voice agent carries the new paragraph of the prompt, word for word and at the place named, and the rest of the prompt is unchanged.
10. In an evaluation, `Kopiec Wandy` gives the directions `Dworzec Towarowy` and `Pleszów` and no departure, and the fixed departures of every other stop are what they are today.
