---
task: tram-hearing-2
complexity: complex
status: planned
specs: [docs/specs/second-hearing.spec.md, docs/specs/voice-turn.spec.md, docs/specs/follow-up-turn.spec.md, docs/specs/tram-departures.spec.md, docs/specs/tram-timetable.spec.md, docs/specs/stop-names.spec.md, docs/specs/tram-departures-tool.spec.md, docs/specs/text-agent-instructions.spec.md, docs/specs/agent-evaluation.spec.md]
---

# Plan: hear a tram question twice and name its stop

## 0. Hand-off

- Triage note: `docs/tasks/tram-hearing-2.triage.md`; discovery hand-off: `docs/tasks/tram-hearing-2.handoff.md`
- Specs read: those of the front matter
- Why this design: the whole second hearing sits inside the transcriber, under the one lock that already holds a recording, so the gateway and `voice-check` get it through the same `transcribe` call, no other recording comes between the two hearings and the stage time covers both. The speech-to-text process decides by the recording's bytes what it may reuse, so no caller has to tell it.
- Extra files opened beyond the reading list: `docs/tasks/tram-hearing.task.md` whole (limits); `tempergraph.commands.json` and `Makefile` (commands); `src/homespeaker/gateway/follow_up.py` (`is_ending`, which the transcriber needs); `src/homespeaker/logs.py` (how held lines follow a context); `tests/test_trams_stops.py`, `tests/test_voice_check.py`, `tests/test_real_models.py`, `tests/test_golden_cases.py` (pins); `pyproject.toml` (mypy covers `tests`); `README.md`, `CHANGELOG.md`, `docs/setup-guide.md`, `docs/speaker-guide.md` (U8)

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
- Lines of the process and follow-up turns: the gateway awaits `stages.transcribe` inside `turn.held.holding()` in a follow-up turn. The reader of the process's standard error is one long-lived task with a context of its own, so the transcriber stores `contextvars.copy_context()` at the start of each request and the reader logs each line through it (`context.run`). So that no line is read after the next request has replaced the context, the program flushes its output and writes a marker line of its own to standard error (preceded by a newline) before each recording's reply, and the parent waits, inside that hearing's time limit, until the reader has seen it. The marker and empty lines are not logged; the reader ending also releases the wait. Settling a turn then writes or drops the held lines as it does today.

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
| R11 | AC 8 | A replaced first text is logged at `DEBUG` only; in a follow-up turn that line and the process's own lines wait with the turn and are dropped unless it was meant for the speaker; the replaced text reaches no trace, conversation, journal or case | TURN-B20, FUP-B13, TURN-AC20, FUP-AC13 |
| R12 | AC 9 | The repository's place-name list does not hold `Bronowice` | TURN-B16 |
| R13 | AC 10 | A text that is no stop's whole name selects, or is offered, only names that hold it from the start of a word; a text only inside words is compared by likeness | TRAM-B3, TRAM-B4, TRAM-B40, TRAM-B41, STOP-B1, STOP-AC5, STOP-AC6 |
| R14 | AC 11 | The departure function gives the timetable's stop name with departures and without, and every tool result with `departures` holds it as `stop`; the tool's description and the output of `homespeaker trams next` do not change | TRAM-B51, TTOOL-B18, TRAM-AC67, TTOOL-AC20 |
| R15 | AC 13 | The fixed board of an evaluation gives the stop's name, for stops with and without departures; its trams, times and directions do not change | AEV-B42, AEV-AC49 |
| R16 | AC 12 | The line of the prompt in `instructions.md` holds the sentence of AGT-B72 right after its first and the example with `Wawel`, word for word as in the triage note; the rest of the prompt is unchanged | AGT-B68, AGT-B72, AGT-B69, AGT-AC67, AGT-AC71, AGT-AC68 |

## 2. Phases

### Phase 1: Stop names from the start of a word

Goal: R13 in `trams/stops.py` (the design's pattern; the docstrings of `find_stop` and `UnknownStopError` say the same), proved in `tests/test_trams_stops.py` with invented or well-known stops; the existing test of an empty text stays green, and any test that asks for a part inside a word is found by search and adjusted.
Weight: light

### Phase 2: The departure board names its stop and ranks the busiest

Goal: R7 and R14, R15: `cached` and `calls_by_stop_name` in `trams/timetable.py`, `busiest_stops` and `DepartureBoard.stop_name` in `trams/board.py`, `"stop": board.stop_name` in the result of `trams/tool.py` with the tool's docstring word for word, and `stop_name=name` in `fixed_trams.py`. The tests that build a `DepartureBoard` by position (`tests/test_trams_tool.py`, near lines 232, 252, 365 and 511) or compare a whole one (`tests/test_trams_board.py`, near line 277) give it the name; `tests/test_golden_cases.py` proves R15 beside its unchanged fixed departures. `trams next` prints what it prints today.
Weight: light

### Phase 3: The speech-to-text process takes a hint and reads the sound once

Goal: the program side of R10 and R11 in `voice/whisper_program.py` (the request's hint, the cache of `encode`, the end-of-recording marker) with the matching request in `voice/speech_to_text.py`, so that hearing once works as today. In `tests/fake_speech.py` the fake engine records each call with its hint and each `encode` it really ran (the override's cache is what is tested, so the count is taken in the fake's own `encode`), builds its features from the audio so two recordings differ, and can answer a second call for the same audio with another text, a failure, a hang or a delay; `tests/test_speech_to_text.py` still passes.
Weight: light

### Phase 4: The second hearing

Goal: R1 to R6, R8, R9 and R11: `voice/words.py` (with `is_ending` moved out of `gateway/follow_up.py`), the rules, limits, giving up, log lines and per-request log context in `voice/speech_to_text.py`, `busy_stops` passed by `load_speech_models` in `voice/check.py`, and `held.holding()` around the transcription of a follow-up turn in `gateway/turn.py`. The tests use the real `WhisperTranscriber` on the fake engine with short limits, an invented timetable or a stand-in list of stops, a turn of the wake word, a follow-up turn and `voice-check`; a limit is crossed by a hang or a delay far above it, never by a close race, and no log assertion depends on when a line of the process is read.
Weight: heavy (many-tests)

### Phase 5: The prompt, the place names and the guides

Goal: R16 and R12: the two changes of the one line in `src/homespeaker/instructions.md`, with the whole-prompt test of `tests/test_agent.py` (near lines 450-453) changed first; `Bronowice` removed from `src/homespeaker/place_names.txt`, with `tests/test_place_names.py` expecting it gone; the documents of section 4 updated. Nothing under `evals/` changes.
Weight: light

## 3. Verification

- `make check`

`make check` runs the whole test suite, so it covers every test that carries an id of a spec this run edits. `tests/test_real_models.py` is left out by the repository's own settings, as it needs the fetched models. `tests/test_trams_speed.py` can fail on a busy machine and is not changed. `homespeaker eval-check` is not run: it fails until the operator has evaluated the changed prompt, which the task expects.

## 4. Docs to update

- `docs/setup-guide.md`: its line on how long speech-to-text takes does not hold for a tram question, which is transcribed a second time with the busiest stops of the cached timetable; say so under the voice gateway
- `CHANGELOG.md`: the unreleased changes lack the second hearing, matching a part of a stop name from the start of a word, the stop named in tram answers and `stop` in the tool's result
