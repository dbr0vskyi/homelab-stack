# A tram question is heard twice, and its answer names the stop

Speech-to-text gets a few place names as a hint and writes those well, but it rarely writes another stop's name right: of 240 spoken questions about busy stops, 57 came out with the right stop. The speaker then asks back, or answers for a wrong stop without anybody noticing, because the answer does not say which stop it is for. After this task a question that sounds like one about trams is transcribed a second time with the busiest stops as the hint, a part of a stop's name counts only from the start of a word, and every answer about trams names its stop.

Everything below was measured by the operator before this task, on a Mac, with synthetic speech of 8 voices that was never played aloud, each question once clean and once with a room's echo and noise, with the project's speech-to-text model, a copy of the real timetable and, for the answers, the real model.

## 1. The second hearing

The gateway and `voice-check` transcribe a recording as today, with today's hint. When that first text sounds like a tram question, they transcribe the same recording once more with another hint, and the second text takes the place of the first.

- **When.** The first text sounds like a tram question when it holds one of these words, in any letter case: `tram`, `trams`, `train`, `trains`, `line`, `stop`, `stops`, `leave`, `leaves`, `rondo`. Speech-to-text often writes `train` for `tram`. This opened the second hearing for 421 of 432 tram questions. A text that holds only words of ending, such as "Stop." (FUP-B7), gets no second hearing.
- **The hint** has the form of today's (TURN-B34): `When is the next tram? Tram 8 leaves A, B, C.` It lists every name of today's hint, in today's order, and then the 20 busiest stops of the timetable that are not among them yet, the busiest first. The list has 25 names at most, because the model reads only the last 223 tokens of a hint and 23 names take about 180: with more than 5 names in today's hint, fewer busy stops follow. When today's hint holds 25 names or more, there is no second hearing.
- **The busiest stops** are those with the most calls in the cached timetable, whatever the date; the platforms of one name count together, and equal ones come in alphabetical order. The names are the timetable's. They are read from the copy that is there, also an old one: this never downloads anything. Without a usable copy there is no second hearing. No list of them is in the repository. The query takes 0.1 s on the Mac, so it is made once for each timetable copy and not again for every question, outside the event loop.
- **Which text counts.** The second one, if it holds one of the ten words too. Otherwise the first one stays. This also drops the rare second text in which speech-to-text repeats a syllable without end.
- **Time.** There is no second hearing when the first took more than 4 seconds. A second hearing that has not ended after 4 seconds, or that fails, is given up: the first text counts, the turn goes on as if there had been no second one, and a new speech-to-text process is made ready as TURN-B28 says. The time limits of the turn stay as they are. The stage time in the trace covers both hearings.
- **Cheaper.** Most of the first hearing's work is reading the sound (Whisper's encoder), which does not depend on the hint. The speech-to-text program keeps that result for the recording it transcribed last, and a second request for the same recording uses it. The words were the same in 47 of 47 recordings, and the second hearing took 0.16 s in place of 0.24 s. The recording and that result stay in memory only, and the next recording replaces them.
- The words of the first text are treated in logs as those of the transcript (TURN-B20, FUP-B13): `DEBUG` only, and never for a follow-up turn that was not meant for the speaker.

`src/homespeaker/place_names.txt` loses the name `Bronowice`: no stop of today's timetable has it.

The gateway does not ask which stop is meant when the two texts name different ones. In 420 tram questions that happened twice; the second text was right once, and both were wrong once, so a question back would have helped nobody. When only the first text named a stop, 19 times, it was the right one once.

What the tram tool does with the stop of each text, for 240 questions about 15 busy stops and 192 about 12 others:

| | right stop | asks back with the right stop | another stop | not found |
|---|---|---|---|---|
| busy stops, today | 57 | 130 | 7 | 46 |
| busy stops, heard twice | 172 | 48 | 1 | 19 |
| other stops, today | 35 | 101 | 15 | 41 |
| other stops, heard twice | 46 | 86 | 7 | 53 |

(These were measured with the busiest 20 alone as the second hint. The names of today's hint stay in front because a stop outside the busiest 20 is lost otherwise: `Wawel` came out right in 73 of 80 questions with them and in 9 of 80 without, and the busy stops about as often either way, 60 and 62 of 90.) With the finished code, whose second hint puts the names of today's hint first, and with 240 more questions about `Wawel`, `Teatr Bagatela` and `Łagiewniki`, 324 of 672 tram questions came out with the right stop (177 heard once) and 22 with another one (26 heard once). In 352 everyday questions, 192 of which hold a word such as "stop" or "leave", the second hearing put no stop into any, and 253 came out right with it against 246 without. The hint is not used for every question from the start, because speech-to-text then repeats a syllable without end in some short questions, such as "And at night?".

## 2. A part of a name counts from the start of a word

A text that is no stop's whole name selects a stop, or is offered stops, by the names that hold it only where it begins at the start of a word of the name (TRAM-B3, TRAM-B4). Today `war` selects `Dworzec Towarowy`, because the letters stand inside "Towarowy". A word starts at the start of the name and after every character that is no letter and no digit. Everything that builds on "no stop name contains the name" (TRAM-B40, TRAM-B41, STOP-B1, AGT-B31, TTOOL-B1, TTOOL-B9) follows this meaning, so a text inside a word is compared by likeness instead.

## 3. The tool's result names the stop

Every result of the tram tool that holds the field `departures`, also when the list is empty, also holds `stop`: the name of the stop it is for, as the timetable writes it. `next_departures` gives it to the tool. `stop_used`, `name_asked_for` and the instruction beside them stay as they are. The tool's description stays word for word, and the command `homespeaker trams next` prints what it prints today. The fixed departures of an evaluation give the stop's name as well.

## 4. The prompt

In `src/homespeaker/instructions.md` the line that begins with "Say with every tram you name where it goes" changes in two places and nowhere else. After its first sentence comes this one:

> An answer about trams names the stop once, as the result calls it, such as "from Wawel".

And the example of the sentence after that becomes "no tram leaves Wawel in the next hour towards Bronowice or Kombinat". The line then reads:

> Say with every tram you name where it goes, such as "tram 8 towards Borek Fałęcki in four minutes". An answer about trams names the stop once, as the result calls it, such as "from Wawel". When no tram leaves, say in one sentence that none does towards the directions the result holds, such as "no tram leaves Wawel in the next hour towards Bronowice or Kombinat". When the person asked for the next tram, name one tram, not the one after it. When the person named a direction, the next tram is the next one that goes there: say nothing about trams that go elsewhere.

Keep this wording word for word: others that say the same made the model take a misheard word literally in a question that has nothing to do with trams. "A life house" was understood as a lighthouse in 313 of 400 runs with "Name the stop once in every answer about trams, by the name in the result.", in 377 of 400 without a sentence about the stop and in 199 of 200 with this one. With 30 questions asked three times each the stop is named in 90 of 90 answers (68 before), a direction in 90 of 90 as before, and an answer has 15.3 words on average (15.2 before).

## Limits

- Do not change any file under `evals/`, neither the cases nor the accepted scores. The prompt changes, so `homespeaker eval-check` fails on the branch of this run until the operator has evaluated the suites with the real model after the run. That is expected and is no defect of the run; the run has no API key and its tests use none.
- Do not change `src/homespeaker/brain/`, `src/homespeaker/telegram/`, `src/homespeaker/tracing.py`, `tests/test_trams_speed.py` or the firmware.
- Not part of this task: downloading the timetable ahead of time, a question back by the gateway, and any rule for noise after an answer.
- How well speech is heard and what the model says is measured by the operator, not by the tests: the tests prove the rules with a stand-in for speech-to-text.
- No setting is added and no new dependency. Tests never touch the network and need no speech model.
- No recording is written to a file (TURN-B18).
- `docs/specs/voice-turn.spec.md` has 28,662 bytes of the 30,720 a spec may have. Give the second hearing a spec of its own if it does not fit.
- Put the criterion's label comment directly above the test's `def` line, below any decorator.
- This repository is public: no names of hosts, users or people, and no hint at where the home is. No stop is singled out as somebody's own in a comment, an order, a test or an example. Examples and test data use invented stops or well-known public ones such as Wawel, Rondo Mogilskie and Rondo Grzegórzeckie.
- `tests/test_trams_speed.py` can fail when the machine is busy.
- Run the formatter and `make check` before the code is handed over.

## Acceptance criteria

1. A recording whose first text holds one of the ten words, in any letter case, is transcribed a second time; one whose first text holds none of them, no word at all or only words of ending is transcribed once.
2. The second hint has the form of the first and lists every name of the first hint in its order, and then the 20 stops with the most calls in the cached timetable that are not among them, the most calls first and equal ones in alphabetical order; platforms of one name count together. The list never has more than 25 names, and there is no second hearing when the first hint has 25 or more.
3. Without a usable timetable copy there is no second hearing, and a second hearing never requests the timetable, also when the copy is from an earlier day.
4. The second text is the question when it holds one of the ten words; otherwise the first text is, also when the second one is empty.
5. With a first hearing of more than 4 seconds there is no second one; when the second one fails or has not ended after 4 seconds, the first text is the question, the turn is answered, and the next recording is transcribed.
6. The gateway, in turns of the wake word and in follow-up turns, and `voice-check` follow criteria 1 to 5, and the traced time of speech-to-text covers both hearings.
7. The speech-to-text program reads the sound of a recording once for both hearings, and the second hearing of one recording never uses what was kept from another.
8. The words of a first text that was replaced appear in no log line above `DEBUG`, and in none at all for a follow-up turn that was not meant for the speaker.
9. The repository's place-name list does not hold `Bronowice`.
10. A text that is no stop's whole name selects the only stop in whose name it stands at the start of a word; one that stands only inside words selects no stop by that and is compared by likeness, and only stop names that hold it at the start of a word are offered for a text that several hold.
11. Every result of the tram tool with `departures` holds `stop`, the timetable's name of the stop, with and without a departure, for a part of a name, for a clearly closest stop and for a line that never stops there; the tool's description and the output of `homespeaker trams next` are what they are today.
12. Every model call of the voice agent carries the line of the prompt above, word for word and where today's line stands, and the rest of the prompt is unchanged.
13. In an evaluation the fixed departures of every stop hold its name in the tool's result, and its trams, times and directions are what they are today.
