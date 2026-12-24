# Triage: tram-hearing-2

## Task

Source: `docs/tasks/tram-hearing.task.md`, which is the task and holds the measurements and the exact wordings. A recording whose first transcript sounds like a tram question is transcribed again with the busiest stops in the hint; part of a stop name counts only from the start of a word; every tram answer names its stop.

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

"The ten words" (criterion 1) are `tram`, `trams`, `train`, `trains`, `line`, `stop`, `stops`, `leave`, `leaves`, `rondo`. "The line of the prompt above" (criterion 12) is, word for word:

> Say with every tram you name where it goes, such as "tram 8 towards Borek Fałęcki in four minutes". Name the stop once in every answer about trams, by the name in the result. When no tram leaves, say in one sentence that none does towards the directions the result holds, such as "no tram leaves Wawel in the next hour towards Bronowice or Kombinat". When the person asked for the next tram, name one tram, not the one after it. When the person named a direction, the next tram is the next one that goes there: say nothing about trams that go elsewhere.

## Intent

- Goal: a spoken tram question is answered for the stop that was said far more often, and when it is not, the person hears which stop the answer is for.
- In scope: a second transcription of a recording that sounds like a tram question, in the gateway and `voice-check`, with its hint, choice of text, time limits and log rules; reusing what was read of the sound; matching part of a stop name from the start of a word; the field `stop` in the tram tool's result, also in evaluations; the two changes of the one prompt line; removing `Bronowice` from the place-name list.
- Out of scope: any change under `evals/` (cases or scores), so `homespeaker eval-check` fails on the branch until the operator has evaluated, which is expected; changes to `src/homespeaker/brain/`, `src/homespeaker/telegram/`, `src/homespeaker/tracing.py`, `tests/test_trams_speed.py` and the firmware; downloading the timetable ahead of time; a question back by the gateway, also when the two texts name different stops; a rule for noise after an answer; new settings or dependencies; a list of busy stops in the repository; changes to the tool's description or to `homespeaker trams next` output; tests that measure hearing or the model's wording (stand-ins only).
- Assumptions:
  - A1: a text "holds" one of the ten words only as a whole word, a word being a run of letters and digits (the meaning section 2 of the task gives a word start), so `stopped` and `online` open nothing. If wrong: the second hearing opens for other texts and its trigger behaviour is rewritten.
  - A2: every rule about the transcript (words of ending and no words in a follow-up turn, the word of silence, the DEBUG line, the question asked, the trace, the conversation) applies to the text that counts after both hearings. If wrong: a follow-up turn ends or is kept on the wrong text.
  - A3: with no name in the settings or the list, the first hearing has no hint and a second hearing still follows the ten words, its hint listing the 20 busiest stops (0 names is fewer than 25). If wrong: one scenario of the second hearing is reversed.
  - A4: the replaced first text goes to no trace, conversation, journal or case; only the text that counts does. If wrong: `tracing.py` or records change, which the task forbids for tracing.
  - A5: "the voice agent" (criterion 12) is the text agent with its prompt `src/homespeaker/instructions.md`, so `ask`, the gateway, `voice-check` and evaluations all send the line. If wrong: the line has to differ by caller.
  - A6: the brain uses the same tram tool, so its results hold `stop` too, with no change under `src/homespeaker/brain/`. If wrong: the field has to be kept out of the brain's results.

## Existing documents

- `docs/specs/voice-turn.spec.md`: the one transcription of a recording, the hint (TURN-B16, B34 to B37), the 12 second limit (TURN-B28), dropped noise words (B29), log level (B20), trace times (B21), no audio written (B18). Nothing on a second transcription. The task says it has 28,662 of 30,720 bytes.
- `docs/specs/follow-up-turn.spec.md`: words of ending (FUP-B7), a turn without words (FUP-B6), no log of speech not meant for the speaker (FUP-B13).
- `docs/specs/question-recording.spec.md`: a wake-word turn from which no word is written ends with no model call.
- `docs/specs/stop-names.spec.md`: which stop a name selects (TRAM-B3), which names are offered (TRAM-B4), likeness (TRAM-B40, B41, STOP-B1 to B3). "Contains" means anywhere in the name.
- `docs/specs/tram-departures.spec.md`: the departure function and its records (TRAM-B23), a stop as every platform of a name (TRAM-B1); no busiest stops, and no name of the stop for a result without departures except for a line that never stops there (TRAM-B44).
- `docs/specs/tram-timetable.spec.md`: when the timetable is downloaded, the cached copy (TRAM-B27 to B29, B42).
- `docs/specs/tram-departures-tool.spec.md`: the tool's results and description; no field `stop`.
- `docs/specs/text-agent-instructions.spec.md`: the sentences of the prompt line (AGT-B68 to B71); no sentence naming the stop.
- `docs/specs/agent-evaluation.spec.md`: the fixed data of evaluated tools (AEV-B4, B19, B42).
- `docs/specs/speaker-setup.spec.md`: what the speaker's guide says goes to Claude and is not kept (SPS-B22, B23).
- `docs/adr/speech-to-text-hint-lists-place-names-after-the-question.adr.md`: the form of the hint and the order of its names; the criteria keep both.
- `docs/adr/whisper-runs-as-a-program-of-its-own.adr.md`: Whisper as a process replaced after a 12 second limit; the 4 second limit of a second hearing is tighter and does not contradict it.
- `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md`: model, short input, one attempt, example questions as the hint.

## Uncertainties

- U1 names: is a busy stop "among" the first hint's names when it is written differently only in case or Polish diacritics (a setting `lagiewniki`, a timetable `Łagiewniki`)? TURN-B36 treats only names written the same way as one. Shapes whether such a stop is listed twice and takes one of the 25 places. Route: docs
- U2 limits: from which moment do the 4 seconds of the first and of the second hearing count: from when speech-to-text is given the recording, as TURN-B28 counts its 12, or also over the wait for a process that is loading or busy with an earlier recording? Shapes when a second hearing is skipped or given up. Route: docs
- U3 terms: what does a text that holds one of the ten words only inside a sound label such as `(train horn)` count as? Today a text of only labels is no words (`src/homespeaker/voice/speech_to_text.py`, lines 96-99), and a label beside words stays in the text. Detail of the trigger. Route: plan
- U4 data: how does the speech-to-text program know that a second request is for the recording it read last, and what counts as the same timetable copy for the list of busy stops that is made once for each? Detail. Route: plan
- U5 side effects: is a replaced first text logged at `DEBUG` or not at all, and if logged, how is a follow-up turn's line held until the turn counts as meant for the speaker? Detail. Route: plan
- U6 dependencies: how is the sound-reading step of faster-whisper reused across two calls for one recording, with the cut input of `src/homespeaker/voice/whisper_program.py`? Detail. Route: plan
- U7 failures: what happens to a second hearing when a wake word ends the turn during either hearing, and which line logs a second hearing that was given up? Detail; TURN-B14 and B15 already hold. Route: plan
- U8 scope: do the README, the setup guide or `CHANGELOG.md` say anything about the second hearing? Detail. Route: plan
- U9 existing behaviour: with a match that must start at a word, how do an empty asked text and one that begins with a sign behave (`tests/test_trams_stops.py` expects an empty text to select the only stop)? Detail. Route: plan

## Gaps

- G1 spec gap: hearing a recording a second time (when, which text counts, the two 4 second limits, giving up, gateway and `voice-check`, stage time over both). No spec owns it yet; `voice-turn.spec.md` has little room, so a spec of its own. Searched `docs/specs/` for "second hearing", "heard twice", "transcribed twice", "second time": nothing on transcription. Findable
- G2 spec gap: the second hint (first hint's names, then busy stops, at most 25, none from 25 on, none without a usable timetable copy). Owner: the new spec of G1, with the hint's form in `docs/specs/voice-turn.spec.md`. Searched `docs/specs/` for "busiest", "most calls", "second hearing": nothing. Findable
- G3 spec gap: the departure board's busiest stops (most calls on any date, platforms of one name together, alphabetical ties, the timetable's names, from the cached copy however old, never downloading). Owner: `docs/specs/tram-departures.spec.md`, with the copy's rules in `docs/specs/tram-timetable.spec.md`. Searched `docs/specs/` for "busiest", "most calls": nothing. Findable
- G4 spec gap: reusing what speech-to-text read of the sound for both hearings, never that of another recording, kept in memory only. Owner: the new spec of G1. Searched `docs/specs/` for "encoder": nothing; TURN-B18 states only that no audio is written. Findable
- G5 spec update: the hint, time limit and trace time rules of one transcription. `docs/specs/voice-turn.spec.md` states them as if there were one hint and one request (TURN-B16, B21, B28, B34 to B37); B37 says no hint without a place name, and B28 gives 12 seconds. Findable
- G6 spec update: logging of a replaced first text. TURN-B20 (`voice-turn.spec.md`) and FUP-B13 (`follow-up-turn.spec.md`) speak of the transcript, which a replaced text is not. Findable
- G7 spec update: part of a stop name counts from the start of a word. `docs/specs/stop-names.spec.md` states "contains" (TRAM-B3, B4); TRAM-B40, B41, STOP-B1 there and AGT-B31, TTOOL-B1, TTOOL-B9 in `tram-departures-tool.spec.md` build on it. Findable
- G8 spec update: the tram tool's result names its stop in `stop` whenever it holds `departures`. `docs/specs/tram-departures-tool.spec.md` states no such field. Findable
- G9 spec update: the departure function gives the stop's name also with no departure. `docs/specs/tram-departures.spec.md` puts the name only on departure records (TRAM-B23) and on a line that never stops there (TRAM-B44), and `DepartureBoard` in `src/homespeaker/trams/board.py` holds none. Findable
- G10 spec update: the prompt line. `docs/specs/text-agent-instructions.spec.md` has no sentence on naming the stop, puts the sentence of AGT-B69 right after that of AGT-B68 and gives its old example. Findable
- G11 spec update: the fixed departures of an evaluation give the stop's name, for stops with no departure too. `docs/specs/agent-evaluation.spec.md` (AEV-B4) says only that the call is answered as `ask` would answer it. Both evaluations read `src/homespeaker/fixed_trams.py`. Findable
- G12 spec update: which names the repository's place-name list holds (`Bronowice` goes). TURN-B16 says listed names are hinted; no behaviour names the list's content, and none may be needed. `tests/test_place_names.py` expects `Bronowice`. Findable
- G13 existing behaviour: a text of only sound labels or signs counts as no words (`src/homespeaker/voice/speech_to_text.py`, lines 96-99; `tests/test_speech_to_text.py`, lines 214-220), which decides whether a second hearing follows and whether an empty second text counts. Owner: `docs/specs/voice-turn.spec.md`. Searched `docs/specs/` for "BLANK_AUDIO", "sound label", "in brackets": nothing. Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
