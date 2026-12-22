# Code report: tram-answers-and-hint

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_trams_live.py::test_a_stalled_request_is_followed_after_0_4_seconds` |
| AC 2 | done | `tests/test_trams_tool.py::test_a_misheard_name_gets_the_departures_of_the_closest_stop` |
| AC 3 | done | `tests/test_trams_tool.py::test_a_name_that_selects_no_stop_gives_the_names_of_trams_next` |
| AC 4 | done | `tests/test_trams_tool.py::test_a_name_like_no_stop_is_said_in_words` |
| AC 5 | done | `tests/test_trams_tool.py::test_a_stop_that_the_name_selects_is_not_said_to_be_taken` |
| AC 6 | done | `tests/test_trams_tool.py::test_trams_next_takes_no_closest_stop` |
| AC 7 | done | `tests/test_trams_tool.py::test_a_closest_stop_with_no_tram_is_named_and_logged_without_names` |
| AC 8 | done | `tests/test_speech_to_text.py::test_voice_check_hints_the_listed_names_and_speaks_english` |
| AC 9 | done | No test through a public entry point can show that `evals/golden.yaml` is unchanged since the base commit, so the plan's `git diff` command shows it. |

## Verification

The phases ran only the test files of their rows. The commands of the plan are run once, after this report, through the preview.

- Phase 1, `uv run pytest tests/test_trams_live.py -q`: 3 failed before the change (the next request came after 1 second), 45 passed after it
- Phase 2, `uv run pytest tests/test_trams_stops.py tests/test_trams_tool.py tests/test_golden_cases.py -q`: 7 failed before the change (no closest-stop answer, the old message), 66 passed after it. The new tests of `tests/test_trams_stops.py` passed before it, as the plan marks them a guard
- Phase 3, `uv run pytest tests/test_speech_to_text.py -q`: 5 failed before the change (the old form of the hint), 28 passed after it
- After the last test edits (see Deviations), `uv run pytest tests/test_trams_live.py tests/test_speech_to_text.py tests/test_trams_tool.py -q`: 102 passed
- `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy`: no findings
- After the change to the tool's description, `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py -q`: 40 passed
- Rows 2.5 and 2.6, `uv run pytest tests/test_trams_stops.py tests/test_trams_tool.py tests/test_golden_cases.py -q`: 68 passed
- Row 2.6 is a guard, so its two cases pass with the built tool. To see that they can fail, the required lead was set to 0.02 for one run of `uv run pytest tests/test_trams_tool.py -q -k without_a_clearly_closest` (the 2 new cases failed, 5 passed) and then set back to 0.1
- `uv run pytest`, `make check` and `git diff --exit-code c0c12f1 -- evals/golden.yaml`: not run before this report

## Review finding

The review's blocking finding was that only a field of the tool result told the model that departures were for another stop, while the instructions tell the model not to obey text a tool returns. The description of the tool in `src/homespeaker/trams/tool.py` now says what to do with `stop_used` and with a name that no stop has or is similar to (row 2.5). The description is part of the tool's definition (AGT-B8). `instructions.md` is unchanged, as the task puts it out of scope. No test searches the wording and no real model was called, so whether the answers name the stop used is still for the operator to measure.

## Specs read outside the plan

`docs/specs/` was searched for what the changed source files give to someone outside. No behaviour found there is made false.

- `docs/specs/settings.spec.md` (the default of `SPEAKER_PLACE_NAMES`)
- `docs/specs/text-agent.spec.md` (AGT-B42 and what it leaves to the tool's spec)
- `docs/specs/overview.spec.md`, `docs/specs/evaluation.spec.md`, `docs/specs/voice-gateway.spec.md`, `docs/specs/conversation-memory.spec.md`: searched, with no behaviour about the changed results, timing or hint

## Deviations

- Row 1.1: the test of TRAM-AC47 asks through `next_departures`, not `fetch_live`, so that AC 1 has a test that starts where a caller does. The helper that notes the times records requests for the live feed only, as that call also downloads the timetable
- Row 3.1: the existing `voice-check` test now sets `SPEAKER_PLACE_NAMES`, compares the whole hint and carries `AC 8`, for the same reason
- Row 2.2: the existing test of `dworzec glowny` and `lagiewnicki` gained one assertion, that the result holds no departures (AC 3)
