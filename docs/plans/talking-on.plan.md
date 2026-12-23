---
task: talking-on
complexity: complex
status: planned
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
- Verification: `make check` runs the whole test suite, so no test file is left out. `make firmware-check` is not a declared command in `tempergraph.commands.json`, so it cannot be listed below; the code step runs it if it can, and CI runs it on the pull request.
- Change for a person (not made by this run): the replaced record `docs/adr/voice-connection-between-gateway-and-speaker.adr.md` still reads "before the wake word no audio leaves the device", and `docs/adr/esphome-in-its-own-uv-project.adr.md` still links it. The decision rule says a replaced record is not edited, so no row touches either; the new record says it replaces the old one. A person decides whether to add a pointer.

**Names** (U10): the action `listen` with `pause_ms`, the phrase `follow-up`, the event type `wake_word_in_follow_up` (SPK-B28, SPK-B31).

**Gateway design**

- `run_turn` and `stages.answer` gain two keywords with defaults, `follow_up: bool = False` and `on_tool_call: Callable[[], None] | None = None`; `run_turn` calls the second just before it runs a tool, from the agent's thread (U11). No other caller changes. The follow-up instruction is a constant in `agent.py` with the tried wording (task file, "Who is spoken to"), put after the file's text only when `follow_up`.
- `follow_up.py` holds: `is_silence(answer)` (the whole answer is `silent` in any case with only `[\W_]` around it, or `\bSILENT\b` is in it, case-sensitive); `is_ending(transcript)` (FUP-B7: casefold, drop apostrophes of both kinds and hyphens, turn other punctuation into spaces, the whole text is made of the listed phrases and is not only `okay`); and `FollowUps`, the state across turns: the device's `listen` action, the count of answered follow-up turns, and whether one was asked for. It asks when the action exists, `SPEAKER_FOLLOW_UP_SECONDS` is above 0 and the count is below `SPEAKER_FOLLOW_UP_TURNS`. A turn of the wake word, also a takeover, sets the count to 0. A start of any turn takes the "asked" flag away, and so does a lost connection and a failed call. A failed call logs a warning with the error's type and nothing else, and the turn goes on to its end.
- `Turn` gains `follow_up` (False after a takeover). It notes "the whole finished answer was sent" when the last stage is done, and then, before `RUN_END`, has `FollowUps` ask. A follow-up start that was not asked for is served by `SayTurn` with no text, the turn that already ends unanswered. A follow-up start never counts as a wake word for `remember()`. `say` that meets a follow-up turn answers "busy", not "a wake word came first".
- A transcript of a follow-up turn with no letter or digit counts as no word.
- Silent failure: at the moment of `fail()`, a follow-up turn with no finished answer and no tool call is marked quiet and gets no apology. The mark is not recomputed later. A reply that is no finished answer and called no tool is still spoken (the hand-off's open question, "Until answered: a").
- Meant for the speaker, decided in `settle()` after the agent has ended: the answer is not the word of silence, and a tool was called or the answer is finished. Only then does a follow-up turn log its `Transcript:` and `Answer:` lines, write the held library lines and send its trace. The journal entry is written either way.
- Held lines: `logs.py` gets a small holder for one question's DEBUG records, kept in a `contextvars.ContextVar` and applied by a filter on the program's handler. The turn sets it around `stages.answer(...)` for a follow-up turn only; the task and its thread inherit it, so the Claude client's request line waits there (research F2). `settle()` then writes the held records through the same handler or drops them. A held record stores its finished message, not its arguments. INFO and higher pass as now.
- Level (FUP-B15): the recording stage logs the root mean square of a follow-up recording with speech at DEBUG; it is not held.

**Recorder design** (U9): the window bounds where speech begins, and the detector's `start_delay` is added to it as today. `Recorder` takes `no_speech` (default 5 s); the two wall-clock guards, when not given, are `no_speech + 1` and `no_speech + 15 + 2`, which keeps 6 s and 22 s for a wake word and follows a window of up to 15 s. `Recorder.start_over(no_speech)` sets a flag that the loop of `record` honours, also right after the detector's answer: it forgets all audio and starts its times again. On a takeover the turn empties its queue, calls `start_over` and puts `b""` to wake the loop. A report after the recording has ended changes nothing.

**Firmware design**

- New globals: `turn_is_follow_up`, `follow_up_silenced`, `listen_asked`, `listen_pause`. Every start of a turn sets the first three anew.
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
| DEBUG lines and trace wait | R11, R12 |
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
| R11 | AC 6 | A follow-up turn not meant for the speaker leaves no log line that quotes it, libraries' lines included; a meant one logs its transcript and answer at DEBUG | FUP-B13, TURN-B20, FUP-AC13, TURN-AC20 |
| R12 | AC 6 | A follow-up turn not meant for the speaker is not traced; its tokens are in the journal | FUP-B14, TURN-B21, JRN-B2, FUP-AC14, TURN-AC21, JRN-AC10 |
| R13 | AC 7 | A follow-up turn that fails or runs out of time before a finished answer or a tool call ends with no sound, with a warning and a journal entry; after one it apologises | FUP-B11, FUP-B12, TURN-B12, JRN-B2, FUP-AC11, FUP-AC12, TURN-AC12, JRN-AC9 |
| R14 | AC 8 | On `wake_word_in_follow_up` the gateway goes on with the same turn as one of the wake word, recording from the report with the full times; `wake_word` interrupts as today | FUP-B10, TURN-B14, FUP-AC10 |
| R15 | AC 3 | A follow-up recording that holds speech has its level logged at DEBUG as a number, so that the window can later be judged in the room | FUP-B15, FUP-AC15 |
| R16 | AC 2 | The device starts one follow-up turn for a `listen` in an answered turn, after the speech has played and the pause, and for no other call | SPK-B28, SPK-B29, SPK-AC30, SPK-AC31 |
| R17 | AC 2, AC 9 | Mute, a lost gateway, an interruption or another turn between `listen` and the follow-up turn drops it | SPK-B30, SPK-AC32 |
| R18 | AC 8 | "Hey Jarvis" in a recording follow-up turn fires `wake_word_in_follow_up`, starts no second turn and restarts the 30 s; during a playing answer it interrupts as today | SPK-B8, SPK-B9, SPK-B10, SPK-B11, SPK-B31, SPK-AC8, SPK-AC33 |
| R19 | AC 9 | After a mute press in a follow-up turn nothing the microphones hear leaves the device for the rest of that turn | SPK-B24, SPK-B33, SPK-AC35 |
| R20 | AC 10 | The ring shows follow-up listening, a look of its own, exactly while a follow-up turn sends sound | SPK-B14, SPK-B18, SPK-B19, SPK-B32, SPK-AC14, SPK-AC19, SPK-AC34 |
| R21 | AC 11 | Sound of the microphones leaves the device only in a voice turn of the wake word or a follow-up turn | SPK-B2, SPK-B3, SPK-AC2, SPK-AC3 |
| R22 | AC 14 | The speaker guide says how talking on works, how it ends and is turned off, what goes to Claude and what is not kept, and shows the new ring look | SPS-B19, SPS-B20, SPS-B21, SPS-B22, SPS-B23, SPS-AC19, SPS-AC20, SPS-AC21, SPS-AC22, SPS-AC23 |

## 2. Phases

### Phase 1: Settings and instructions

Goal: the three settings `SPEAKER_FOLLOW_UP_SECONDS`, `SPEAKER_FOLLOW_UP_PAUSE_MS` and `SPEAKER_FOLLOW_UP_TURNS` are whole-number fields of `Settings` with their ranges, reach the gateway through `docker-compose.yml` and are listed in `.env.example` and the setup guide's table; the second line of `instructions.md` holds the sentence for a talk; `run_turn` and `stages.answer` add the follow-up instruction for a follow-up only and report a tool call.
Weight: light

### Phase 2: Recording and held log lines

Goal: `Recorder` takes its wait for speech as `no_speech`, derives its guards from it and can start over during a recording; `voice/audio.py` gives the root mean square of samples; `logs.py` can hold one question's DEBUG lines and later write or drop them, as the recorder design and the gateway design of section 0 say.
Weight: light

### Phase 3: The gateway's follow-up turn

Goal: against the fake device the gateway asks to listen, limits and expects follow-up turns, records, answers or silently ends them, takes one over on the wake word, keeps nothing of speech not meant for it, and serves a device without `listen` as before, as the gateway design of section 0 says, in `gateway/follow_up.py`, `gateway/turn.py`, `gateway/service.py`, `gateway/connection.py` (`find_controls` also gives `listen`) and `gateway/say.py` (its caller); the docstrings of `turn.py` and `service.py` name what holds now.
Weight: heavy (many-tests)

### Phase 4: The speaker's firmware

Goal: `firmware/speaker.yaml` has the action `listen`, starts the follow-up turn after the answer and the pause, drops it, hands a recording follow-up turn to the wake word, silences it on mute and shows follow-up listening, as the firmware design of section 0 says.
Weight: heavy (many-tests)

### Phase 5: The speaker guide

Goal: `docs/speaker-guide.md` tells the owner in plain words how talking on works and ends, how to turn it off, what goes to Claude and what is not kept, lists the eighth ring look, and adds the checks that only the room can make (the echo after an answer, a television, the wake word during a follow-up turn, the look), claiming no measurement.
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `docs/speaker-guide.md`: says nothing of listening again, and its ring table lacks the follow-up look (SPS-B19 to SPS-B23)
- `docs/setup-guide.md`: the gateway's settings table lacks the three follow-up settings

