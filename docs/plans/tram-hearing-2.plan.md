---
task: tram-hearing-2
complexity: complex
status: in-progress
specs: [docs/specs/second-hearing.spec.md, docs/specs/voice-turn.spec.md, docs/specs/follow-up-turn.spec.md, docs/specs/settings.spec.md, docs/specs/tram-departures.spec.md, docs/specs/tram-timetable.spec.md, docs/specs/stop-names.spec.md, docs/specs/tram-departures-tool.spec.md, docs/specs/text-agent-instructions.spec.md, docs/specs/agent-evaluation.spec.md]
---

# Plan: hear a tram question twice and name its stop

## 0. Hand-off

- Triage note: `docs/tasks/tram-hearing-2.triage.md`; discovery hand-off: `docs/tasks/tram-hearing-2.handoff.md`
- Specs read: those of the front matter
- Why this design: the whole second hearing sits inside the transcriber, under the one lock that already holds a recording, so the gateway and `voice-check` get it through the same `transcribe` call, no other recording comes between the two hearings and the stage time covers both. The speech-to-text process decides by the recording's bytes what it may reuse, so no caller has to tell it.
- Extra files opened beyond the reading list: `docs/tasks/tram-hearing.task.md` whole (limits); `tempergraph.commands.json` and `Makefile` (commands); `src/homespeaker/gateway/follow_up.py` (`is_ending`, which the transcriber needs); `src/homespeaker/logs.py` (how held lines follow a context); `tests/test_trams_stops.py`, `tests/test_voice_check.py`, `tests/test_real_models.py`, `tests/test_golden_cases.py` (pins); `pyproject.toml` (mypy covers `tests`); `README.md`, `CHANGELOG.md`, `docs/setup-guide.md`, `docs/speaker-guide.md` (U8); `docs/tasks/tram-hearing-2.report.md`, `docs/specs/settings.spec.md`, `docs/research/library-log-lines-that-quote-a-transcript.rsrch.md`, `tests/test_second_hearing.py`, `tests/test_whisper_program.py` (which lines of a follow-up turn are written, and the tests that say so)
- CFG-B8 and the lines of a follow-up turn: every `DEBUG` line of the hearing of a follow-up turn waits with the turn, one that quotes nothing included, because a library's line that quotes the recording is not reliably told from one that does not; the agent's turn is treated the same way. CFG-B8 and CFG-AC8 say so (row 4.24). The loading lines of a process that replaces a failed one quote nothing and belong to no hearing, so they are written (row 4.21)

### Design: the speech-to-text side

- New module `src/homespeaker/voice/words.py`: `is_ending` with its patterns, moved from `gateway/follow_up.py` (the voice package must not import the gateway, and `voice-check` must not load the device library), and `holds_tram_word(text)`: the casefolded runs of `[^\W_]+` meet the ten words. `gateway/turn.py` imports `is_ending` from the new module.
- `WhisperTranscriber.__init__` gains keyword arguments with defaults, so that today's calls in the tests stay valid: `names` (the first hint's names, settings first, none twice), `busy_stops: Callable[[], Sequence[str]] | None` (`None`: never a second hearing), `first_seconds=4.0`, `second_seconds=4.0`. `make_transcriber` passes its `names` and takes `busy_stops` the same way. `check.load_speech_models` passes `functools.partial(busiest_stops, settings.data_dir)`; the gateway loads its models through it, so `gateway/service.py` and `voice/check.py`'s flow need no other change.
- `Transcriber.transcribe(pcm) -> str` keeps its signature and returns the transcript: the text that counts.
- Order inside `_transcribe`, under the lock: first `_ask` within `recording_seconds` (12 s, as today); apply the sound-label rule (TURN-B42) to the text; stop there unless it holds a tram word, is not `is_ending`, was written within `first_seconds` of the `_ask`, fewer than 25 first names exist and `busy_stops` is set; read the stops with `await asyncio.to_thread(busy_stops)`; stop there when it gives none; build the hint with `example_questions(names + more)`, where `more` is the first `min(20, 25 - len(names))` busy stops not in `names` as written; second `_ask` within `second_seconds`; apply TURN-B42 to it; return it if it holds a tram word, else the first.
- Giving up: an exception from the second `_ask` (a timeout included) kills the process, starts a new one as a failed first hearing does, writes the warning `The second hearing was given up: <error type>` and returns the first text. A `BaseException` still stops the process and is raised.
- A failed read of the busy stops is not a given-up second hearing, as none has begun: it returns the first text, leaves the process alone and writes its own warning, `No second hearing, the busy stops could not be read: <error type>`. Both warnings are on the logger of `speech_to_text.py` and quote no text.
- A replaced first text is logged once at `DEBUG` (`Replaced first text: …`); a discarded second text is not logged.
- Protocol: after the settings line, a request is the hint (4 bytes of length and UTF-8 bytes; length 0 means the hint of the settings) and then the recording (length and bytes). The reply is unchanged.
- In `whisper_program.py` the `encode` override keeps its results in a dictionary keyed by the bytes of the cut features. The dictionary is emptied whenever a request's recording differs from the one before. This does not depend on how often faster-whisper calls `encode` in one transcription (U6), and nothing of it is printed, logged or written.
- Lines of the process and follow-up turns: the gateway awaits `stages.transcribe` inside `turn.held.holding()` in a follow-up turn. The reader of the process's standard error is one long-lived task with a context of its own, so the transcriber stores `contextvars.copy_context()` at the start of each request and the reader logs each line through it (`context.run`). So that no line is read after the next request has replaced the context, the program flushes its output and writes a marker line of its own to standard error (preceded by a newline) before each recording's reply, and the parent waits, inside that hearing's time limit, until the reader has seen it. The marker and empty lines are not logged; the reader ending also releases the wait. A new process has no stored context until it is given a recording, and its reader runs in an empty one, so that a process which replaces a failed one during a follow-up turn does not load with that turn's lines held. Settling a turn then writes or drops the held lines as it does today.

### Design: the tram side

- `trams/timetable.py`: `cached(data_dir) -> Timetable | None` gives the copy that `_downloaded_on` accepts, however old, and never downloads; `Timetable.calls_by_stop_name()` gives `(stop_name, calls)` for every stop name, a `LEFT JOIN` of `stops` with `stop_times`, so a name with no call has 0.
- `trams/board.py`: `busiest_stops(data_dir) -> tuple[str, ...]` adds up the names that `fold` makes equal, shows the smallest spelling and sorts by `(-calls, fold(name), name)`. It gives `()` with no usable copy. The query runs once for each copy: a `functools.lru_cache(maxsize=1)` helper keyed on the file's path, inode, modification time and size.
- `DepartureBoard` gains `stop_name: str = field(kw_only=True)`: required, so mypy finds a constructor that forgets it, and keyword-only, so the field order stays.
- `trams/stops.py`: a name contains the asked text when `re.search(r"(?<![^\W_])" + re.escape(wanted), key)` finds it. An empty text is found at the start of every name, as today; a text that begins with a sign counts where that sign itself follows a sign or a space, or starts the name (U9).

### Detail lines settled

| Line | Settled by |
|---|---|
| U3, a tram word in a sound label | R1: labels alone are no words; beside words the label stays in the text and counts |
| U4, the same recording and the same copy | R10, R7 and the design: the recording's bytes; the file's inode, time and size, once for each copy |
| U5, logging the replaced text | R11 |
| U6, `encode` | R10: the cache is keyed by content |
| U7, a wake word during a hearing; the given-up line | No cancelling code: the transcription task is shielded as today and both hearings finish, at most 4 s more for the next recording; TURN-B14 and TURN-B15 already hold. The line is that of the design's "Giving up" |
| U8, documents | Docs to update |
| U9, empty text and leading sign | R13 |
| Another recording between two hearings | None can come: one lock holds both; R10 holds in any case |
| The process keeps only the last recording | R10 |
| The next recording waits while the new process loads | R5: it takes the lock after the new process has loaded, as after a failed first hearing |
| 20 s of TURN-B12 over both hearings | No change: the turn's deadline is untouched |
| A failure while reading the busy stops | R3, and the design for its own warning |
| Platforms spelled differently | R7 |
| Fewer than 20 further stops | R6: those there are; with none further, the second hint lists the first names |
| Long names past the model's 223 tokens | No change: the task bounds the list at 25 names and no criterion bounds tokens |
| The replaced text goes to no record | R11: only the returned transcript reaches the gateway and `voice-check` |
| `make_transcriber` takes no data folder | It takes `busy_stops` instead |
| `tests/test_place_names.py` expects `Bronowice` | R12 |

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A recording is heard a second time when its first text, after the sound-label rule, holds one of the ten words as a whole word in any letter case, save as R2 to R4 say; a text of only words of ending is heard once | HEAR-B1, HEAR-B2, TURN-B42, HEAR-AC1, HEAR-AC2 |
| R2 | AC 2 | The second hint has the form of the first, lists the first names in their order and then the busiest stops not among them as written, 20 at most and 25 names in all; a first hint of 25 names or more gets no second hearing | HEAR-B4, HEAR-B6, TURN-B34, TURN-B37, HEAR-AC4, HEAR-AC6 |
| R3 | AC 3 | With no cached timetable that can be read, a failure while reading it included, there is no second hearing and the first text is the transcript; an earlier day's copy serves, and no second hearing requests the timetable | HEAR-B5, TRAM-B52, HEAR-AC5, TRAM-AC68 |
| R4 | AC 5 | A first hearing that writes its text more than 4 seconds after it was given the recording is the only one | HEAR-B3, HEAR-AC3 |
| R5 | AC 5 | A second hearing that fails or has not written its text 4 seconds after it was given the recording is given up: the first text is the transcript, no speech model counts as failed, and a new process transcribes the next recording | HEAR-B8, HEAR-B9, TURN-B12, TURN-B28, FUP-B11, HEAR-AC8, HEAR-AC9 |
| R6 | AC 4 | The transcript is the second text when it holds a tram word and the first otherwise, also when the second is empty; the rules on words of ending, the word of silence, the question asked, the trace and the conversation apply to it | HEAR-B7, FUP-B7, TURN-B5, HEAR-AC7 |
| R7 | AC 2, AC 3 | The departure board gives the cached timetable's stop names by their calls on every date, names equal without case and diacritics counted together, most first and equal ones alphabetically, without a download | TRAM-B50, TRAM-B52, TRAM-AC66, TRAM-AC68 |
| R8 | AC 6 | Turns of the wake word, follow-up turns and `voice-check` follow R1 to R6 through the one transcriber, which gets the busy stops of the data folder where the speech models are loaded | HEAR-B1, HEAR-B7, HEAR-B8, HEAR-AC14 |
| R9 | AC 6 | The traced and the printed time of speech-to-text run from the start of the first hearing to the end of the second | HEAR-B10, TURN-B21, TURN-B24, HEAR-AC10 |
| R10 | AC 7 | The speech-to-text process reads a recording's sound once for both hearings, uses nothing read of another recording, keeps it in memory only and writes none of it to a file or a log line | HEAR-B11, HEAR-B12, HEAR-B13, HEAR-AC11, HEAR-AC12, HEAR-AC13 |
| R11 | AC 8 | A replaced first text is logged at `DEBUG` only; in a follow-up turn that line and every `DEBUG` line of the hearing, one that quotes nothing included, wait with the turn and are dropped unless it was meant for the speaker; the loading lines of a process that replaces a failed one are written; the replaced text reaches no trace, conversation, journal or case | TURN-B20, FUP-B13, CFG-B8, TURN-AC20, FUP-AC13, CFG-AC8 |
| R12 | AC 9 | The repository's place-name list does not hold `Bronowice` | TURN-B16 |
| R13 | AC 10 | A text that is no stop's whole name selects, or is offered, only names that hold it from the start of a word; a text only inside words is compared by likeness | TRAM-B3, TRAM-B4, TRAM-B40, TRAM-B41, STOP-B1, STOP-AC5, STOP-AC6 |
| R14 | AC 11 | The departure function gives the timetable's stop name with departures and without, and every tool result with `departures` holds it as `stop`; the tool's description and the output of `homespeaker trams next` do not change | TRAM-B51, TTOOL-B18, TRAM-AC67, TTOOL-AC20 |
| R15 | AC 13 | The fixed board of an evaluation gives the stop's name, for stops with and without departures; its trams, times and directions do not change | AEV-B42, AEV-AC49 |
| R16 | AC 12 | The line of the prompt in `instructions.md` holds the sentence of AGT-B72 right after its first and the example with `Wawel`, word for word as in the triage note; the rest of the prompt is unchanged | AGT-B68, AGT-B72, AGT-B69, AGT-AC67, AGT-AC71, AGT-AC68 |

## 2. Phases

### Phase 1: Stop names from the start of a word

Goal: R13 in `trams/stops.py` (the design's pattern; the docstrings of `find_stop` and `UnknownStopError` say the same), proved in `tests/test_trams_stops.py` with invented or well-known stops; the existing test of an empty text stays green, and any test that asks for a part inside a word is found by search and adjusted.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R13 | `tests/test_trams_stops.py` | STOP-AC5 | New test, labelled `# STOP-AC5, AC 10`: of invented stops, a text that stands at the start of a word of one name (after a space and after a sign) selects that stop though it stands inside a word of another, and `szyna` over `Stara Olszyna` selects none and is compared by likeness (`UnknownStopError` with `by_spelling` filled). A search of the tests found none that asks for a part inside a word; the test of an empty text stays as it is | ✓ 2026-12-24 |
| 1.2 | test | R13 | `tests/test_trams_stops.py` | STOP-AC6 | New test, labelled `# STOP-AC6, AC 10`: for a text that several invented names hold at the start of a word and one more holds only inside a word, the offered names are the former only | ✓ 2026-12-24 |
| 1.3 | code | R13 | `src/homespeaker/trams/stops.py` | | In `find_stop`, a name contains the asked text when `re.search(r"(?<![^\W_])" + re.escape(wanted), key)` finds it; the docstrings of `find_stop` and `UnknownStopError` say "holds it from the start of a word" | ✓ 2026-12-24 |

### Phase 2: The departure board names its stop and ranks the busiest

Goal: R7 and R14, R15: `cached` and `calls_by_stop_name` in `trams/timetable.py`, `busiest_stops` and `DepartureBoard.stop_name` in `trams/board.py`, `"stop": board.stop_name` in the result of `trams/tool.py` with the tool's docstring word for word, and `stop_name=name` in `fixed_trams.py`. The tests that build a `DepartureBoard` by position (`tests/test_trams_tool.py`, near lines 232, 252, 365 and 511) or compare a whole one (`tests/test_trams_board.py`, near line 277) give it the name; `tests/test_golden_cases.py` proves R15 beside its unchanged fixed departures. `trams next` prints what it prints today.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R7 | `tests/test_trams_board.py` | TRAM-AC66 | New test, labelled `# TRAM-AC66, AC 2`: over a cached invented timetable, `busiest_stops(data_dir)` orders the stop names by their calls on every date, a trip's last call included, adds up the platforms of names that differ only in case or diacritics under the smallest spelling, puts equal ones in alphabetical order with `Ł` read as `l`, and lists a name with no call last | ✓ 2026-12-24 |
| 2.2 | test | R3, R7 | `tests/test_trams_timetable.py` | TRAM-AC68 | New test, labelled `# TRAM-AC68, AC 3`: `busiest_stops` gives `()` with no cached file and with a file that is no timetable, gives the stops of a copy from an earlier day, makes no request for the timetable in any of these, queries one copy once however often it is asked and queries again after the copy is replaced | ✓ 2026-12-24 |
| 2.3 | test | R14 | `tests/test_trams_board.py` | TRAM-AC67 | New test, labelled `# TRAM-AC67, AC 11`: the board holds the timetable's `stop_name` with departures and without, for a whole name, a part of one and a line that never stops there. The whole-board comparison of `test_a_day_without_service_is_an_empty_board` gains `stop_name="Rondo Mogilskie"` | ✓ 2026-12-24 |
| 2.4 | test | R14 | `tests/test_trams_tool.py` | TTOOL-AC20 | New test, labelled `# TTOOL-AC20, AC 11`: every result with `departures` holds the timetable's name in `stop`, with a departure and without, for a whole name, a part of one, a clearly closest stop and a line that never stops there; a result without `departures` holds no `stop`. The four places that build a `DepartureBoard` by position (the busy-stop test twice, `tool_over`, `tool_with_directions`) pass `stop_name=`. The description test stays unchanged | ✓ 2026-12-24 |
| 2.5 | test | R15 | `tests/test_golden_cases.py` | AEV-AC49 | New test, labelled `# AEV-AC49, AC 13`: for every stop of `PUBLIC_STOPS`, asked with no line and with line `6`, the result of the tool over `fixed_departures` holds that stop's name in `stop`. The tests of the fixed departures and directions stay unchanged | ✓ 2026-12-24 |
| 2.6 | code | R3, R7 | `src/homespeaker/trams/timetable.py` | | Add `cached(data_dir: Path) -> Timetable \| None`: the copy that `_downloaded_on` accepts, however old, with `may_be_out_of_date=True`, and `None` otherwise; it never downloads and writes nothing | ✓ 2026-12-24 |
| 2.7 | code | R7 | `src/homespeaker/trams/timetable.py` | | Add `Timetable.calls_by_stop_name()`, giving `(stop_name, calls)` for every stop name by a `LEFT JOIN` of `stops` with `stop_times`, so that a name with no call has 0 | ✓ 2026-12-24 |
| 2.8 | code | R3, R7 | `src/homespeaker/trams/board.py` | | Add `busiest_stops(data_dir: Path) -> tuple[str, ...]`: `()` with no usable copy from `cached`; else add up the names that `fold` makes equal, show the smallest spelling and sort by `(-calls, fold(name), name)`. The query runs in a `functools.lru_cache(maxsize=1)` helper keyed on the file's path, inode, modification time and size | ✓ 2026-12-24 |
| 2.9 | code | R14 | `src/homespeaker/trams/board.py` | | `DepartureBoard` gains `stop_name: str = field(kw_only=True)`, documented in the docstring of `next_departures`, which passes `min(names[platform] for platform in platforms)` and uses the same value for `LineNeverStops` | ✓ 2026-12-24 |
| 2.10 | code | R14 | `src/homespeaker/trams/tool.py` | | The result that holds `departures` also holds `"stop": board.stop_name`; the docstring of the inner `tram_departures` stays word for word | ✓ 2026-12-24 |
| 2.11 | code | R15 | `src/homespeaker/fixed_trams.py` | | `fixed_departures` passes `stop_name=name` to its `DepartureBoard`; trams, times and directions stay | ✓ 2026-12-24 |

### Phase 3: The speech-to-text process takes a hint and reads the sound once

Goal: the program side of R10 and R11 in `voice/whisper_program.py` (the request's hint, the cache of `encode`, the end-of-recording marker) with the matching request in `voice/speech_to_text.py`, so that hearing once works as today. In `tests/fake_speech.py` the fake engine records each call with its hint and each `encode` it really ran (the override's cache is what is tested, so the count is taken in the fake's own `encode`), builds its features from the audio so two recordings differ, and can answer a second call for the same audio with another text, a failure, a hang or a delay; `tests/test_speech_to_text.py` still passes.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | chore | R5, R10, R11 | `tests/fake_speech.py` | | The fake engine appends each `transcribe` call with its hint and samples to a file, builds its features from the audio so that two recordings differ, counts in its own `encode` each reading it really ran (`encode` gives the frames and a tag of the audio, and `asked["frames"]` stays the number of frames), and `FakeWhisper` can script for a second call with the same audio another text, a failure, a hang or a delay, and a delay for the first. `answer`, `asked` and `builds` keep their meaning for the tests that use them | ✓ 2026-12-24 |
| 3.2 | test | R10 | `tests/test_whisper_program.py` | HEAR-AC11 | New file that runs `homespeaker.voice.whisper_program` on the fake engine over its pipes. Test labelled `# HEAR-AC11, AC 7`: two requests with one recording and different hints read its sound once, the engine gets each request's hint, and a hint of length 0 gives it the hint of the settings | ✓ 2026-12-24 |
| 3.3 | test | R10 | `tests/test_whisper_program.py` | HEAR-AC12 | Test labelled `# HEAR-AC12, AC 7`: after recording A and then recording B, a new request for A reads A's sound again, and its text comes from A's own sound | ✓ 2026-12-24 |
| 3.4 | test | R10 | `tests/test_whisper_program.py` | HEAR-AC13 | Test labelled `# HEAR-AC13`: after a recording has been asked twice, no file in the working folder and no line on standard error holds what was read of its sound | ✓ 2026-12-24 |
| 3.5 | test | R11 | `tests/test_whisper_program.py` | AC 8 | Test labelled `# AC 8`, with no id of a spec, as it asserts the marker only: before each recording's reply the program has written to standard error, after everything the engine printed for it, a newline and its marker line, so that no line of one recording is read as the next one's | ✓ 2026-12-24 |
| 3.6 | code | R10 | `src/homespeaker/voice/whisper_program.py` | | A request after the settings line is the hint (4 bytes of length and UTF-8 bytes; length 0 means the hint of the settings) and then the recording (length and bytes); `Whisper.write` takes the hint and passes it as `initial_prompt`. The module docstring says so; the reply is unchanged | ✓ 2026-12-24 |
| 3.7 | code | R10 | `src/homespeaker/voice/whisper_program.py` | | The `encode` override keeps its results in a dictionary keyed by the bytes of the cut features; the dictionary is emptied whenever a request's recording differs from the one before. Nothing of it is printed, logged or written | ✓ 2026-12-24 |
| 3.8 | code | R11 | `src/homespeaker/voice/whisper_program.py` | | Before each recording's reply, flush the output and write to standard error a newline and a marker line, a public constant of this module | ✓ 2026-12-24 |
| 3.9 | code | R10, R11 | `src/homespeaker/voice/speech_to_text.py` | | The request of a recording starts with a hint of length 0; `_forward_lines` logs neither the marker line nor an empty line | ✓ 2026-12-24 |

### Phase 4: The second hearing

Goal: R1 to R6, R8, R9 and R11: `voice/words.py` (with `is_ending` moved out of `gateway/follow_up.py`), the rules, limits, giving up, log lines and per-request log context in `voice/speech_to_text.py`, `busy_stops` passed by `load_speech_models` in `voice/check.py`, and `held.holding()` around the transcription of a follow-up turn in `gateway/turn.py`, with `docs/specs/settings.spec.md` saying which of those lines are not written. The tests use the real `WhisperTranscriber` on the fake engine with short limits, an invented timetable or a stand-in list of stops, a turn of the wake word, a follow-up turn and `voice-check`; a limit is crossed by a hang or a delay far above it, never by a close race, and no log assertion depends on when a line of the process is read.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R1 | `tests/test_second_hearing.py` | HEAR-AC1 | New file that runs the real `WhisperTranscriber` on the fake engine with a stand-in `busy_stops` and short limits. Test labelled `# HEAR-AC1, AC 1`: each of the ten words, in any letter case, is followed by a second hearing, also beside a sound label and inside one that stands beside words; `trampoline`, `stopped`, `online`, a text without them and labels alone are heard once | ✓ 2026-12-24 |
| 4.2 | test | R1 | `tests/test_second_hearing.py` | HEAR-AC2 | Test labelled `# HEAR-AC2, AC 1`: `Okay, stop.` is heard once and `Stop the tram.` twice, the former also in a turn of the wake word, where the agent is asked it | ✓ 2026-12-24 |
| 4.3 | test | R2 | `tests/test_second_hearing.py` | HEAR-AC6 | Test labelled `# HEAR-AC6, AC 2`: the second hint has the form of TURN-B34, lists the first names in order and then the busiest stops not among them as written, 20 at most and 25 names in all; with no first name it lists the 20 busiest | ✓ 2026-12-24 |
| 4.4 | test | R2 | `tests/test_second_hearing.py` | HEAR-AC4 | Test labelled `# HEAR-AC4, AC 2`: a first hint of 25 names gets no second hearing and one of 24 gets one with one busy stop | ✓ 2026-12-24 |
| 4.5 | test | R3 | `tests/test_second_hearing.py` | HEAR-AC5 | Test labelled `# HEAR-AC5, AC 3`, with `make_transcriber` and `busiest_stops` of a data folder: an empty folder and an unreadable file give one hearing, a copy from an earlier day two, with no request for the timetable; a `busy_stops` that raises or gives none leaves the first text, the same process and, when it raises, its warning that quotes no text | ✓ 2026-12-24 |
| 4.6 | test | R4 | `tests/test_second_hearing.py` | HEAR-AC3 | Test labelled `# HEAR-AC3, AC 5`: with a short `first_seconds`, a first hearing delayed far beyond it is the only one and its text the transcript, and one that is not delayed, under a generous limit, is followed by a second | ✓ 2026-12-24 |
| 4.7 | test | R5 | `tests/test_second_hearing.py` | HEAR-AC8 | Test labelled `# HEAR-AC8, AC 5`: a second hearing that hangs past a short `second_seconds` and one whose process ends give the first text, the turn is answered without the apology, and one warning names the error type and quotes no text | ✓ 2026-12-24 |
| 4.8 | test | R5 | `tests/test_second_hearing.py` | HEAR-AC9 | Test labelled `# HEAR-AC9, AC 5`: after a given-up second hearing a new process transcribes the next recording | ✓ 2026-12-24 |
| 4.9 | test | R6 | `tests/test_second_hearing.py` | HEAR-AC7 | Test labelled `# HEAR-AC7, AC 4`: the second text is the transcript when it holds a tram word; the first is when it holds none, is empty or is only sound labels; the agent is asked the transcript, the trace and the conversation hold it, and a second text of words of ending ends a follow-up turn | ✓ 2026-12-24 |
| 4.10 | test | R8 | `tests/test_second_hearing.py` | HEAR-AC14 | Test labelled `# HEAR-AC14, AC 6`: a turn of the wake word, a follow-up turn and a `voice-check` run with the real `load_speech_models` over a data folder with an invented timetable each hear a tram question twice, choose the text as HEAR-B7 says and give up a failing second hearing | ✓ 2026-12-24 |
| 4.11 | test | R9 | `tests/test_second_hearing.py` | HEAR-AC10 | Test labelled `# HEAR-AC10, AC 6`: with both hearings delayed, the printed time of `voice-check` and the traced time of a turn are at least the sum of the delays, and a given-up second hearing's time is counted | ✓ 2026-12-24 |
| 4.12 | test | R11 | `tests/test_second_hearing.py` | TURN-AC20 | Test labelled `# TURN-AC20, AC 8`: at `INFO` no line quotes either text, a discarded second text is logged at no level, and at `DEBUG` a replaced first text is logged once, as `Replaced first text: …`; nothing of it reaches the trace, the conversation or the journal | ✓ 2026-12-24 |
| 4.13 | test | R11 | `tests/test_second_hearing.py` | FUP-AC13 | Test labelled `# FUP-AC13, AC 8`: at `DEBUG`, a follow-up turn heard twice and not meant for the speaker leaves no line with either text, the process's own lines included, and one that is meant leaves the replaced first text and those lines | ✓ 2026-12-24 |
| 4.24 | docs | R11 | `docs/specs/settings.spec.md` | | In CFG-B8 the `WHEN` sentence reads: "WHEN `homespeaker` or a library it uses logs lines THE program SHALL write exactly those whose level is `SPEAKER_LOG_LEVEL` or higher, save that a DEBUG line of the hearing or of the agent's turn in a follow-up turn, whatever it holds, is not written when that turn does not count as meant for the speaker (FUP-B13), and that no line the Telegram library logs about the requests that send an alert, or about a message that quotes or pins another, is written at any level (FREQ-B19)." Its third scenario reads: "GIVEN the same level WHEN a follow-up question is answered with the word of silence THEN a debug line that quotes nothing, logged by a library in the hearing of it or in the agent's turn on it, is not written". CFG-AC8 reads: "At each log level, a line of the program or of a library at that level or higher is written and a lower one is not, save that a DEBUG line of the hearing or of the agent's turn in a follow-up turn, one that quotes nothing included, is not written when the follow-up turn does not count as meant for the speaker (FUP-B13), and that no line the Telegram library logs about the requests that send an alert, or about a message that quotes or pins another, is written at any level (FREQ-B19)". Nothing else changes | ✓ 2026-12-24 |
| 4.25 | chore | R11 | `tests/fake_speech.py` | | The fake engine also prints lines that quote no text: `a library that loads` when a model is built, and `a library that quotes nothing` in each `transcribe` | ✓ 2026-12-24 |
| 4.26 | test | R11 | `tests/test_second_hearing.py` | CFG-AC8 | Test labelled `# CFG-AC8, AC 8`, at `DEBUG`, reading standard error after `configure_logging`, with a turn of the wake word first and then a follow-up turn heard twice: `a library that quotes nothing` of the follow-up turn is written when the turn is meant for the speaker and not when it is answered with the word of silence. In a further case the second hearing hangs past a short `second_seconds` and the follow-up turn is not meant for the speaker: `a library that loads`, printed by the replacing process, is written. The test waits for that line under a time limit, as the process loads after the given-up hearing, and counts only lines logged after the first turn | ✓ 2026-12-24 |
| 4.14 | code | R1 | `src/homespeaker/voice/words.py` | | New module: `is_ending` with `_ENDINGS`, `_OKAY`, `_DROPPED` and `_PUNCTUATION`, moved from `gateway/follow_up.py`, and `holds_tram_word(text)`, true when the casefolded runs of `[^\W_]+` meet the ten words | ✓ 2026-12-24 |
| 4.15 | code | R1 | `src/homespeaker/gateway/follow_up.py` | | Remove `is_ending` and its four patterns; the module docstring points to `voice/words.py` for the words of ending | ✓ 2026-12-24 |
| 4.16 | code | R1 | `src/homespeaker/gateway/turn.py` | | Import `is_ending` from `homespeaker.voice.words` | ✓ 2026-12-24 |
| 4.17 | code | R2, R8 | `src/homespeaker/voice/speech_to_text.py` | | `WhisperTranscriber.__init__` gains keyword arguments with defaults: `names: Sequence[str] = ()`, `busy_stops: Callable[[], Sequence[str]] \| None = None`, `first_seconds=4.0`, `second_seconds=4.0`; `make_transcriber` takes `busy_stops` and passes it and its `names` | ✓ 2026-12-24 |
| 4.18 | code | R1, R2, R3, R4, R6, R9 | `src/homespeaker/voice/speech_to_text.py` | | In `_transcribe`, under the lock and as the design's "Order inside `_transcribe`" says: first `_ask` within `recording_seconds`, TURN-B42, the conditions of a second hearing, `await asyncio.to_thread(busy_stops)`, the second hint from `example_questions(names + more)` sent with the request, second `_ask` within `second_seconds`, TURN-B42, and the second text only when it holds a tram word | ✓ 2026-12-24 |
| 4.19 | code | R3, R5 | `src/homespeaker/voice/speech_to_text.py` | | An exception from the second `_ask` kills the process, starts a new one, warns `The second hearing was given up: <error type>` and returns the first text; a `BaseException` stops the process and is raised. A failed read of the busy stops returns the first text, keeps the process and warns `No second hearing, the busy stops could not be read: <error type>` | ✓ 2026-12-24 |
| 4.20 | code | R11 | `src/homespeaker/voice/speech_to_text.py` | | Log a replaced first text once at `DEBUG` as `Replaced first text: …`; a discarded second text is not logged | ✓ 2026-12-24 |
| 4.21 | code | R11 | `src/homespeaker/voice/speech_to_text.py` | | Store `contextvars.copy_context()` at the start of each request and log each line of the process through it (`context.run`). `_running_process` forgets the stored context before it starts a new process and creates the reader task with `context=contextvars.Context()`, so that a process which loads after a given-up or failed hearing has its lines held by no turn. Each hearing waits, inside its time limit, until the reader has seen the program's marker line, and the reader ending also releases the wait | ✓ 2026-12-24 |
| 4.22 | code | R8 | `src/homespeaker/voice/check.py` | | `load_speech_models` passes `busy_stops=functools.partial(busiest_stops, settings.data_dir)` to `make_transcriber` | ✓ 2026-12-24 |
| 4.23 | code | R11 | `src/homespeaker/gateway/turn.py` | | `_SpeechToTextStage.handle` awaits `stages.transcribe` inside `turn.held.holding()` in a follow-up turn | ✓ 2026-12-24 |

### Phase 5: The prompt, the place names and the guides

Goal: R16 and R12: the two changes of the one line in `src/homespeaker/instructions.md`, with the whole-prompt test of `tests/test_agent.py` (near lines 450-453) changed first; `Bronowice` removed from `src/homespeaker/place_names.txt`, with `tests/test_place_names.py` expecting it gone; the documents of section 4 updated. Nothing under `evals/` changes.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | test | R16 | `tests/test_agent.py` | AGT-AC71 | The line of the whole-prompt test holds the sentence of AGT-B72 right after its first and the example `no tram leaves Wawel in the next hour towards Bronowice or Kombinat`, word for word as in the triage note; its label comment gains `AGT-AC71, AC 12` | ✓ 2026-12-24 |
| 5.2 | code | R16 | `src/homespeaker/instructions.md` | | In the line that begins `Say with every tram you name`, add `Name the stop once in every answer about trams, by the name in the result.` after the first sentence and put `Wawel` into the example of the next one; nothing else changes | ✓ 2026-12-24 |
| 5.3 | test | R12 | `tests/test_place_names.py` | AC 9 | Labelled `# AC 9`: the list holds `Wawel` and `Rondo Mogilskie` and does not hold `Bronowice` | ✓ 2026-12-24 |
| 5.4 | code | R12 | `src/homespeaker/place_names.txt` | | Remove the line `Bronowice` | ✓ 2026-12-24 |
| 5.5 | docs | R1, R2 | `docs/setup-guide.md` | | Under the voice gateway, at the line on how long speech-to-text takes: a question that sounds like one about trams is transcribed a second time with the busiest stops of the cached timetable as hints, which takes additional time | ✓ 2026-12-24 |
| 5.6 | docs | R1, R13, R14 | `CHANGELOG.md` | | Under Unreleased, Changed: a spoken tram question is heard a second time with the busiest stops as hints; a part of a stop name counts from the start of a word; tram answers name the stop, and the tool's result holds `stop` | ✓ 2026-12-24 |

## 3. Verification

- `uv run pytest`
- `make check`

`uv run pytest` runs every test file under `tests/`, so it covers every test that carries an id of a spec this run edits, every test that reads those specs and every test that names a changed file. `make check` adds the lint, the format check, the types and the shell syntax. The tests marked `real_models`, in `tests/test_real_models.py`, are left out by the repository's own settings, as they need the fetched models. `tests/test_trams_speed.py` is not changed and can fail on a busy machine. `homespeaker eval-check` is not run: it fails until the operator has evaluated the changed prompt, which the task expects.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_second_hearing.py` | `uv run pytest` |
| AC 2 | `tests/test_second_hearing.py` | `uv run pytest` |
| AC 3 | `tests/test_second_hearing.py` | `uv run pytest` |
| AC 4 | `tests/test_second_hearing.py` | `uv run pytest` |
| AC 5 | `tests/test_second_hearing.py` | `uv run pytest` |
| AC 6 | `tests/test_second_hearing.py` | `uv run pytest` |
| AC 7 | `tests/test_whisper_program.py` | `uv run pytest` |
| AC 8 | `tests/test_second_hearing.py` | `uv run pytest` |
| AC 9 | `tests/test_place_names.py` | `uv run pytest` |
| AC 10 | `tests/test_trams_stops.py` | `uv run pytest` |
| AC 11 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 12 | `tests/test_agent.py` | `uv run pytest` |
| AC 13 | `tests/test_golden_cases.py` | `uv run pytest` |

## 4. Docs to update

- `docs/specs/settings.spec.md`: CFG-B8 and CFG-AC8 except only the `DEBUG` lines of the agent's turn on a follow-up question, and those of the hearing of a follow-up turn not meant for the speaker are not written either
- `docs/setup-guide.md`: its line on how long speech-to-text takes does not hold for a tram question, which is transcribed a second time with the busiest stops of the cached timetable; say so under the voice gateway
- `CHANGELOG.md`: the unreleased changes lack the second hearing, matching a part of a stop name from the start of a word, the stop named in tram answers and `stop` in the tool's result
