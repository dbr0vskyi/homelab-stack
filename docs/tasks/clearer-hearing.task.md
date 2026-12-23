# The speaker copes with what it hears wrongly

In a test of 34 spoken questions on 23 December 2026 the speaker answered all of them, but three things went wrong. A question about the weather in Paris was written down as "the way the life" and answered as one about life there. An unclear stop name led to "there is no such stop" with no name offered. And in 2 of 10 interruptions a scrap of sound right after "Hey Jarvis" was taken for a question and answered.

Everything below was measured by the operator before this task, with made-up questions, computer voices and files. No sound was played.

## 1. Misheard questions

The gateway adds a line to the instructions of every spoken turn (`INSTRUCTION_LINE`, `run_turn(lines=…)`). A second line is to tell the agent that the question comes from speech recognition. This wording was tried with the real model; keep it word for word, as one string:

> The question was written down by speech recognition, which often puts a wrong word that sounds alike. When its words do not fit together, or name a thing that people do not speak of, take the everyday question that sounds the same: 'set the tie burr' is 'set the timer', 'a bed thyme story' is 'a bedtime story'. Answer that question without a word about the mistake. When you cannot tell what was meant, ask back in one short question. Take a question that makes sense just as it is written. Give a tool the name of a stop or place as it was heard, however odd it is.

It belongs to spoken turns only: the questions of `homespeaker ask` and of the Telegram bot are typed.

`evals/misheard.yaml` is new and already in the branch this task starts from. It holds misheard, unclear and correct questions that only look odd, in the format of `evals/golden.yaml`, with the same fixed data. Its questions are made up. The operator's results, as passes of runs, each case 6 times (3 times without the line):

| | without the line | with it |
|---|---|---|
| misheard | 39 of 51 | 90 of 102 |
| unclear: asks back | 6 of 9 | 18 of 18 |
| correct: taken as written | 45 of 45 | 90 of 90 |
| golden cases with the lines of a spoken turn | 60 of 60 | 118 of 120 |
| the two golden cases of an unknown stop, 30 times each | 55 of 60 | 59 of 60 |

`homespeaker eval` runs only the golden cases, with the instructions of `ask`. It needs a way to run another case file with the lines of a spoken turn, so that this measurement can be repeated; the default stays as it is. The operator runs it with the real model after the run: the run itself has no API key and its tests use none.

## 2. Unknown stops

Method: 75 stop names of the current timetable, each asked for by 3 voices, written down by the gateway's own speech-to-text: 225 names. For 148 of them the board selects no stop and the tool takes none. The right stop is among the names offered:

| | right stop offered, of 148 | no name offered |
|---|---|---|
| today: likeness by spelling of 0.7 or more, up to 5 names | 47 | 98 |
| the higher of likeness by spelling and by sound, 0.55 or more, up to 3 | 123 | 14 |
| the same with 0.60 | 117 | 21 |
| the same with 0.50 | 128 | 4 |
| by spelling alone, 0.55 or more, up to 3 | 112 | 21 |

Likeness by sound, as measured. Fold the name, drop what is no letter, digit or space, and then replace in this order: `sch`→`s`, `szcz`→`s`, `sz`→`s`, `cz`→`c`, `ch`→`h`, `sh`→`s`, `rz`→`z`, `zh`→`z`, `dz`→`z`, `ck`→`k`, `ph`→`f`, `th`→`t`, `qu`→`kw`, `x`→`ks`, `w`→`v`, `ow`→`ov`, `j`→`y`, `tz`→`c`, `ts`→`c`, `ie`→`e`, `ee`→`i`, `oo`→`u`, `ou`→`u`, `y`→`i`, `q`→`k`; then `c` before `a`, `o`, `u`, `k`, `l`, `r`, `t` or at the end of the name → `k`; then every doubled letter once. The likeness is 0.6 times the match share of the two without spaces plus 0.4 times that of their consonants alone, the highest over the whole stop name and each run of as many words as the asked name has. A simpler rule that reaches at least 120 of the 148 by the same method is as good, but this one is measured; the measurement stays outside the repository.

At 0.55 names of places that are no stop get offers too ("Berlin", "Hogwarts"). They are offers, not answers: the tool's result says that no stop has the name, gives the up to 3 names, and tells the agent to say so and ask whether one of them is meant, or, when the name is clearly another place, to say only that no tram stop has it. Without any similar name today's words stay.

Unchanged: which name selects a stop, when the tool takes the clearly closest stop by itself (likeness by spelling only, 0.8 with a lead of 0.1), and what a name contained in several stop names gives. `homespeaker trams next` prints the same names as the tool gives.

## 3. A scrap of sound after an interruption

"Hey Jarvis" during an answer silences the speaker and starts a new turn at once. In 2 of 10 such turns the gateway heard "speech" that was over about 0.17 s after the turn's first sound, waited for the end pause and had it transcribed; speech-to-text invented words. Whether it was the end of the wake word or a rest of the answer is not known.

Method: the gateway's own detector, fed with files; six voices at three speeds and three levels; the time from the turn's first sound to the last moment the detector reports speech.

| Said right at the start of the turn | earliest end of speech |
|---|---|
| "No." | 0.29 s |
| "Stop.", "Yes." | 0.32 s |
| "Why?" | 0.35 s |
| "Okay." | 0.42 s |
| "What time is it?" | 0.67 s |
| the same words 0.3 s after the start | 0.61 s |
| a leftover of 0.15 to 0.2 s, of "Hey Jarvis" or of an answer | 0.19 to 0.32 s, median 0.22 to 0.26 s |

So in a turn that follows an interruption, speech that is over less than 0.28 s after the turn's first sound is no question. The gateway forgets it and goes on listening for the rest of the 5 seconds, so that a question said after it, in the same breath or 3 seconds later, is heard from its first word. When none comes, the turn ends as one without speech does. "Goes on listening" is on purpose instead of ending the turn: ending it would lose the question of someone who draws breath after "Hey Jarvis".

A question that begins within the end pause after the scrap is one recording with it; nothing of the question is cut.

For the next test with sound the gateway logs each dropped scrap at DEBUG: when its speech ended and how loud it was, and no word.

## Limits

- Do not change `evals/golden.yaml`, `tests/test_trams_speed.py`, `src/homespeaker/telegram/`, `src/homespeaker/brain/`, `src/homespeaker/tracing.py` or the firmware. `evals/misheard.yaml` is the operator's: do not change it either.
- Another task is changing `settle` in `src/homespeaker/gateway/turn.py` and `src/homespeaker/gateway/hand_over.py`. Leave `settle` and `hand_over.py` alone, and keep other changes to `turn.py` small.
- No new dependency. Tests never touch the network and need no speech models.
- This repository is public: no names of networks, hosts, users or people, and no hint at where the home is. Examples of stops are those the documents already use.
- `tests/test_trams_speed.py` can fail when the machine is busy.

## Acceptance criteria

1. Every spoken turn, a follow-up turn included, gives the agent the line above, word for word, beside today's line; `homespeaker ask` and the Telegram bot do not.
2. `homespeaker eval` can run another case file, and can add the lines of a spoken turn; without these options it does what it does today. `evals/README.md` says how to run `evals/misheard.yaml`.
3. For a name that no stop name contains, and for which the tool takes no stop, its result holds the up to 3 stop names that are most alike by spelling or by sound with a likeness of 0.55 or more, the most alike first, and no departure. It tells the agent to say that no stop has the name and to ask whether one of these is meant.
4. A name with no stop name that alike gives today's words, and every name that selects a stop or is taken for the clearly closest one today gives the same stop as before.
5. In a turn that follows an interruption, speech that is over less than 0.28 s after the turn's first sound is not transcribed, not answered, not noted and not in the conversation, and the turn goes on listening: speech that begins later within the 5 seconds is recorded from its first word, and without it the turn ends as a turn without speech.
6. In every other turn, and for speech that ends 0.28 s or later, nothing changes.
7. A dropped scrap writes one DEBUG line with the time its speech ended and its level, and no word.
