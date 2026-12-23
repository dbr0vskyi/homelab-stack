---
task: clearer-hearing
complexity: complex
status: in-progress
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

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_gateway_hand_over.py` | TURN-AC41 | Import `SPEECH_LINE` (row 1.7) from `tests.test_agent_evaluation`, as `HAND_OVER_DESCRIPTION` is. The first asking ends with `\n{SPEECH_LINE}\n{LINE}\n`, and so does the asking of the later turn in `test_without_a_brain_the_agent_answers_as_before` and `test_a_question_that_a_stop_of_the_brain_cuts_short_is_answered_and_journalled_once`. The second asking stays asserted as equal to the instructions file alone | ✓ 2026-12-23 | |
| 1.2 | test | R1 | `tests/test_gateway_follow_up.py` | TURN-AC41 | In `test_only_a_follow_up_turn_tells_the_model_that_no_wake_word_was_said`, `plain` is the instructions file, `SPEECH_LINE` (imported from `tests.test_agent_evaluation`) and `INSTRUCTION_LINE`, each line followed by a newline, so that the follow-up turn and the taken-over turn are checked for both lines | ✓ 2026-12-23 | |
| 1.3 | test | R1 | `tests/test_stages.py` | TURN-AC42 | Name TURN-AC42 in the comment of `test_ask_and_voice_check_offer_no_hand_over_and_ask_no_brain`, whose assertion that each request's instructions equal the file alone proves that `voice-check` and `ask` send no line | ✓ 2026-12-23 | `ask` and `voice-check` send the instructions file alone |
| 1.4 | code | R1 | `src/homespeaker/spoken_lines.py` | | New module with a docstring: `SPEECH_RECOGNITION_LINE`, the text of TURN-B40's first scenario as one string, word for word, and `SPOKEN_LINES = (SPEECH_RECOGNITION_LINE, INSTRUCTION_LINE)` with `INSTRUCTION_LINE` imported from `homespeaker.hand_over_tool`. A comment says that the wording was tried with the real model, so it changes only with a new try | ✓ 2026-12-23 | |
| 1.5 | code | R1 | `src/homespeaker/gateway/turn.py` | | The agent stage passes `lines=SPOKEN_LINES` to `stages.answer` in place of `(INSTRUCTION_LINE,)`; import `SPOKEN_LINES` from `homespeaker.spoken_lines` and drop the unused import of `INSTRUCTION_LINE` | ✓ 2026-12-23 | |
| 1.6 | test | R2 | `tests/test_agent_evaluation.py` | AEV-AC29 | New test: `eval --cases other.yaml` asks the questions of that file and no question of `evals/golden.yaml`; a `--cases` path that is missing or broken exits 2, names that path on stderr, makes no model call and writes no report. The runs with no `--cases` of the existing tests show that the golden cases are the default | ✓ 2026-12-23 | |
| 1.7 | test | R3 | `tests/test_agent_evaluation.py` | AEV-AC30 | Add a constant `SPEECH_LINE` beside `HAND_OVER_DESCRIPTION` with the text of TURN-B40's first scenario, written out as a literal. New test: with `eval --spoken`, also together with `--cases`, the instructions of every model call are the instructions file followed by `SPEECH_LINE` and the line of HAND-B5, each with a newline, and hold no follow-up instruction, as the gateway sends for a spoken question | ✓ 2026-12-23 | |
| 1.8 | test | R3 | `tests/test_agent_evaluation.py` | AEV-AC8 | New test: with the same instructions file and cases, the `instructions_fingerprint` of a run with `--spoken` differs from that of a run without it | ✓ 2026-12-23 | |
| 1.9 | test | R3 | `tests/test_agent_evaluation.py` | AEV-AC26 | In the existing `test_eval_sends_the_instructions_of_ask_and_asks_no_brain`, which carries AEV-AC26, also assert that the instructions hold no `speech recognition` | ✓ 2026-12-23 | Without `--spoken`, `eval` sends the instructions of `ask` |
| 1.10 | code | R3 | `src/homespeaker/agent.py` | | Add `read_instructions(lines: Sequence[str] = ()) -> str`, which returns the text of `INSTRUCTIONS_PATH`, read on each call, followed by each line and a newline. `run_turn` builds its instructions with it and still adds `FOLLOW_UP_INSTRUCTIONS` after. No test pins a signature that changes | ✓ 2026-12-23 | |
| 1.11 | code | R3 | `src/homespeaker/agent_evaluation.py` | | `answer_function` takes `lines: Sequence[str] = ()` and passes it to `run_turn`; the comment that says no instruction line is added says that `lines` is empty unless the caller asks for the lines of a spoken question. No test pins its signature | ✓ 2026-12-23 | |
| 1.12 | code | R2 | `src/homespeaker/cli.py` | | `eval` gets `--cases` (`type=Path`, `metavar="PATH"`); `_eval` loads that file, or `CASES_PATH` when it is not given, and a file that cannot be loaded is reported by its own path with exit code 2 and no run, as today. The help of `eval` says that it measures the text agent on a file of cases, the golden cases by default. The report stays at `REPORT_PATH` | ✓ 2026-12-23 | |
| 1.13 | code | R3 | `src/homespeaker/cli.py` | | `eval` gets the flag `--spoken` (help: adds the instruction lines of a spoken question). `_eval` takes `lines` as `SPOKEN_LINES` with the flag and `()` without, passes them to `answer_function`, and takes the instructions for the fingerprint from `read_instructions(lines)` in place of reading `INSTRUCTIONS_PATH` | ✓ 2026-12-23 | |
| 1.14 | test | R4 | `tests/test_eval_sample.py` | AEV-AC31 | New test: `evals/README.md` holds the command `uv run homespeaker eval --cases evals/misheard.yaml --spoken` | ✓ 2026-12-23 | |
| 1.15 | docs | R4 | `evals/README.md` | | New section `## Run the misheard cases`, outside `Add a case` and `Run the cases`: with `ANTHROPIC_API_KEY` set, from the repository root, `uv run homespeaker eval --cases evals/misheard.yaml --spoken` in a bash block; `--cases` names another case file than the golden cases, `--spoken` adds the lines of a spoken question; it asks the real model and costs tokens; the run overwrites `evals/reports/latest.json` | ✓ 2026-12-23 | |

### Phase 2: Stop names by likeness of spelling or sound

Goal: a name like no single stop is answered with up to 3 similar stop names by `trams next` and the tool, while the stop that a name selects or that the tool takes stays the same (R5 to R8).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R5 | `tests/test_trams_stops.py` | STOP-AC2 | New test of `sound_likeness` (imported from `homespeaker.trams.stops` inside the new tests): `vovil` to `Wawel` is 0.76 and `olshina` to `Stara Olszyna` is 1 | ✓ 2026-12-23 | |
| 2.2 | test | R5 | `tests/test_trams_stops.py` | STOP-AC3 | New test: `sound_likeness` is 1 for `mali plasov` to `Mały Płaszów` and `cervone maki pr` to `Czerwone Maki P+R`; a name with no letter or digit, such as `+`, has 0 | ✓ 2026-12-23 | |
| 2.3 | test | R5 | `tests/test_trams_stops.py` | STOP-AC4 | New test: `sound_likeness` is 1 for `plak` to `Plac`, `karna` to `czarna` and `vila` to `willa` | ✓ 2026-12-23 | |
| 2.4 | test | R5 | `tests/test_trams_stops.py` | STOP-AC1 | New test: `kwoks` over the invented stops `Quox` and `Brzezina` (below 0.55 to `Quox` by spelling, 1 by sound) is refused with `Quox` | ✓ 2026-12-23 | |
| 2.5 | test | R5 | `tests/test_trams_stops.py` | TRAM-AC54 | Replace `test_a_name_is_offered_from_a_likeness_of_0_7`: `abcdefgxyz` over `Abcdefgklm` (0.7), `Abcdefklmn` (0.6) and `Abklmnoprs` (below 0.55 by both) offers the first two, in that order | ✓ 2026-12-23 | |
| 2.6 | test | R5 | `tests/test_trams_stops.py` | TRAM-AC53 | In `test_a_name_like_one_word_of_a_stop_name_is_offered_it` the stop is the invented `Stara Brzozowa Olszyna`, so that `olszina` is below 0.55 to the whole name and above it to one word | ✓ 2026-12-23 | A name like one word of a stop name is offered that stop |
| 2.7 | test | R6 | `tests/test_trams_stops.py` | TRAM-AC6 | `test_five_of_the_similar_names_are_given` becomes a test of 3 names, `names[:3]`; `test_misspelled_name_gets_close_names` asserts at most 3 names with `Łagiewniki` first | ✓ 2026-12-23 | |
| 2.8 | test | R8 | `tests/test_trams_stops.py` | TRAM-AC46 | `test_a_name_like_no_stop_gets_no_suggestion` keeps those of its four names that reach 0.55 with no name of `CITY` by either likeness, worked out by STOP-B1 to STOP-B3 (`Bronowice` reaches it with `Turowicza` and goes), and adds `kalinowa` over `Wierzbowa` and `Brzezina`, with no name offered | ✓ 2026-12-23 | A name like no stop gets no stop name |
| 2.9 | test | R6 | `tests/test_trams_cli.py` | TRAM-AC6 | New test: `trams next vovil` exits 2, prints `Wawel` first of at most 3 names and prints no departure. In `test_a_misspelled_name_gets_the_similar_names` and `test_a_name_like_no_stop_says_so` the expected names and the asked name follow STOP-B1 to STOP-B3 over `STOP_NAMES` (a name that reaches 0.55 with none for the latter) | ✓ 2026-12-23 | |
| 2.10 | test | R7 | `tests/test_trams_tool.py` | TTOOL-AC14 | Add a literal `NAMES_LIKE` with the new message of row 2.18. `test_without_a_clearly_closest_stop_the_names_are_given` expects `NAMES_LIKE` for every case but `in several names`, which still expects `Ask which of these stops is meant`; new test: a name with similar stops and none taken gives exactly the names `trams next` prints, no departure and `NAMES_LIKE` | ✓ 2026-12-23 | |
| 2.11 | test | R7 | `tests/test_trams_tool.py` | TTOOL-AC2 | The expected names of the cases of `test_without_a_clearly_closest_stop_the_names_are_given` (between two, a place that is no stop, 3 letters) are at most 3, ordered by the higher of the two likenesses | ✓ 2026-12-23 | Such a name gets stop names and no departure |
| 2.12 | test | R7 | `tests/test_trams_tool.py` | TTOOL-AC14 | `test_the_description_says_what_to_do_with_each_kind_of_result` also asserts `say only that no tram stop has it` | ✓ 2026-12-23 | |
| 2.13 | test | R8 | `tests/test_trams_tool.py` | TTOOL-AC1 | New case of `test_the_clearly_closest_stop_is_taken`: `kwoksa` over `Quoxa` (1 by sound, far below by spelling) and `Kwoksu` (5/6 by spelling) takes `Kwoksu` | ✓ 2026-12-23 | The stop taken is decided by likeness of spelling alone |
| 2.14 | test | R8 | `tests/test_trams_tool.py` | TTOOL-AC13 | New test: `olshina` over `Stara Olszyna` gives `stop_names` with that name, no departures and no `stop_used` | ✓ 2026-12-23 | A name that only sounds like a stop takes no stop |
| 2.15 | test | R8 | `tests/test_trams_tool.py` | TTOOL-AC6 | `test_a_name_like_no_stop_is_said_in_words` asks a name that reaches 0.55 with no stop of `World` by either likeness: `Hogwarts` if STOP-B1 to STOP-B3 give none, else another invented name | ✓ 2026-12-23 | A name like no stop gets today's words |
| 2.16 | code | R5 | `src/homespeaker/trams/stops.py` | | Add `sound_likeness(asked: str, name: str) -> float`: each name is folded, keeps only letters, digits and spaces, gets the replacements of STOP-B2 in their order, then `k` for `c` as STOP-B3 says (end of the whole name) and a repeated letter once, all before the name is cut into runs of words. The result is the highest, over the whole name and each run of as many words as the asked one, of 0.6 times the `difflib` ratio without spaces plus 0.4 times that of the consonants (letters other than `a e i o u`); 0 when the asked sound form holds no letter or digit. A comment explains the weights | ✓ 2026-12-23 | |
| 2.17 | code | R5, R6 | `src/homespeaker/trams/stops.py` | | When no stop name contains the asked name, a name's likeness is the higher of `_likeness` and `sound_likeness`; `_ALIKE` is 0.55 (its comment rewritten), at most 3 similar names are given, equal likeness stands by match share of the whole folded name, then alphabet. Names that contain the text stay at up to `SUGGESTIONS` (5) | ✓ 2026-12-23 | |
| 2.18 | code | R7 | `src/homespeaker/trams/tool.py` | | Add `NAMES_LIKE`: `No stop has the name asked for. Say so and ask whether one of the stops in stop_names is meant, and do not choose one yourself. If the name asked for is clearly another place, say only that no tram stop has it.` `_no_single_stop` takes the error: no `stop_names` gives `NO_SUCH_STOP`, `stop_names` with `by_spelling` gives `NAMES_LIKE`, `stop_names` alone gives `WHICH_STOP` | ✓ 2026-12-23 | |
| 2.19 | code | R7 | `src/homespeaker/trams/tool.py` | | In the docstring of `tram_departures`, keep `ask which of them is meant, and do not choose one yourself` and add `When no stop has the name and it is clearly another place, say only that no tram stop has it.` | ✓ 2026-12-23 | |
| 2.20 | code | R8 | `src/homespeaker/trams/stops.py` | | `UnknownStopError` replaces `likenesses` with `by_spelling: Sequence[tuple[str, float]]` (kept as a tuple): up to 2 pairs of shown name and likeness by spelling, the highest over all stops, filled only when no stop name contains the asked name; docstring updated. `tests` read only `asked` and `stop_names`, so none pins the old field | ✓ 2026-12-23 | |
| 2.21 | code | R8 | `src/homespeaker/trams/tool.py` | | `_clearly_closest` takes best and second likeness from `error.by_spelling` and returns the first pair's name, never `stop_names[0]`; an empty `by_spelling` gives `None`. Thresholds stay | ✓ 2026-12-23 | |

### Phase 3: No question from a scrap after an interruption

Goal: after an interruption a scrap of sound is dropped and logged, and the turn still hears the question that follows (R9 to R12).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R10 | `tests/test_gateway_scrap.py` | QREC-AC2 | New file over `gateway()` of `tests.fake_device`, speech in whole pieces of 0.032 s. After `barge_in()` (during an answer, and with no turn held) and a wake word: `speech(0.256)` and the end pause, then silence past 5 s, is not transcribed, answered, journalled or noted and a later question is given nothing of it; `speech(0.288)` is transcribed and answered | ✓ 2026-12-23 | |
| 3.2 | test | R10 | `tests/test_gateway_scrap.py` | QREC-AC5 | After `barge_in()`: a scrap of `louder(0.256)`, silence, then `speech()` beginning 4 s after the turn's start is answered, and the transcriber's recording starts with at most 1 s of silence before that speech and holds none of the louder scrap; with only the scrap the turn ends at 5 s with no transcription and no model call | ✓ 2026-12-23 | |
| 3.3 | test | R9 | `tests/test_gateway_scrap.py` | QREC-AC3 | The same `speech(0.256)` is transcribed with no report, in the second wake word turn after a report, in a follow-up turn after a report, in a wake word turn after a follow-up or `say` turn used the report up, and in a turn taken over by `wake_word_in_follow_up()` | ✓ 2026-12-23 | The short speech of a turn that follows no interruption is transcribed |
| 3.4 | test | R9 | `tests/test_gateway_scrap.py` | QREC-AC2 | A report followed by a lost connection, a reconnect and a wake word still drops the scrap | ✓ 2026-12-23 | |
| 3.5 | test | R11 | `tests/test_gateway_scrap.py` | QREC-AC4 | After `barge_in()`, `speech(0.192)`, 0.3 s of silence and a longer speech are one recording, transcribed with both | ✓ 2026-12-23 | A question that begins within the end pause after a short sound is one recording with it |
| 3.6 | test | R10 | `tests/test_detector.py` | QREC-AC5 | New tests of `Recorder(FakeDetector(), drop_scraps=True)`: audio that ends, or stops arriving until a guard fires, while the only speech is a scrap gives no audio; speech after a scrap may last the full 15 s, counted from where it began; `received` and the 5 s still count from the turn's start | ✓ 2026-12-23 | |
| 3.7 | test | R11 | `tests/test_detector.py` | QREC-AC1 | New test: with `drop_scraps=True`, speech that is no scrap after 2 s of silence is recorded with 1 s of that silence before it | ✓ 2026-12-23 | A recording starts one second before the speech |
| 3.8 | test | R12 | `tests/test_gateway_scrap.py` | QREC-AC6 | At DEBUG each dropped scrap (also one dropped when the audio ends) writes one line of `homespeaker.voice.detector` holding `0.26` and the level `20000` and no word of the transcript; at INFO no line holds them | ✓ 2026-12-23 | |
| 3.9 | test | R9 | `tests/test_gateway_hand_over.py` | HAND-AC1 | The `Kept(Turn)` class of the `turns` fixture takes `**options: bool` and passes them to `Turn.__init__`, so that it accepts whatever keyword the service gives a turn | ✓ 2026-12-23 | The kept turns record their hand-over as before |
| 3.10 | code | R10, R11 | `src/homespeaker/voice/detector.py` | | Add `SCRAP_SECONDS = 0.28` and the keyword `drop_scraps: bool = False` of `Recorder`. `_Progress` notes the bytes received at the end of the last piece heard as speech; with `drop_scraps` and that point below 0.28 s the speech is a scrap. When the end pause passes after a scrap, delete the audio up to the scrap's end, clear `end_at` and go on; `received`, the 5 s and both wall-clock guards keep counting from the start and the 15 s start with the next speech. When the audio ends or a guard fires while the only speech is a scrap, return no audio. No `start_over` is used | ✓ 2026-12-23 | |
| 3.11 | code | R12 | `src/homespeaker/voice/detector.py` | | Each dropped scrap, on both paths, writes one DEBUG line with the seconds (2 decimals) after the first audio at which it was over and the `rms` (from `homespeaker.voice.audio`) of the audio from the first audio to the scrap's end, and no word | ✓ 2026-12-23 | |
| 3.12 | code | R9 | `src/homespeaker/gateway/turn.py` | | `Turn` takes `after_interruption: bool = False` and gives it to its `Recorder` as `drop_scraps`; the `Recorder` that `take_over` makes drops nothing; `settle` is not touched | ✓ 2026-12-23 | |
| 3.13 | code | R9 | `src/homespeaker/gateway/service.py` | | Keep a flag that `barge_in` with `wake_word` sets, with or without a turn held, and that `wake_word_in_follow_up` and a lost connection leave as it is. Every `handle_start` reads and clears it and passes it as `after_interruption` only to a turn on the wake word; say so in the module docstring | ✓ 2026-12-23 | |

## 3. Verification

- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 2 | `tests/test_agent_evaluation.py` | `uv run pytest` |
| AC 3 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 4 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 5 | `tests/test_gateway_scrap.py` | `uv run pytest` |
| AC 6 | `tests/test_gateway_scrap.py` | `uv run pytest` |
| AC 7 | `tests/test_gateway_scrap.py` | `uv run pytest` |

## 4. Docs to update

- `evals/README.md`: it has no way to run `evals/misheard.yaml`; it gains a section with the command of R4, outside the sections `Add a case` and `Run the cases` that `tests/test_eval_sample.py` reads
