---
task: tram-answers-and-hint
complexity: simple
status: completed
specs: [docs/specs/tram-departures.spec.md, docs/specs/tram-departures-tool.spec.md, docs/specs/voice-turn.spec.md, docs/specs/agent-evaluation.spec.md]
---

# Plan: quicker tram answers, a misheard stop and the speech-to-text hint

## 0. Hand-off

- Triage note: `docs/tasks/tram-answers-and-hint.triage.md`
- Hand-off: `docs/tasks/tram-answers-and-hint.handoff.md`
- Specs read: `docs/specs/tram-departures.spec.md`, `docs/specs/tram-departures-tool.spec.md`, `docs/specs/voice-turn.spec.md`, `docs/specs/agent-evaluation.spec.md`; decision record `docs/adr/speech-to-text-hint-lists-place-names-after-the-question.adr.md`
- Why this design: the stop search already measures likeness, so the unknown-stop error carries the likeness of each name it offers and the tool alone applies the thresholds of TTOOL-B1. The function still raises (TRAM-B25), `trams next` still reads only the names, and the evaluation's departures raise the same error, so they answer as `ask` does (AEV-B4). The tool then asks for the departures of the chosen stop by its whole name. The live feed needs one constant: the 0.3 s pause and its condition already match TRAM-B39.
- Rows left to do: 2.6 adds the two cases that criterion 3 still lacks. Row 2.5 is already in `src/homespeaker/trams/tool.py`; its text includes the paragraph of the tool's description that the file holds. That paragraph is there because the instructions tell the model not to obey text a tool returns (AGT-B7), while the description is part of the tool's definition (AGT-B8).
- Files opened beyond the reading list: `docs/specs/voice-turn.spec.md` and `docs/specs/agent-evaluation.spec.md` (named by the triage note), `docs/specs/text-agent.spec.md` AGT-B7 and AGT-B8 (row 2.5), the code report and the review note beside the triage note (what was built and found), `.tempergraph/review/` file list and diff (what the run changed), `tests/` searched for the tool's description (nothing pins it), `tempergraph.commands.json` (commands).
- Verification: `uv run pytest` runs every test file. `git diff` compares `evals/golden.yaml` with `c0c12f1`, the commit of `main` that the task's branch starts from.

The triage note's `Detail` rows, which are also the hand-off's `Left to the plan`:

- U3, the place name that is no stop: R3, row 2.6: `Olszanka` beside the stop names `Olszanica` (likeness 14/17) and `Olszyna` (0.8), in the test's own list of stops.
- U4, a lead above 0 and below 0.1: R3, row 2.6: `Rondo Molynskie` between `Rondo Młyńskie` (28/29) and `Rondo Mogilskie` (26/30), a lead of 0.099, so a required lead of less than that fails the test.

The last review's note on gap G9: R5 names TRAM-AC3 for the whole name, TRAM-AC4 for a part of a name and TTOOL-AC5 for the tool's unchanged result.

TRAM-AC53 is tested with no more than 5 similar names, within the limit of TRAM-B4; the likeness values of the TRAM-B40 scenarios are tested through which names are offered. The `Current state` of the hint's decision record describes the system as it was when the decision was taken, so it gets no row.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A live feed request with no usable feed 0.4 s after the latest one is followed by another, up to 3 in all; the first usable feed within 3 s is used; a failed request is followed as today | TRAM-B33, TRAM-B38, TRAM-B39, TRAM-B18, TRAM-AC40, TRAM-AC41, TRAM-AC47, TRAM-AC48, TRAM-AC49, TRAM-AC50, TRAM-AC51 |
| R2 | AC 2 | For a name of at least 4 letters that no stop name contains, with one stop at a likeness of at least 0.8 and 0.1 above every other, the tool gives that stop's departures for the line asked for, with the name asked for, the stop used and the instruction | TTOOL-B1, TTOOL-B2, AGT-B28, AGT-B33, TRAM-B40, TTOOL-AC1, TTOOL-AC4 |
| R3 | AC 3 | With no clearly closest stop (a misspelling between two stop names or a place that is no stop), several containing names or fewer than 4 letters, the tool gives the stop names to choose from and no departures; which names are offered does not change | AGT-B31, TTOOL-B1, TRAM-B40, TRAM-B41, AGT-AC30, TTOOL-AC2, TTOOL-AC3, TRAM-AC52, TRAM-AC53, TRAM-AC54 |
| R4 | AC 4 | For a name that no stop name contains or is similar to, the tool says that no tram stop in the current timetable has it, that the timetable holds only stops trams serve now and that no other name is to be tried | TTOOL-B3, TTOOL-AC6 |
| R5 | AC 5 | A stop asked for by its whole name, or by a part only one stop name contains, gives the result it gives today | TRAM-B3, TTOOL-B2, TRAM-AC3, TRAM-AC4, TTOOL-AC5 |
| R6 | AC 6 | `homespeaker trams next` prints the same for every name, and the departures function still raises for a name that selects no stop | TRAM-B4, TRAM-B25, TRAM-AC6 |
| R7 | AC 7 | The one log line on the live feed is written for a closest-stop answer too and names no stop, line or question | AGT-B39, AGT-AC38 |
| R8 | AC 8 | The hint is `When is the next tram? Tram 8 leaves A, B, C.` with every place name in order, the settings' first, each once; without names there is no hint | TURN-B16, TURN-B34, TURN-B35, TURN-B36, TURN-B37, TURN-AC35, TURN-AC36, TURN-AC37, TURN-AC38 |
| R9 | AC 9 | `evals/golden.yaml` stays as it is, and its cases about departures hold with the tool answering from the fixed data as `ask` would | AEV-B4, AEV-B16 |

## 2. Phases

### Phase 1: The live feed

Goal: a stalled request for the live feed is followed after 0.4 seconds.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_trams_live.py` | TRAM-AC47, TRAM-AC48, TRAM-AC49, TRAM-AC50, TRAM-AC51 | Add tests of `fetch_live` that note `time.monotonic()` of each request, by wrapping the `urllib.request.urlopen` that `FakeWeb` has put in place. A first request that stalls (5 s delay) and a second that is answered: the second is sent 0.35 to 0.6 s after the first and the feed is used. A usable feed 0.3 s after the first request, and one stamped 6 minutes ago brought at once: 1 request. Requests that all stall: no feed, 3 requests. A first request refused at once: the second follows after 0.28 to 0.39 s. Refused after 0.2 s: the second is sent 0.38 to 0.48 s after the first. First unanswered and second refused at once: the third is sent 0.38 to 0.55 s after the second. Each test's comment holds its spec id and `AC 1`. The existing tests of TRAM-AC40 and TRAM-AC41 stay as they are | ✓ 2026-12-22 | |
| 1.2 | code | R1 | `src/homespeaker/trams/web.py` | | Set `NEXT_TRY_SECONDS` to `0.4`. `TRIES`, `PAUSE_SECONDS` and the loop of `fetch_usable` stay | ✓ 2026-12-22 | |

### Phase 2: The tool's answer for a misheard stop

Goal: the agent's tool answers for the clearly closest stop and says when no stop has the name.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R3 | `tests/test_trams_stops.py` | TRAM-AC52, TRAM-AC53, TRAM-AC54 | Add tests with the existing `refused` helper over invented stops, at most 5 similar ones in each. `vierz bova` is offered `Wierzbowa`. `olszina` is offered `Stara Olszyna`, by its second word. `abcdefgxyz` is offered `Abcdefgklm` (likeness 0.7) and not `Abcdefklmn` (0.6). Each test's comment holds its spec id and `AC 3` | ✓ 2026-12-22 | TRAM-B40, TRAM-B41: which names are offered and from which likeness stay the same when the error carries likenesses |
| 2.2 | test | R2, R3, R4, R5, R6, R7 | `tests/test_trams_tool.py` | TTOOL-AC1, TTOOL-AC2, TTOOL-AC3, TTOOL-AC4, TTOOL-AC5, TTOOL-AC6, AGT-AC38, TRAM-AC6 | With `World`: `Rondo Mogilska` with line `6` gives the departures of line 6 that `Rondo Mogilskie` gives, plus `name_asked_for`, `stop_used` and the exact `instruction` of row 2.5 (AC 2). `Vavel` gives the no-tram message beside those three fields (AC 2), and logs one INFO line that holds neither `Vavel` nor `Wawel` (AC 7). `Rondo Mogilskie` and `mogil` give none of the three fields (AC 5). `trams next Vavel` exits 2, prints `Wawel` and lists no departure (AC 6). `Hogwarts` gives only the message of row 2.5: change the expected text of `test_a_name_like_no_stop_is_said_in_words` (AC 4). The existing test of `dworzec glowny` and `lagiewnicki` stays. With a helper that makes the tool over a fake departures function, which calls `find_stop` on invented names and returns an empty board: `abcdefghxy` over `Abcdefghkl` (0.8) and `Abcdefgklm` (0.7) takes the first; `abcdefghij` over `Abcdefghik` (0.9) and `Abcdefghkl` (0.8) takes the first; `Vola` takes `Wola` (AC 2). These give names and no departures (AC 3): `Brama nr 6` over `Brama nr 4` and `Brama nr 5`; `abcdefgxyz` over `Abcdefgklm` (0.7); `Vis` and `Vis 4` over `Wis` and `Wis 4` respectively, one stop at a time; `olszyn` over `Olszyna` and `Olszynianka`. Each test's comment holds its spec id and task criterion. The module docstring names `tram-departures-tool.spec.md` | ✓ 2026-12-22 | |
| 2.3 | test | R9 | `tests/test_golden_cases.py` | AC 9 | Add a test that makes `tram_departures_tool(fixed_trams.fixed_departures)` and calls it with every accepted `stop` value, and the `line`, of the `tram_departures` call of each case of the loaded golden file. Every value of `speech-wawel` (`Wawel`, `vah vel`, `Vavel`) gives line 8 in 4 minutes first; every value of `speech-mogilskie` gives a first departure in 3 minutes; `unknown-stop`, `unknown-stop-line`, `several-dworzec` and `several-teatr` give no `departures` and no `stop_used`. The comment holds `AEV-B4, AC 9`. The test reads the golden file and never writes it | ✓ 2026-12-22 | |
| 2.6 | test | R3 | `tests/test_trams_tool.py` | TTOOL-AC2 | Add two cases to the parameters of `test_without_a_clearly_closest_stop_the_names_are_given`. Id `a place that is no stop`: `Olszanka` over `Olszanica` and `Olszyna` is offered `Olszanica`, `Olszyna`, in that order. Id `less than 0.1 ahead`: `Rondo Molynskie` over `Rondo Mogilskie` and `Rondo Młyńskie` is offered `Rondo Młyńskie`, `Rondo Mogilskie`, in that order. A comment on each case gives its likenesses (0.824 and 0.8; 0.966 and 0.867), and the first says that it is the name of a place. The test's body and its comment with `TTOOL-AC2`, `TTOOL-AC3` and `AC 3` stay | ✓ 2026-12-22 | TTOOL-B1, AGT-B31: a name with no clearly closest stop gets the stop names and no departure; the built tool does this, and the cases pin it |
| 2.4 | code | R2, R3, R6 | `src/homespeaker/trams/stops.py` | | `UnknownStopError.__init__` takes a third argument `likenesses: Sequence[float] = ()`, kept as a tuple attribute: the likeness of each name of `stop_names`, in the same order, empty when the names are those that contain the text. `find_stop` passes it from its `alike` values when no name contains the text. The names, their order and the message stay. No test constructs the error | ✓ 2026-12-22 | |
| 2.5 | code | R2, R3, R4, R5, R7 | `src/homespeaker/trams/tool.py` | | Add constants `CLOSEST_LIKENESS = 0.8`, `CLOSEST_LEAD = 0.1`, `FEWEST_LETTERS = 4`, `INSTRUCTION` = "No stop has the name asked for. These are the departures of the stop with the closest name. Name that stop in the answer. If it is clearly another place, say instead that no tram stop has the name asked for." and `NO_SUCH_STOP` = "No tram stop in the current timetable has this name or a similar one. The timetable holds only stops that trams serve now, so do not try another name." Add `_clearly_closest(error: UnknownStopError) -> str \| None`: `None` when `error.asked` has fewer than 4 characters for which `isalpha()` is true, when `error.likenesses` is empty, when the first is below 0.8, or when it is less than 0.1 above the second (0 when there is none), compared with a tolerance of `1e-9` for binary rounding; else `error.stop_names[0]`. In the tool, when `departures(stop, line)` raises `UnknownStopError` and there is a closest stop, call `departures(closest, line)` and add `name_asked_for` (the `stop` argument), `stop_used` and `instruction` to the result, beside `message` when no tram leaves; otherwise return `NO_SUCH_STOP` when there are no names, else the choice of names as today. `TimetableUnavailableError` of either call gives today's message. The log call stays after both paths. The docstring of the inner function, which the model gets as the tool's description, keeps its text and gains one paragraph: a result with `stop_used` is for another stop, as no stop has the name asked for, so the answer names the `stop_used` stop or, when the name asked for is clearly another place, says that no tram stop has it; and when a result says that no tram stop has the name or a similar one, the tool is not called with another name. No test pins the description's wording. A comment says why the thresholds are these (the task's try) | ✓ 2026-12-22 | |

### Phase 3: The speech-to-text hint

Goal: speech-to-text gets an example question that names no place, followed by every place name.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R8 | `tests/test_speech_to_text.py` | TURN-AC35, TURN-AC36, TURN-AC37, TURN-AC38 | Change the two expected hints of the old form (in `test_names_of_the_settings_are_hints_too` and `test_a_name_added_to_the_list_is_a_hint`) to `When is the next tram? Tram 8 leaves ...` with every name in order. Add cases: a list with one name; names from `more_names` with a list of comments only; `wierzbowa` in `more_names` and `Wierzbowa` in the list are both kept. Keep the test that no name gives no hint. Each test's comment holds its spec id and `AC 8`. The text `When is the next tram from Wawel?` of `test_every_listed_name_is_a_hint` is what the fake engine writes and stays | ✓ 2026-12-22 | |
| 3.2 | code | R8 | `src/homespeaker/voice/speech_to_text.py` | | `example_questions` returns `None` without names, else `When is the next tram? Tram 8 leaves ` followed by every name joined by `, ` and a full stop. Its docstring says that the question names no place because an unclear name was written as the name in it, and links the decision record `speech-to-text-hint-lists-place-names-after-the-question.adr.md`. The signature and the order and de-duplication in `make_transcriber` stay | ✓ 2026-12-22 | |
| 3.3 | docs | R1, R2, R4, R8 | `CHANGELOG.md` | | In `Unreleased`, under `Changed`: correct the line on speech-to-text so that it says the place names are listed after an example question; add one line each that a stalled live feed is asked for again after 0.4 seconds, that the agent's tram tool answers for the clearly closest stop and says which, that for a name like no stop it tells the model to try no other name, and that the hint's question names no place, so that an unclear name is less often heard as the first of the names | ✓ 2026-12-22 | |

## 3. Verification

- `uv run pytest`
- `make check`
- `git diff --exit-code c0c12f1 -- evals/golden.yaml`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_trams_live.py` | `uv run pytest` |
| AC 2 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 3 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 4 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 5 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 6 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 7 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 8 | `tests/test_speech_to_text.py` | `uv run pytest` |
| AC 9 | `tests/test_golden_cases.py` | `uv run pytest` |

## 4. Docs to update

- `CHANGELOG.md`: its `Unreleased` section says that speech-to-text gets the place names inside example questions, and says nothing of the other three changes
