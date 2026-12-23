---
task: clearer-hearing
complexity: complex
status: planned
specs: [docs/specs/voice-turn.spec.md, docs/specs/question-recording.spec.md, docs/specs/stop-names.spec.md, docs/specs/tram-departures.spec.md, docs/specs/tram-departures-tool.spec.md, docs/specs/agent-evaluation.spec.md, docs/specs/voice-hand-over.spec.md, docs/specs/speaker-voice.spec.md, docs/specs/text-agent.spec.md]
---

# Plan: the speaker copes with what it hears wrongly

## 0. Hand-off

- Triage note: `docs/tasks/clearer-hearing.triage.md`
- Task and discovery hand-off: `docs/tasks/clearer-hearing.task.md`, `docs/tasks/clearer-hearing.handoff.md`
- Specs read: `docs/specs/voice-turn.spec.md`, `docs/specs/question-recording.spec.md`, `docs/specs/stop-names.spec.md`, `docs/specs/tram-departures-tool.spec.md`, `docs/specs/agent-evaluation.spec.md`, `docs/specs/voice-hand-over.spec.md`; by id only, `docs/specs/speaker-voice.spec.md` (SPK-B10, SPK-B11), `docs/specs/text-agent.spec.md` (AGT-B5) and `docs/specs/tram-departures.spec.md` (TRAM-B31)
- Files opened beside the reading list: the tests under `tests/` that reach the changed code, to find what pins it; `tempergraph.commands.json` and `Makefile` for the commands; `src/homespeaker/voice/stages.py` and `src/homespeaker/telegram/bot.py` to see which programs reach the text agent; `src/homespeaker/evaluation/report.py` for what `--compare` matches
- Complexity: `complex`, as phase 1 is heavy (large-context): it reads the CLI, the agent, the gateway's turn, the long follow-up, agent and evaluation tests and the specs of the turn, the hand-over and the evaluation, much more than phase 2 or 3. The design also names 10 files before any test file, over the limit of 10 once the tests are counted
- Why this design: the two lines of a spoken turn get one home that the gateway and `eval` share, so the two cannot drift apart. Likeness by sound only widens what is offered, while the stop taken by itself keeps reading spelling alone. A scrap is dropped inside the recorder, which already counts the turn's audio and owns the 5 second wait.

### Design: lines and `eval` (R1 to R4)

- New module `src/homespeaker/spoken_lines.py`: `SPEECH_RECOGNITION_LINE`, the text of TURN-B40's first scenario as one string (the same words as task section 1), and `SPOKEN_LINES = (SPEECH_RECOGNITION_LINE, INSTRUCTION_LINE)`, with `INSTRUCTION_LINE` imported from `hand_over_tool.py`
- `src/homespeaker/gateway/turn.py` passes `lines=SPOKEN_LINES` where it passes `(INSTRUCTION_LINE,)`. `hand_over.py`, `stages.py` and `voice/check.py` stay as they are, so the second asking and `voice-check` send no line
- `src/homespeaker/agent.py`: a function `read_instructions(lines: Sequence[str] = ()) -> str` returns the instructions file followed by each line and a newline. `run_turn` uses it (the follow-up instruction is still added after), and so does `_eval` for the fingerprint
- `answer_function` in `agent_evaluation.py` takes `lines: Sequence[str] = ()` and passes it to `run_turn`; no test pins its signature
- `cli.py`: `eval` gets `--cases PATH` (default `CASES_PATH`) and the flag `--spoken` (passes `SPOKEN_LINES`); its help says that it runs a file of cases, the golden cases by default
- A named case file that cannot be loaded is handled as a bad golden file is today (`cli.py`, the `load_cases` step of `_eval`): a message that names the file, exit code 2 and no run
- The report path stays `REPORT_PATH` (`evals/reports/latest.json`) with either option or none
- The new section of `evals/README.md` also notes that the run of R4 overwrites that report

### Design: stop names (R5 to R8)

- `src/homespeaker/trams/stops.py`: similar means the higher of spelling and sound at 0.55 or more, at most 3; names that contain the text stay at most 5
- The sound form follows STOP-B2 and STOP-B3 on the whole name, before it is cut into runs of words; consonants are its letters other than `a e i o u` (STOP-B1). An asked name whose sound form holds no letter or digit has likeness by sound 0 (it must not give empty runs that match each other). Two empty consonant texts match with `difflib`'s 1.0
- Names of equal likeness stand as today: the higher match share of the whole folded name first, then by the alphabet
- `UnknownStopError` replaces `likenesses` with `by_spelling`: up to 2 pairs of shown name and likeness by spelling, the highest over all stops, filled only when no stop name contains the asked name
- `src/homespeaker/trams/tool.py`: `_clearly_closest` reads `by_spelling` and returns its first name, never `stop_names[0]`. A result with no `stop_names` keeps `NO_SUCH_STOP`; with `stop_names` and `by_spelling` it gets a new message; with `stop_names` alone it keeps `WHICH_STOP`
- The new message: `No stop has the name asked for. Say so and ask whether one of the stops in stop_names is meant, and do not choose one yourself. If the name asked for is clearly another place, say only that no tram stop has it.`
- The tool's description keeps `ask which of them is meant, and do not choose one yourself` and adds that for a name that is clearly another place, when no stop has it, the model says only that no tram stop has it

### Design: the scrap (R9 to R12)

- `src/homespeaker/gateway/service.py` keeps a flag that `barge_in` with `wake_word` sets, whether or not a turn is held. Every `handle_start` reads and clears it; only a turn on the wake word passes it on as `after_interruption` (a `say` or follow-up turn uses it up). A lost connection leaves it, as it is no turn (Purpose of `question-recording.spec.md`: the first turn after the report; the spec ranks above the discovery hand-off, which lists a lost connection as ending it). `wake_word_in_follow_up` does not set it
- `Turn` takes `after_interruption: bool = False` and gives it to its `Recorder` as `drop_scraps`. The `Recorder` of `take_over` drops nothing. `settle` is not touched
- `src/homespeaker/voice/detector.py`: `SCRAP_SECONDS = 0.28`; the progress of a recording notes the bytes received at the end of the last piece heard as speech. Speech is a scrap when `drop_scraps` is set and that point is below 0.28 s
- When the end pause passes after a scrap the recorder does not return: it logs, deletes the audio up to the end of the scrap, clears `end_at` and goes on. `received`, the 5 seconds and both wall-clock guards keep counting from the start of the turn; the 15 seconds start with the next speech. `start_over` is not used, and the device is not told to stop sending
- When the audio ends or a guard fires while the only speech is a scrap, the recorder logs it and returns no audio
- The log line is DEBUG, from `detector.py`, with the seconds (2 decimals) and `rms` of the audio from the turn's first audio to the end of the scrap, and no word

### Uncertainties and the discovery's `Left to the plan`

- U3, the option names: R2, R3
- U4, the report path: needs no requirement, as criterion 2 fixes only what happens without the options and no spec asks for another path; the design above keeps today's
- U5, the order of the lines: R1
- U6, the guards and the 15 seconds after a scrap: R10
- U7, equal likeness and no consonants: R5, R6
- A scrap must not end the recording, and one with no end pause: R10
- Only the first turn follows an interruption; a report with no turn or during `say`: R9
- The fingerprint covers the added lines: R3 (AEV-B8, the instructions that the agent sends)
- A named case file that cannot be loaded: needs no requirement, the design above keeps today's handling of a case file that cannot be loaded
- `--compare` with a report of another case file or of a run without the lines: needs none. Cases are matched by id and one that the earlier report lacks is neither newly failing nor passing; each report's fingerprint says what it measured
- Different words for similar names and for containing names, and values of its own for the closest stop: R7, R8
- The tool's description: R7
- `trams next` within 500 ms (TRAM-B31): needs none, a few hundred short comparisons; `tests/test_trams_speed.py` stays as it is
- No setting switches the new behaviour off: needs none, no criterion or behaviour asks for one
- `Reach`: `service.py` R9; `agent.py` and `cli.py` R2, R3; `stages.py`, `hand_over.py`, `voice/check.py`, `fixed_trams.py` and `trams/board.py` need no change

### Tests that pin what changes, for the rows

- `tests/test_gateway_follow_up.py` (lines 456-476) asserts the whole instructions of spoken turns: it gains the new line (R1)
- `tests/test_trams_stops.py`: names that got no offer now may (`Bronowice` is 0.556 to `Turowicza` by spelling), a likeness of 0.6 is now offered, and 5 similar names become 3 (lines 138-187)
- `tests/test_trams_tool.py`: names only like stops no longer get `Ask which of these stops is meant`, and their order may change (lines 378-412); `Hogwarts` over its stops may now get offers (lines 288-293)
- `tests/test_trams_cli.py` (lines 136-153): the names printed for `hogwarts` and `lagiewnicki` may change; it gets a test row for what `trams next` prints
- Guards that must stay true: `tests/test_stages.py` (lines 91-111, `ask` and `voice-check` send the file alone; give it TURN-AC42), `tests/test_gateway_hand_over.py` (lines 342-404, the second asking sends the file alone), `tests/test_detector.py` (recorders that drop nothing)
- The Telegram bot answers through the brain and has no path to the text agent, and `src/homespeaker/brain/` does not change
- A test of behaviour that already holds needs its `Guard` text; the gateway tests of the scrap go in a new `tests/test_gateway_scrap.py`, with `FakeDevice.barge_in` and speech in whole pieces of 0.032 s (0.256 s is a scrap, 0.288 s is not)

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The first asking of every spoken turn, a follow-up turn included, adds the line on speech recognition, word for word as one line, and after it the hand-over line. The second asking, `homespeaker ask`, the Telegram bot and `voice-check` add no line on speech recognition | TURN-B40, TURN-B41, TURN-AC41, TURN-AC42, HAND-B5, HAND-B15, HAND-AC2 |
| R2 | AC 2 | `homespeaker eval --cases PATH` runs the cases of that file and no golden case; without it the golden cases run | AEV-B1, AEV-AC1, AEV-AC29 |
| R3 | AC 2 | `homespeaker eval --spoken` sends in every turn the instructions of a spoken question that is no follow-up, both lines; without it those of `ask`. The fingerprint is of the instructions sent, the added lines included | AEV-B8, AEV-B22, AEV-B24, AEV-AC8, AEV-AC26, AEV-AC30, AGT-B5 |
| R4 | AC 2 | `evals/README.md` gives `uv run homespeaker eval --cases evals/misheard.yaml --spoken` | AEV-B25, AEV-AC31 |
| R5 | AC 3 | A stop name is similar to a name that no stop name contains when the higher of its likeness by spelling and by sound is 0.55 or more, the sound form and the weighing as STOP-B1 to STOP-B3 state them | TRAM-B40, TRAM-B41, STOP-B1, STOP-B2, STOP-B3, STOP-AC1, STOP-AC2, STOP-AC3, STOP-AC4, TRAM-AC52, TRAM-AC53, TRAM-AC54 |
| R6 | AC 3 | For a name that no stop name contains and that has similar stop names, `homespeaker trams next` prints up to 3 of them, the most alike first, and no departure. Only when the tool takes no stop in place of the name does its result give the same names and no departure | TRAM-B4, TRAM-AC6, TTOOL-B1, TTOOL-B9, TTOOL-AC14 |
| R7 | AC 3 | When such names are given and no stop is taken, the tool's result tells the agent to say that no stop has the name and ask whether one is meant, or for a clearly other place to say only that no tram stop has it, and the tool's description does not contradict this | TTOOL-B9, TTOOL-AC2, TTOOL-AC14, AGT-B8 |
| R8 | AC 4 | A name that no stop name contains or is similar to gives today's words. A name that selects a stop, or is taken for the clearly closest one by likeness of spelling alone, gives the same stop as today, and names that several stop names contain keep today's up to 5 names and words | TRAM-B3, TRAM-AC39, TRAM-AC46, AGT-AC30, TTOOL-B1, TTOOL-B3, AGT-B31, TTOOL-AC1, TTOOL-AC3, TTOOL-AC6, TTOOL-AC13 |
| R9 | AC 5, AC 6 | A turn follows an interruption exactly when the device starts it on the wake word as its first turn after `barge_in` with `wake_word`, whatever was playing and also when the gateway held no turn | SPK-B10, SPK-B11, TURN-B1, QREC-AC3 |
| R10 | AC 5 | In such a turn speech that is over less than 0.28 s after the turn's first audio, with no more within the end pause or before the audio ends, is not transcribed, answered, noted or kept in the conversation. The turn listens on: speech that begins within 5 s of its start is recorded from its first word with nothing of the scrap, and without it the turn ends as one without speech | QREC-B1, QREC-B2, QREC-B3, TURN-B2, TURN-B4, QREC-AC2, QREC-AC5 |
| R11 | AC 6 | In every other turn, and for speech that ends 0.28 s or later, the recording is as today, and a question that begins within the end pause after a short sound is one recording with it, transcribed whole | QREC-B2, TURN-B3, QREC-AC2, QREC-AC3, QREC-AC4 |
| R12 | AC 7 | Each dropped scrap writes one DEBUG line with the seconds after the first audio at which it was over and its level, and no word; at INFO none | QREC-B4, QREC-AC6 |

## 2. Phases

### Phase 1: The line of spoken turns and its measurement

Goal: a spoken turn tells the agent that speech recognition wrote the question, and `homespeaker eval` can run another case file with the lines of a spoken turn, as `evals/README.md` says (R1 to R4).
Weight: heavy (large-context)

### Phase 2: Stop names by likeness of spelling or sound

Goal: a name like no single stop is answered with up to 3 similar stop names by `trams next` and the tool, while the stop that a name selects or that the tool takes stays the same (R5 to R8).
Weight: light

### Phase 3: No question from a scrap after an interruption

Goal: after an interruption a scrap of sound is dropped and logged, and the turn still hears the question that follows (R9 to R12).
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `evals/README.md`: it has no way to run `evals/misheard.yaml`; it gains a section with the command of R4, outside the sections `Add a case` and `Run the cases` that `tests/test_eval_sample.py` reads
