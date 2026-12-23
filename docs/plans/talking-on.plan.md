---
task: talking-on
complexity: complex
status: completed
specs: [docs/specs/follow-up-turn.spec.md, docs/specs/speaker-voice.spec.md, docs/specs/voice-turn.spec.md, docs/specs/voice-gateway.spec.md, docs/specs/text-agent.spec.md, docs/specs/settings.spec.md, docs/specs/question-journal.spec.md, docs/specs/speaker-setup.spec.md]
---

# Plan: talk on without the wake word

## 0. Hand-off

- Triage note: `docs/tasks/talking-on.triage.md`; discovery: `docs/tasks/talking-on.handoff.md`
- Specs read: the eight in the front matter (`text-agent`, `question-journal` and `speaker-setup` only in the behaviours this task touches); `docs/adr/voice-connection-with-follow-up-turns.adr.md`; `docs/research/library-log-lines-that-quote-a-transcript.rsrch.md`
- Why this design: the device starts the follow-up turn and keeps its own rule of when (the ADR), and the gateway decides who is spoken to and what is kept. The rules that are plain text or counting live in one new module, `src/homespeaker/gateway/follow_up.py`, so that `turn.py` and `service.py` only call them.
- Complexity: `complex` (5 phases, more than 12 rows and 10 files, two heavy phases).
- The settings' other places: the task's text asks for the three settings to be documented with the others. No behaviour states that, so no requirement does; Phase 1's goal (`.env.example`, the setup guide's table) and section 4 carry the work, and its rows name R2.
- Extra files opened, beyond the reading list: `gateway/say.py`, `gateway/connection.py`, `voice/stages.py`, `logs.py`, `journal.py` (the hand-off's Reach); `gateway/device.py` (the type of an action call); `redaction.py` (how a log record is built); `instructions.md` (to be edited); `README.md`, `tests/test_gateway_compose.py`, `tests/test_agent.py` (its `FakeClaude` is the real Claude client over a mock transport, so tests see the client's DEBUG lines); `tempergraph.commands.json`, `Makefile`; `.env.example` and the specs' other ids by search.
- Held lines and the log level: CFG-B8 excepts every DEBUG line of the agent's turn on a follow-up question that is not meant for the speaker, so the held lines of the gateway design need no other code; R11 and rows 2.4 and 3.11 carry it.
- GATE-AC23 and GATE-AC25: the tests that prove them are in `tests/test_gateway_connection.py` and `tests/test_say.py` and carry no id; R23 and rows 3.23 and 3.24 name them. No behaviour of the code changes for these two rows.
- Rows to mark: 3.23 and 3.24 are new. Rows 2.4, 3.8, 3.11, 3.16, 4.2, 4.8 and 4.9 say what CFG-B8, FUP-B7 and SPK-B30 say and the files hold, in other words than a first build of them had. Every row with an empty Completed cell but 3.23 and 3.24 is built already: the code step checks each against its file and marks it again, and reverts nothing that the report's "Deviations" lists.
- Also opened for this: `docs/tasks/talking-on.report.md` (the files changed after review), `docs/tasks/talking-on.review.md` (finding 5 of its earlier review, the two criteria), `tests/test_gateway_connection.py`, `tests/test_say.py`, `firmware/speaker.yaml` (by search, `mute_pressed`) and the Claude client's `_base_client.py` in `.venv` (the DEBUG line that quotes nothing, row 3.11).
- Verification: `make check` runs the whole test suite, so no test file is left out. `make firmware-check` is not a declared command in `tempergraph.commands.json`, so it cannot be listed below; the code step runs it if it can, and CI runs it on the pull request.
- Change for a person (not made by this run): the replaced record `docs/adr/voice-connection-between-gateway-and-speaker.adr.md` still reads "before the wake word no audio leaves the device", and `docs/adr/esphome-in-its-own-uv-project.adr.md` still links it. The decision rule says a replaced record is not edited, so no row touches either; the new record says it replaces the old one. A person decides whether to add a pointer.

**Names** (U10): the action `listen` with `pause_ms`, the phrase `follow-up`, the event type `wake_word_in_follow_up` (SPK-B28, SPK-B31).

**Gateway design**

- `run_turn` and `stages.answer` gain two keywords with defaults, `follow_up: bool = False` and `on_tool_call: Callable[[], None] | None = None`; `run_turn` calls the second just before it runs a tool, from the agent's thread (U11). No other caller changes. The follow-up instruction is a constant in `agent.py` that says what AGT-B44 and rows 1.5 and 1.12 say (its sentence on what to answer is not the task file's wording), put after the file's text only when `follow_up`.
- `follow_up.py` holds: `is_silence(answer)` (the whole answer is `silent` in any case with only `[\W_]` around it, or `\bSILENT\b` is in it, case-sensitive); `is_ending(transcript)` (FUP-B7: casefold, drop apostrophes of both kinds and hyphens, turn other punctuation into spaces, the whole text is made of the listed phrases, `ok` counting as `okay`, and is not made of `okay` and `ok` alone); and `FollowUps`, the state across turns: the device's `listen` action, the count of answered follow-up turns, and whether one was asked for. It asks when the action exists, `SPEAKER_FOLLOW_UP_SECONDS` is above 0 and the count is below `SPEAKER_FOLLOW_UP_TURNS`. A turn of the wake word, also a takeover, sets the count to 0. A start of any turn takes the "asked" flag away, and so does a lost connection and a failed call. A failed call logs a warning with the error's type and nothing else, and the turn goes on to its end.
- `Turn` gains `follow_up` (False after a takeover). It notes "the whole finished answer was sent" when the last stage is done, and then, before `RUN_END`, has `FollowUps` ask. A follow-up start that was not asked for is served by `SayTurn` with no text, the turn that already ends unanswered. A follow-up start never counts as a wake word for `remember()`. `say` that meets a follow-up turn answers "busy", not "a wake word came first".
- A transcript of a follow-up turn with no letter or digit counts as no word.
- Silent failure: at the moment of `fail()`, a follow-up turn with no finished answer and no tool call is marked quiet and gets no apology. The mark is not recomputed later. A reply that is no finished answer and called no tool is still spoken (the hand-off's open question, "Until answered: a").
- Meant for the speaker, decided in `settle()` after the agent has ended: the answer is not the word of silence, and a tool was called or the answer is finished. Only then does a follow-up turn log its `Transcript:` and `Answer:` lines, write the held library lines and send its trace. The journal entry is written either way.
- Held lines: `logs.py` gets a small holder for one question's DEBUG records, kept in a `contextvars.ContextVar` and applied by a filter on the program's handler. The turn sets it around `stages.answer(...)` for a follow-up turn only; the task and its thread inherit it, so the Claude client's request line waits there (research F2). `settle()` then writes the held records through the same handler or drops them. A held record stores its finished message, not its arguments. INFO and higher pass as now.
- Level (FUP-B15): the recording stage logs the root mean square of a follow-up recording with speech at DEBUG; it is not held.

**Recorder design** (U9): the window bounds where speech begins, and the detector's `start_delay` is added to it as today. `Recorder` takes `no_speech` (default 5 s); the two wall-clock guards, when not given, are `no_speech + 1` and `no_speech + 15 + 2`, which keeps 6 s and 22 s for a wake word and follows a window of up to 15 s. `Recorder.start_over(no_speech)` sets a flag that the loop of `record` honours, also right after the detector's answer: it forgets all audio and starts its times again. On a takeover the turn empties its queue, calls `start_over` and puts `b""` to wake the loop. A report after the recording has ended changes nothing.

**Firmware design**

- New globals: `turn_is_follow_up`, `follow_up_silenced`, `listen_asked`, `listen_pause`, `mute_pressed`. Every start of a turn sets the first three anew; `mute_pressed` is set by the mute switch turning on, cleared by the start of a wake-word turn and refuses `listen` (SPK-B30).
- Action `listen`: notes the pause and `listen_asked` only when the gateway is connected, a turn runs, `interrupt` does not, `stream_open` holds, the turn is not `say` and the mute switch is off. `stream_open`, not `speech_playing`, because the 100 ms tick may not have set the latter yet.
- In the tick's "turn is over" block, before the flags are cleared: `listen_asked` with `speech_playing` runs the script `follow_up` (mode `restart`): delay `listen_pause`, check again (gateway, no turn, no `interrupt`, not muted), then start a turn with the phrase `follow-up` and `turn_limit`. A turn that played nothing starts none.
- Dropping (SPK-B30): the mute switch turning on, `on_client_disconnected`, `interrupt`, `start_wake_turn` and `speak` stop the script and clear `listen_asked`.
- Takeover: in `on_wake_word_detected`, after the interrupt branch, a recording, unsilenced follow-up turn of an unmuted speaker fires `wake_word_in_follow_up`, clears `turn_is_follow_up` and restarts `turn_limit`.
- Mute (SPK-B33): the mute switch turning on in a follow-up turn sets `follow_up_silenced`; `apply_mute` keeps the microphone muted while `turn_recording && follow_up_silenced`. It is unmuted once the recording has ended, so that the wake word can still stop the answer.
- Ring: the new state `follow_up` is the blue of listening with `Slow pulse`. A silenced, still recording follow-up turn shows thinking: no behaviour names a look for it, it may show neither listening look (SPK-B19, SPK-B32), and thinking is what the ring falls through to.
- The speaker's 30 s limit (SPK-B8) gets no other number for a follow-up turn: a 15 s window and 15 s of speech reach it just as the recording ends (triage A4).

**Tests that pin what changes**, and what the fakes need

- `tests/test_speaker_voice.py`: one test asserts that `barge_in` has the single type `wake_word`; one that only the wake word and `speak` start a turn (the follow-up script is a third start); the ring tests list seven states. Its pretend speaker must learn the new flags and globals, `script.stop`, and hold the script `follow_up` as due until a test lets the pause pass, as it does for `turn_limit`.
- `tests/fake_device.py`: the action `listen` with its integer argument, a switch to leave it out, a way to report the wake word in a follow-up turn that keeps the turn listening, and the new record's path in the docstring. `serve()` hands the service no action today, so the present tests' logs stay; a follow-up test passes `listen` to `connected()`.
- `tests/test_gateway_memory.py` calls `connected(speak)`: `listen` is a second argument with a default.
- New tests of the gateway's follow-up rules go in `tests/test_gateway_follow_up.py`. A test of held lines reads the program's own handler (standard error after `configure_logging("DEBUG")`), not a capture handler, which the filter does not cover.
- `tests/test_detector.py` passes its own guard times to `Recorder`: both keywords stay.

**Triage and hand-off lines, each settled**

| Line | Where |
|---|---|
| U9, window and guards | R7, recorder design |
| FUP-B15, level of a follow-up recording | R15 |
| U10, names | R16 to R18 |
| U11, tool call known mid-turn | R13 |
| Window near 15 s reaches 30 s | R18, firmware design |
| DEBUG lines and trace wait; the agent's other DEBUG lines dropped with them | R11, R12 |
| Failed `listen` call | R5 |
| No expectation left behind | R5, R8 |
| Takeover drops queued audio; late report | R14 |
| `speech_playing` set by the tick | R16 |
| Ring and mute must tell a follow-up apart | R19, R20 |
| Ring after mute and unmute; wake word then | R19, R20 (ignored: SPK-B1) |
| Slow blue pulse | R20 |
| Tried wording; `eval` fingerprint | R4; the fingerprint stays on `instructions.md`, as `eval` never asks a follow-up |
| Test that only two places start a turn | R16: the test names the follow-up script too |
| "Hey Jarvis" ignored in a wake-word turn that records or waits | no change (SPK-B1); the present test of a busy speaker guards it |

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 12 | The three follow-up settings have their defaults and ranges, and a wrong value is refused at the start | CFG-B11, CFG-B12, CFG-AC2, CFG-AC12 |
| R2 | AC 12 | Compose gives the gateway the three settings | GATE-B26, GATE-AC26 |
| R3 | AC 13 | The instructions file holds the sentence for a talk, and still asks for two sentences and 25 words otherwise | AGT-B6, AGT-B43, AGT-AC6, AGT-AC42 |
| R4 | AC 13 | The model gets the follow-up instruction in every call of a follow-up turn and in no other | AGT-B5, AGT-B44, FUP-B9, AGT-AC5, AGT-AC43, FUP-AC9 |
| R5 | AC 1, AC 4 | After a whole finished answer of a wake-word or follow-up turn the gateway calls `listen` once with the pause, before `RUN_END`, and in none of the excluded cases; a device without the action is served as before | FUP-B1, FUP-B2, FUP-B4, GATE-B24, FUP-AC1, FUP-AC2, FUP-AC4, GATE-AC24 |
| R6 | AC 4 | Answered follow-up turns in a row are limited by the setting, and a turn of the wake word starts the count again | FUP-B3, FUP-AC3 |
| R7 | AC 3, AC 4 | An asked follow-up turn records as a question within its window, is answered with the earlier exchanges and remembered; without speech or words it ends with no sound and no model call | FUP-B5, FUP-B6, TURN-B29, TURN-B30, TURN-B31, FUP-AC5, FUP-AC6 |
| R8 | AC 2, AC 11 | A follow-up turn that the gateway did not ask for ends unanswered with nothing transcribed; `say` in the pause is spoken and no follow-up is kept | GATE-B10, GATE-B12, GATE-B13, GATE-AC10, GATE-AC12, GATE-AC13 |
| R9 | AC 5 | A follow-up transcript of words of ending only ends the turn with no sound, model call or further follow-up; every other transcript is asked | FUP-B7, TURN-B5, FUP-AC7, TURN-AC5 |
| R10 | AC 6 | The word of silence is never spoken or remembered, in any turn of the speaker, and asks for no follow-up | FUP-B8, TURN-B6, TURN-B33, FUP-AC8, TURN-AC6 |
| R11 | AC 6 | A follow-up turn not meant for the speaker leaves no log line that quotes it, libraries' lines included, and no DEBUG line of its agent's turn, one that quotes nothing included; a meant one writes its transcript, its answer and those lines at DEBUG | FUP-B13, CFG-B8, TURN-B20, FUP-AC13, CFG-AC8, TURN-AC20 |
| R12 | AC 6 | A follow-up turn not meant for the speaker is not traced; its tokens are in the journal | FUP-B14, TURN-B21, JRN-B2, FUP-AC14, TURN-AC21, JRN-AC10 |
| R13 | AC 7 | A follow-up turn that fails or runs out of time before a finished answer or a tool call ends with no sound, with a warning and a journal entry; after one it apologises | FUP-B11, FUP-B12, TURN-B12, JRN-B2, FUP-AC11, FUP-AC12, TURN-AC12, JRN-AC9 |
| R14 | AC 8 | On `wake_word_in_follow_up` the gateway goes on with the same turn as one of the wake word, recording from the report with the full times; `wake_word` interrupts as today | FUP-B10, TURN-B14, FUP-AC10 |
| R15 | AC 3 | A follow-up recording that holds speech has its level logged at DEBUG as a number, so that the window can later be judged in the room | FUP-B15, FUP-AC15 |
| R16 | AC 2 | The device starts one follow-up turn for a `listen` in an answered turn, after the speech has played and the pause, and for no other call | SPK-B28, SPK-B29, SPK-AC30, SPK-AC31 |
| R17 | AC 2, AC 9 | A mute press in the turn of the `listen` call or before the follow-up turn starts, or a lost gateway, an interruption or another turn between `listen` and that start, drops the follow-up turn | SPK-B30, SPK-AC32 |
| R18 | AC 8 | "Hey Jarvis" in a recording follow-up turn fires `wake_word_in_follow_up`, starts no second turn and restarts the 30 s; during a playing answer it interrupts as today | SPK-B8, SPK-B9, SPK-B10, SPK-B11, SPK-B31, SPK-AC8, SPK-AC33 |
| R19 | AC 9 | After a mute press in a follow-up turn nothing the microphones hear leaves the device for the rest of that turn | SPK-B24, SPK-B33, SPK-AC35 |
| R20 | AC 10 | The ring shows follow-up listening, a look of its own, exactly while a follow-up turn sends sound | SPK-B14, SPK-B18, SPK-B19, SPK-B32, SPK-AC14, SPK-AC19, SPK-AC34 |
| R21 | AC 11 | Sound of the microphones leaves the device only in a voice turn of the wake word or a follow-up turn | SPK-B2, SPK-B3, SPK-AC2, SPK-AC3 |
| R22 | AC 14 | The speaker guide says how talking on works, how it ends and is turned off, what goes to Claude and what is not kept, and shows the new ring look | SPS-B19, SPS-B20, SPS-B21, SPS-B22, SPS-B23, SPS-AC19, SPS-AC20, SPS-AC21, SPS-AC22, SPS-AC23 |
| R23 | AC 1 | A device that lacks a control is handled as older firmware: the gateway warns, naming a missing `barge_in` or `speak`, and `homespeaker say` against a device without `speak` speaks nothing, prints one line and exits 1 | GATE-B23, GATE-B25, GATE-AC23, GATE-AC25 |

## 2. Phases

### Phase 1: Settings and instructions

Goal: the three settings `SPEAKER_FOLLOW_UP_SECONDS`, `SPEAKER_FOLLOW_UP_PAUSE_MS` and `SPEAKER_FOLLOW_UP_TURNS` are whole-number fields of `Settings` with their ranges, reach the gateway through `docker-compose.yml` and are listed in `.env.example` and the setup guide's table; the second line of `instructions.md` holds the sentence for a talk; `run_turn` and `stages.answer` add the follow-up instruction for a follow-up only and report a tool call.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_settings.py` | CFG-AC2 | `test_defaults` also asserts the defaults 5, 300 and 8 of `follow_up_seconds`, `follow_up_pause_ms` and `follow_up_turns`; comment `# CFG-AC2, AC 12` | ✓ 2026-12-23 |
| 1.2 | test | R1 | `tests/test_settings.py` | CFG-AC12 | `homespeaker config` exits 2 and names the variable for 16, -1 and 2.5 seconds, a pause of 5001 and -1, 21 and 2.5 turns and a word; it exits 0 and prints the value at each end: seconds 0 and 15, pause 0 and 5000, turns 0 and 20; comment `# CFG-AC12, AC 12` | ✓ 2026-12-23 |
| 1.3 | test | R2 | `tests/test_gateway_compose.py` | GATE-AC26 | The gateway's environment names every variable of GATE-B26, each of the three follow-up ones as `NAME=${NAME:-}`, so that a value not in `.env` is empty and the default holds | ✓ 2026-12-23 |
| 1.4 | test | R3 | `tests/test_agent.py` | AGT-AC42 | A model call's instructions hold the sentence of AGT-B43 word for word and still ask for at most two short sentences and 25 words; comment `# AGT-AC42, AGT-AC6` | ✓ 2026-12-23 |
| 1.5 | test | R4 | `tests/test_agent.py` | AGT-AC43, AGT-AC5 | With `follow_up=True` every model call of the turn, the one after a tool round too, carries the file's text followed by the tried follow-up wording (who may be speaking, what to answer, that a question about the home or the people in it was said to somebody else, and so was a question about what the listener saw, did or plans to do, such as "Did you see what the president said?", only `SILENT` and no tool); without it the instructions are the file's text alone and hold no `SILENT`; comment `# AGT-AC43, AGT-AC5, FUP-AC9, AC 13` | ✓ 2026-12-23 |
| 1.6 | test | R13 | `tests/test_agent.py` | FUP-AC11 | `run_turn` calls `on_tool_call` before the tool's function runs, once for each tool it runs, also when a later model call fails, and not at all in a turn without a tool; comment `# FUP-AC11` | ✓ 2026-12-23 |
| 1.7 | test | R4, R13 | `tests/test_stages.py` | FUP-AC9 | `stages.answer` hands `follow_up` and `on_tool_call` to the agent: the request carries the follow-up instruction and the callback is called for a tool; comment `# FUP-AC9` | ✓ 2026-12-23 |
| 1.8 | code | R1 | `src/homespeaker/settings.py` | | Add the whole-number fields `follow_up_seconds` (`SPEAKER_FOLLOW_UP_SECONDS`, default 5, 0 to 15), `follow_up_pause_ms` (`SPEAKER_FOLLOW_UP_PAUSE_MS`, default 300, 0 to 5000) and `follow_up_turns` (`SPEAKER_FOLLOW_UP_TURNS`, default 8, 0 to 20), with the ranges as pydantic `Field` limits; no test constructs `Settings` by position | ✓ 2026-12-23 |
| 1.9 | code | R2 | `docker-compose.yml` | | The `gateway` service's environment gains `SPEAKER_FOLLOW_UP_SECONDS`, `SPEAKER_FOLLOW_UP_PAUSE_MS` and `SPEAKER_FOLLOW_UP_TURNS`, each as `NAME=${NAME:-}` | ✓ 2026-12-23 |
| 1.10 | code | R2 | `.env.example` | | In the homespeaker block, list the three settings with their defaults 5, 300 and 8, each with a comment on what it does, its range and that 0 seconds or 0 turns turns listening again off | ✓ 2026-12-23 |
| 1.11 | code | R3 | `src/homespeaker/instructions.md` | | The second line becomes: "Answer in English, in at most two short sentences and 25 words. Give only what was asked, and say each thing once. Only when the person wants to talk something over, such as an opinion, a feeling, an idea or a story, use up to 50 words and, if it helps the talk, ask one short question back." | ✓ 2026-12-23 |
| 1.12 | code | R4, R13 | `src/homespeaker/agent.py` | | `run_turn` gains the keywords `follow_up: bool = False` and `on_tool_call: Callable[[], None] \| None = None`; the follow-up instruction is a constant, put after the file's text only when `follow_up`, that says who may be speaking, to answer what goes on from the last answer or asks for a fact, an idea, an opinion or what a tool finds, that a question or request about this home or the people in it was said to somebody else, and so was a question about what the listener saw, did or plans to do, and to write only `SILENT` and call no tool for what is not meant for the model; `on_tool_call` is called just before each tool runs. No test pins the signature by position | ✓ 2026-12-23 |
| 1.13 | code | R4, R13 | `src/homespeaker/voice/stages.py` | | `answer` and `_answer` gain the same two keywords with the same defaults and pass them to `run_turn`; the other callers stay as they are | ✓ 2026-12-23 |
| 1.14 | docs | R2 | `docs/setup-guide.md` | | The gateway's settings table gains a row for each of the three follow-up settings with its default, its range and what 0 does | ✓ 2026-12-23 |

### Phase 2: Recording and held log lines

Goal: `Recorder` takes its wait for speech as `no_speech`, derives its guards from it and can start over during a recording; `voice/audio.py` gives the root mean square of samples; `logs.py` can hold one question's DEBUG lines and later write or drop them, as the recorder design and the gateway design of section 0 say.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R7 | `tests/test_detector.py` | FUP-AC6 | With `Recorder(FakeDetector(), no_speech=10)` speech that begins after 8 s is recorded and 11 s without speech give no recording; with `no_speech=2` speech after 3 s is not recorded; without guard times given, audio that stops arriving is waited for in line with `no_speech` (1 s more for speech, 17 s more in all); comment `# FUP-AC6, AC 3` | ✓ 2026-12-23 |
| 2.2 | test | R14 | `tests/test_detector.py` | FUP-AC10 | `start_over(no_speech)` during a recording forgets all audio heard before it and starts the wait and the 15 s anew, also when called right after the detector has answered; after the recording has ended it changes nothing of the next one; comment `# FUP-AC10` | ✓ 2026-12-23 |
| 2.3 | test | R15 | `tests/test_audio.py` | FUP-AC15 | The root mean square of samples of one known loudness is that loudness, of silence and of no audio 0; comment `# FUP-AC15` | ✓ 2026-12-23 |
| 2.4 | test | R11 | `tests/test_logs.py` | FUP-AC13, CFG-AC8 | Reading standard error after `configure_logging("DEBUG")`: DEBUG lines of the program and of a library logged while held, from a task and from a thread it starts too, are not written until released, then written once with the text they had when logged; dropped ones never are, a library's line that quotes nothing included; INFO and higher pass at once; lines of another context pass; comment `# FUP-AC13, CFG-AC8` | ✓ 2026-12-23 |
| 2.5 | code | R7, R14 | `src/homespeaker/voice/detector.py` | | `Recorder` takes `no_speech: float = NO_SPEECH_SECONDS`; `speech_wait` and `total_wait`, when not given, are `no_speech + 1` and `no_speech + 15 + 2`; `start_over(no_speech)` sets a flag that the loop of `record` honours, also right after the detector's answer, by forgetting all audio and starting its times again. The keywords of `tests/test_detector.py` stay | ✓ 2026-12-23 |
| 2.6 | code | R15 | `src/homespeaker/voice/audio.py` | | Add a function that gives the root mean square of 16-bit samples as a number, 0 for no audio | ✓ 2026-12-23 |
| 2.7 | code | R11 | `src/homespeaker/logs.py` | | Add a holder for one question's DEBUG records, kept in a `contextvars.ContextVar` and applied by a filter on the program's handler; a held record stores its finished message, not its arguments, and is later written through the same handler or dropped; INFO and higher pass as now | ✓ 2026-12-23 |

### Phase 3: The gateway's follow-up turn

Goal: against the fake device the gateway asks to listen, limits and expects follow-up turns, records, answers or silently ends them, takes one over on the wake word, keeps nothing of speech not meant for it, and serves a device without `listen` as before, as the gateway design of section 0 says, in `gateway/follow_up.py`, `gateway/turn.py`, `gateway/service.py`, `gateway/connection.py` (`find_controls` also gives `listen`) and `gateway/say.py` (its caller); the docstrings of `turn.py` and `service.py` name what holds now.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | chore | R5, R14 | `tests/fake_device.py` | | The fake gains the action `listen` with its integer argument `pause_ms` (on by default, `has_listen` leaves it out), records each call's pause in the log, can be told to fail the call, can report `wake_word_in_follow_up` while the turn keeps listening, and its docstring names the record `voice-connection-with-follow-up-turns.adr.md`; `serve()` still hands the service no action | ✓ 2026-12-23 | |
| 3.2 | test | R8 | `tests/test_gateway_memory.py` | TURN-AC34 | `not_remembered` picks the `speak` action by its name, as the device now lists two actions | ✓ 2026-12-23 | TURN-B33: a `say` turn is not remembered |
| 3.3 | test | R5 | `tests/test_gateway_follow_up.py` | FUP-AC1, FUP-AC2, FUP-AC4 | New file, with `listen` passed to `connected()`: one call with 300, or the set pause, before `RUN_END`, after a wake-word answer and a follow-up answer; none after `say`, a failed turn and its apology, the "could not finish" answer, a turn without speech, an answer cut by the wake word, a stop request or a lost connection, or with seconds or turns at 0; a failed call logs one warning with the error's type and the turn still ends; comment `# FUP-AC1, FUP-AC2, FUP-AC4, AC 1` | ✓ 2026-12-23 | |
| 3.4 | test | R5 | `tests/test_gateway_connection.py` | GATE-AC24 | Through `keep_connected`: a device with `listen` is asked to listen after an answer; one without it gets its question answered, no `listen` call, and no warning or error is logged; comment `# GATE-AC24` | ✓ 2026-12-23 | |
| 3.5 | test | R6 | `tests/test_gateway_follow_up.py` | FUP-AC3 | With the setting 2, `listen` follows the wake-word answer and the first follow-up answer, not the second, and again after the next wake word, a takeover of a running turn too; comment `# FUP-AC3, AC 4` | ✓ 2026-12-23 | |
| 3.6 | test | R7 | `tests/test_gateway_follow_up.py` | FUP-AC5, FUP-AC6 | A follow-up question is answered with the earlier exchanges, is remembered and is recorded within the set window; no speech in the window, or no word or no letter or digit written, ends with no sound, no model call, no trace and no journal entry; comment `# FUP-AC5, FUP-AC6, AC 3, AC 4` | ✓ 2026-12-23 | |
| 3.7 | test | R8 | `tests/test_gateway_follow_up.py` | GATE-AC13, GATE-AC10, GATE-AC12 | A `follow-up` start never asked for, or asked for and then preceded by another turn, a lost connection or a failed call, ends with nothing transcribed or spoken; `say` between `listen` and the follow-up start is spoken and the follow-up is then unasked; `say` during a follow-up turn is answered "busy"; comment `# GATE-AC13, GATE-AC10, GATE-AC12` | ✓ 2026-12-23 | |
| 3.8 | test | R9 | `tests/test_gateway_follow_up.py` | FUP-AC7, TURN-AC5 | `Okay, thanks, that's all.`, with either apostrophe, ends a follow-up turn with no sound, model call or `listen`; `OK, thanks.` ends it too; `No.`, `Okay.`, `OK.`, `OK, okay.`, `Thanks, and tomorrow?` and a wake-word `Thank you.` reach the agent; comment `# FUP-AC7, TURN-AC5, AC 5` | ✓ 2026-12-23 | |
| 3.9 | test | R10 | `tests/test_gateway_follow_up.py` | FUP-AC8, TURN-AC6 | `SILENT`, `"Silent."` and a sentence holding `SILENT` as a word are not spoken or remembered and ask for nothing, in a follow-up and a wake-word turn; `Please be silent in the library.` is spoken; a wake-word turn with the word is still traced and journalled; comment `# FUP-AC8, TURN-AC6, AC 6` | ✓ 2026-12-23 | |
| 3.10 | test | R4 | `tests/test_gateway_follow_up.py` | FUP-AC9 | The model call of a follow-up turn carries the follow-up instruction, that of a wake-word turn and of a taken-over turn does not; comment `# FUP-AC9, AC 13` | ✓ 2026-12-23 | |
| 3.11 | test | R11 | `tests/test_gateway_follow_up.py` | FUP-AC13, CFG-AC8, TURN-AC20 | Reading standard error at DEBUG: a follow-up turn answered `SILENT`, one that fails before an answer or tool call, and one ended while the agent works leave no line quoting the transcript or answer, the Claude client's request line included; a meant one writes `Transcript:`, `Answer:` and the request line; at INFO none quotes. Of the lines of the follow-up turn alone (what the turn before it logged is read off first), one not meant for the speaker holds no `Sending HTTP Request` line, the client's DEBUG line that quotes nothing, and a meant one at DEBUG holds it; comment `# FUP-AC13, CFG-AC8, TURN-AC20, AC 6` | ✓ 2026-12-23 | |
| 3.12 | test | R12 | `tests/test_gateway_follow_up.py` | FUP-AC14, TURN-AC21, JRN-AC10 | With both Langfuse keys, a follow-up turn not meant for the speaker sends nothing, also after the agent ends, and one that ran out of time and then gets a finished answer is traced; a `SILENT` follow-up adds one journal entry with its tokens; comment `# FUP-AC14, TURN-AC21, JRN-AC10` | ✓ 2026-12-23 | |
| 3.13 | test | R13 | `tests/test_gateway_follow_up.py` | FUP-AC11, FUP-AC12, TURN-AC12, JRN-AC9 | A follow-up whose first model call or speech-to-text fails, or that runs out of time before an answer or tool call, ends with no sound, one warning naming stage and kind without a said word, and one journal entry; after a tool call it speaks the apology; an answer that could not finish is spoken; comment `# FUP-AC11, FUP-AC12, TURN-AC12, JRN-AC9, AC 7` | ✓ 2026-12-23 | |
| 3.14 | test | R14 | `tests/test_gateway_follow_up.py` | FUP-AC10 | After `wake_word_in_follow_up` the same turn records from the report with the full times, words before it (queued ones too) are not transcribed, `Thanks.` is asked, a failure is apologised for and the count starts anew; a report after the recording ended changes nothing; comment `# FUP-AC10, AC 8` | ✓ 2026-12-23 | |
| 3.15 | test | R15 | `tests/test_gateway_follow_up.py` | FUP-AC15 | At DEBUG a follow-up recording with speech gives a line with its level as a number, at INFO none, and a wake-word recording gives none; comment `# FUP-AC15` | ✓ 2026-12-23 | |
| 3.23 | test | R23 | `tests/test_gateway_connection.py` | GATE-AC23 | `test_a_missing_control_is_a_warning` carries the comment `# GATE-AC23`; its cases for `barge_in` and for `speak` each keep asserting one warning that names the missing one | ✓ 2026-12-23 | GATE-B23: a device without `barge_in` or `speak` is warned about |
| 3.24 | test | R23 | `tests/test_say.py` | GATE-AC25 | `test_say_alone_fails_with_one_line` and `test_say_through_a_gateway_fails_with_one_line` carry the comment `# GATE-AC25`; both keep asserting exit code 1 and one printed line, and the test through a gateway also asserts, as the other one does, that no audio was sent to the device | ✓ 2026-12-23 | GATE-B25: `say` against a device without `speak` speaks nothing |
| 3.16 | code | R5, R6, R9, R10 | `src/homespeaker/gateway/follow_up.py` | | New module: `is_silence`, `is_ending` and `FollowUps` (the `listen` action, the count of answered follow-up turns, the "asked" flag; asks only with the action, seconds above 0 and count below the turns setting; a failed call warns with the error's type only), as the gateway design of section 0 says, `OK` counting as `okay` (FUP-B7) | ✓ 2026-12-23 | |
| 3.17 | code | R5 | `src/homespeaker/gateway/connection.py` | | `find_controls` also gives the `listen` action, or `None`, and `_connect` hands it to `service.connected`; no warning for a device without it | ✓ 2026-12-23 | |
| 3.18 | code | R5 | `src/homespeaker/gateway/say.py` | | `_say_on` unpacks the third value of `find_controls` and does not use it; no test calls `find_controls` | ✓ 2026-12-23 | |
| 3.19 | code | R5, R6, R7, R8, R14 | `src/homespeaker/gateway/service.py` | | `connected(speak, listen=None)` keeps one `FollowUps`; a `follow-up` start asked for makes a follow-up `Turn`, one not asked for a `SayTurn` with no text; every start and a lost connection drop the "asked" flag, a wake word or takeover resets the count, a follow-up start never counts as a wake word for `remember()`; `say` meeting a follow-up turn answers busy; `barge_in` of `wake_word_in_follow_up` takes the recording turn over; docstring updated. The one-argument call of `tests/test_gateway_memory.py` keeps working | ✓ 2026-12-23 | |
| 3.20 | code | R7, R9, R14, R15 | `src/homespeaker/gateway/turn.py` | | `Turn` gains `follow_up`: its recorder waits `follow_up_seconds`; a transcript with no letter or digit counts as no word; words of ending end the turn unanswered; a speech recording logs its level at DEBUG; a takeover clears `follow_up`, empties the queue, calls `start_over` and puts `b""`; the docstring names the new record and what holds now | ✓ 2026-12-23 | |
| 3.21 | code | R4, R5, R10 | `src/homespeaker/gateway/turn.py` | | Pass `follow_up` to `stages.answer`; do not speak or remember the word of silence; note that the whole finished answer was sent when the last stage is done and then, before `RUN_END`, have `FollowUps` ask | ✓ 2026-12-23 | |
| 3.22 | code | R11, R12, R13 | `src/homespeaker/gateway/turn.py` | | Pass `on_tool_call` and note a tool call; at `fail()` a follow-up with no finished answer and no tool call is marked quiet, once, and gets no apology; hold the DEBUG lines around `stages.answer` in a follow-up turn; `settle()` decides after the agent ended whether it was meant (not the word of silence, and a tool call or a finished answer) and only then writes its `Transcript:`, `Answer:` and held lines and sends the trace; the journal entry is written either way | ✓ 2026-12-23 | |

### Phase 4: The speaker's firmware

Goal: `firmware/speaker.yaml` has the action `listen`, starts the follow-up turn after the answer and the pause, drops it, hands a recording follow-up turn to the wake word, silences it on mute and shows follow-up listening, as the firmware design of section 0 says.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R16 | `tests/test_speaker_voice.py` | SPK-AC30, SPK-AC31 | The pretend speaker learns the new flags and `listen_pause`, the action `listen`, `script.stop`, and holds the script `follow_up` as due until a test lets the pause pass. One follow-up turn with phrase `follow-up` follows an answered turn after playing and pause, also with two calls; none without a call, outside a turn, in a `say` turn, without speech or with `interrupt` running; an answer not yet marked playing still counts; comment `# SPK-AC30, SPK-AC31, AC 2` | ✓ 2026-12-23 | |
| 4.2 | test | R17 | `tests/test_speaker_voice.py` | SPK-AC32 | Mute in the turn of the call, before or after `listen`, or in the pause (also undone at once), a lost gateway, an interruption, "Hey Jarvis" and `speak` in the pause each keep the follow-up turn of that call from starting; comment `# SPK-AC32` | ✓ 2026-12-23 | |
| 4.3 | test | R18 | `tests/test_speaker_voice.py` | SPK-AC33, SPK-AC8, SPK-AC10 | "Hey Jarvis" in a recording, unsilenced follow-up turn fires `barge_in` with `wake_word_in_follow_up`, starts no turn and restarts `turn_limit`; after the recording ended or when muted nothing fires; the event's types are `wake_word` and `wake_word_in_follow_up`, and the existing assertion of a single type is changed; during a follow-up answer it interrupts with `wake_word`; comment `# SPK-AC33, SPK-AC8, SPK-AC10, AC 8` | ✓ 2026-12-23 | |
| 4.4 | test | R19 | `tests/test_speaker_voice.py` | SPK-AC35 | After mute is pressed in a recording follow-up turn the microphone stays muted when unmuted again until the recording ends, then it is unmuted for the wake word; `test_apply_mute` gains these cases; comment `# SPK-AC35, AC 9` | ✓ 2026-12-23 | |
| 4.5 | test | R20 | `tests/test_speaker_voice.py` | SPK-AC34, SPK-AC14, SPK-AC19 | Eight states with a look each, `follow_up` blue with `Slow pulse`; shown exactly while a follow-up sends sound; ready in the pause, thinking after the recording and when silenced, listening after a takeover; comment `# SPK-AC34, SPK-AC14, SPK-AC19, AC 10` | ✓ 2026-12-23 | |
| 4.6 | test | R21 | `tests/test_speaker_voice.py` | SPK-AC2, SPK-AC3 | Only the wake word, `speak` and the script `follow_up` start a turn; a follow-up start unmutes an unmuted speaker, forgets the earlier stream and starts `turn_limit`; a `listen` call alone and the pause start no turn and send nothing; comment `# SPK-AC2, SPK-AC3, AC 11` | ✓ 2026-12-23 | |
| 4.7 | test | R17 | `tests/test_speaker_voice.py` | SPK-AC7 | The lost-gateway test expects the stop of `follow_up` and the cleared `listen_asked` beside `speaker.stop`; the turn-end test expects the flags of the running turn cleared and a follow-up only when asked for and played; a new turn sets the new flags anew | ✓ 2026-12-23 | SPK-B7: a lost gateway ends the turn and nothing is played |
| 4.8 | code | R16, R18, R19 | `firmware/speaker.yaml` | | Add the globals `turn_is_follow_up`, `follow_up_silenced`, `listen_asked`, `listen_pause` and `mute_pressed`; `speak` and `start_wake_turn` set the first three anew, and `start_wake_turn` clears `mute_pressed` | ✓ 2026-12-23 | |
| 4.9 | code | R16 | `firmware/speaker.yaml` | | Add the API action `listen` (`pause_ms: int`), noting the call only with the gateway connected, a turn running, `interrupt` not running, `stream_open`, not a `say` turn, not muted and not `mute_pressed`, which the mute switch turning on sets; in the tick's turn-is-over block, before the flags are cleared, `listen_asked` with `speech_playing` runs the new script `follow_up` (mode `restart`): delay `listen_pause`, check gateway, no turn, no `interrupt` and not muted, set the flags, `apply_mute`, `forget_old_stream`, start with phrase `follow-up`, `turn_limit` | ✓ 2026-12-23 | |
| 4.10 | code | R17 | `firmware/speaker.yaml` | | The mute switch turning on, `on_client_disconnected`, `interrupt`, `start_wake_turn` and `speak` stop the script `follow_up` and clear `listen_asked` | ✓ 2026-12-23 | |
| 4.11 | code | R18, R21 | `firmware/speaker.yaml` | | `barge_in` gains the type `wake_word_in_follow_up`; in `on_wake_word_detected`, after the interrupt branch, a recording, unsilenced follow-up turn of an unmuted speaker fires it, clears `turn_is_follow_up` and restarts `turn_limit` | ✓ 2026-12-23 | |
| 4.12 | code | R19 | `firmware/speaker.yaml` | | The mute switch turning on in a follow-up turn sets `follow_up_silenced`; `apply_mute` keeps the microphone muted while `turn_recording && follow_up_silenced` | ✓ 2026-12-23 | |
| 4.13 | code | R20 | `firmware/speaker.yaml` | | `update_ring` gives `follow_up` for a recording, unsilenced follow-up turn and `thinking` for a silenced one; `show_state` gives `follow_up` the blue of listening with `Slow pulse` | ✓ 2026-12-23 | |

### Phase 5: The speaker guide

Goal: `docs/speaker-guide.md` tells the owner in plain words how talking on works and ends, how to turn it off, what goes to Claude and what is not kept, lists the eighth ring look, and adds the checks that only the room can make (the echo after an answer, a television, the wake word during a follow-up turn, the look), claiming no measurement.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | test | R22 | `tests/test_speaker_setup.py` | SPS-AC19, SPS-AC20, SPS-AC21 | The guide says the speaker listens again after an answer without "Hey Jarvis" and its ring table holds the follow-up look; it names silence, words of ending and mute as ways to end; it names `SPEAKER_FOLLOW_UP_SECONDS` and `SPEAKER_FOLLOW_UP_TURNS` with 0 as off; comment `# SPS-AC19, SPS-AC20, SPS-AC21, AC 14` | ✓ 2026-12-23 |
| 5.2 | test | R22 | `tests/test_speaker_setup.py` | SPS-AC22, SPS-AC23 | The guide says that what a follow-up turn hears goes to Claude as text, never as sound, also when not meant for the speaker, and that such words are kept in no conversation, log or trace; comment `# SPS-AC22, SPS-AC23, AC 14` | ✓ 2026-12-23 |
| 5.3 | docs | R22 | `docs/speaker-guide.md` | | In section 5, explain talking on: when the speaker listens again and for how long, how to end (silence, words of ending such as "thanks" or "that's all", mute), how to turn it off, what goes to Claude and what is not kept; add the ring table's row for the slow blue pulse; add board checks for the echo after an answer, a television, the wake word during a follow-up turn and the look, claiming no measurement | ✓ 2026-12-23 |

## 3. Verification

- `make check`
- `uv run pytest`

`uv run pytest` runs every test file under `tests/`, those that carry an id of a spec of this run included; `make check` adds the lint, the format, the types and the shell syntax.

`tests/esphome_yaml.py` is not run as a test of its own, because it holds no test: it is the YAML loader that `tests/test_speaker_voice.py` and `tests/test_speaker_setup.py` import, so their run covers it.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_gateway_follow_up.py` | `uv run pytest` |
| AC 2 | `tests/test_speaker_voice.py` | `uv run pytest` |
| AC 3 | `tests/test_gateway_follow_up.py` | `uv run pytest` |
| AC 4 | `tests/test_gateway_follow_up.py` | `uv run pytest` |
| AC 5 | `tests/test_gateway_follow_up.py` | `uv run pytest` |
| AC 6 | `tests/test_gateway_follow_up.py` | `uv run pytest` |
| AC 7 | `tests/test_gateway_follow_up.py` | `uv run pytest` |
| AC 8 | `tests/test_speaker_voice.py` | `uv run pytest` |
| AC 9 | `tests/test_speaker_voice.py` | `uv run pytest` |
| AC 10 | `tests/test_speaker_voice.py` | `uv run pytest` |
| AC 11 | `tests/test_speaker_voice.py` | `uv run pytest` |
| AC 12 | `tests/test_settings.py` | `uv run pytest` |
| AC 13 | `tests/test_agent.py` | `uv run pytest` |
| AC 14 | `tests/test_speaker_setup.py` | `uv run pytest` |

## 4. Docs to update

- `docs/speaker-guide.md`: says nothing of listening again, and its ring table lacks the follow-up look (SPS-B19 to SPS-B23)
- `docs/setup-guide.md`: the gateway's settings table lacks the three follow-up settings

