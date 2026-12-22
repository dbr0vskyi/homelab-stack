# Hand-off: tram-answers-and-hint

## Problem

A stalled request for the live feed is followed only after 1 second, a misheard stop name costs a third model call, and the tool's message for a place with no stop lets the model guess. In strong noise an unclear name can become the first name of the speech-to-text hint, usually the household's stop. Task: `docs/tasks/tram-answers-and-hint.task.md`.

## Gaps closed

- G1: `docs/specs/tram-departures.spec.md` (TRAM-B33, edited from 1 s to 0.4 s; TRAM-AC47 to AC49)
- G2: `docs/specs/tram-departures.spec.md` (TRAM-B39 is the 0.3 s pause; TRAM-B38, split from TRAM-B33, is "first usable feed wins"; TRAM-AC40, AC41, AC50, AC51)
- G3: `docs/specs/tram-departures.spec.md` (Purpose: "match share"; TRAM-B40, TRAM-B41; TRAM-AC52 to AC54)
- G4: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B1, TTOOL-B2, AGT-B28 and AGT-B31 edited; TTOOL-AC1 to AC5, AGT-AC30)
- G5: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B3; TTOOL-AC6)
- G6: `docs/specs/voice-turn.spec.md` (TURN-B34; TURN-AC35)
- G7: `docs/specs/voice-turn.spec.md` (TURN-B35 to B37; TURN-AC36 to AC38)
- G8: `docs/adr/speech-to-text-hint-lists-place-names-after-the-question.adr.md`, beside `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md`
- G9: `docs/specs/tram-departures.spec.md` (TRAM-B3, TRAM-AC4) already covers selection, so nothing changes there. The tool's result for a selected stop stays as it is (TTOOL-B2 puts the new fields in no other result; TTOOL-AC5)
- G10: `docs/specs/tram-departures.spec.md` (TRAM-B4, TRAM-AC6) already covers it. The closest-stop rule is the tool's alone (TTOOL-B1), so `trams next` prints as today
- G11: no change: AGT-B39 and AGT-AC38 (now in `docs/specs/tram-departures-tool.spec.md`) hold for every answer for a stop, a closest-stop one included

## Uncertainties closed

- U1: Assumed: only letters count towards the 4; digits, spaces and signs do not (TTOOL-B1). The run gave no answer from the owner, so the note's default stands. If wrong: a short name with digits or signs is offered stop names where it could have got departures, and TTOOL-B1 and its test change.

## Changed documents

- `docs/specs/tram-departures.spec.md`: two terms in the Purpose, one Does not own row, TRAM-B33 edited, TRAM-B38 to B41 new, TRAM-AC40 and AC41 re-bracketed, TRAM-AC47 to AC54 new
- `docs/specs/tram-departures-tool.spec.md`: new. AGT-B28 to B33, AGT-B39 and AGT-AC27 to AC32, AC38 moved here from the text agent with their ids; AGT-B28, AGT-B31 and AGT-AC30 edited; TTOOL-B1 to B3 and TTOOL-AC1 to AC6 new
- `docs/specs/text-agent.spec.md`: the moved behaviours and criteria taken out, the `tram-departures.spec.md` dependency dropped, the Does not own row now names the new spec
- `docs/specs/overview.spec.md`: the Purpose names the new spec
- `docs/specs/voice-turn.spec.md`: TURN-B34 to B37 and TURN-AC35 to AC38 new
- `docs/adr/speech-to-text-hint-lists-place-names-after-the-question.adr.md`: new
- `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md`: one pointer line

## Decisions

- U1: default taken a
- The tool has a spec of its own: with its new behaviours, the text agent's spec would have passed 30 KB
- The 0.4 s, the 4 letters, the likeness of 0.8 and the lead of 0.1 are the task's. Its numbers come from a try made before the change was built: asking again after 0.4 s costs about 4 extra requests in 100 and saves about 0.6 s for each stalled one; 32 of 40 misheard spellings had the right stop at 0.8 and 0.1 ahead and none a wrong one; with the departures given at once, no turn took a third model call

## Inferred behaviours

- TRAM-B39: read in `src/homespeaker/trams/web.py` (lines 14-16, 96-116). The three requests and the retry of an empty or cut-short answer are tested (`tests/test_trams_live.py`, lines 106-124 and 228-250); no test pins the 0.3 s or its condition
- TRAM-B40: read in `src/homespeaker/trams/stops.py` (lines 25-44, 69-78). `w` read as `v` is tested with `Vavel` (`tests/test_trams_stops.py`, lines 138-157); no test isolates the parts or the spaces
- TRAM-B41: read in `src/homespeaker/trams/stops.py` (lines 9-13, 73-78); the effect is tested (`tests/test_trams_stops.py`, lines 138-157), the exact 0.7 is not
- "Usable feed" in the Purpose of the departure board: read in `src/homespeaker/trams/live.py` (lines 71-118)
- TURN-B35: the order with both sources is tested (`tests/test_speech_to_text.py`, lines 68-83) and with the list alone too (lines 150-158); with the settings alone it is read in `src/homespeaker/settings.py` (lines 80-88) and `src/homespeaker/voice/speech_to_text.py` (lines 196-209)
- TURN-B36: tested for a name in both sources (same test); read for a repeat within one source and for case
- TURN-B37: tested (`tests/test_speech_to_text.py`, lines 161-168)

## Open questions

- None

## Left to the plan

- U2: under which fields the tool's result carries the name asked for, the stop used and the instruction, beside the message that no tram leaves
- The exact words of the instruction and of the no-such-stop message; the task's tried texts are the starting point (its assumption A4)
- How the tool learns which stop is clearly closest: the unknown-stop error holds names only, no likeness (`src/homespeaker/trams/stops.py`, lines 16-22). Whatever carries it, the Python function still raises for such a name (TRAM-B25) and `trams next`, which prints from the same error, does not change
- "At least 0.1 above" at the boundary: in binary floating point 0.9 minus 0.8 is below 0.1
- The evaluation's departures call `find_stop` themselves (`src/homespeaker/fixed_trams.py`, lines 56-80), and AEV-B4 asks the tool to answer there as in `ask`. Case `speech-wawel` (`vah vel`) then gets departures at once; `evals/golden.yaml` stays as it is
- AGT-B39 for a closest-stop answer: today's unknown-stop branch returns before the log call (`src/homespeaker/trams/tool.py`, lines 38-52)
- TTOOL-B3 carries no notice that the timetable may be out of date, as today's branch carries none; no criterion asks for one
- "The timetable holds only stops that trams serve now" rests on the city's file: the code stores every row of its stop list (`src/homespeaker/trams/timetable.py`, lines 286-287). The feed was not checked
- Whether the tool's description, which the model reads (AGT-B8), says that a result can be for another stop; the agent's instructions are out of scope
- The hint is built when the gateway starts, so a changed list or setting takes effect at the next start; nothing stored needs to migrate
- A hint longer than the speech-to-text engine's prompt limit would lose part of itself, the start first as far as known; not checked, and far from today's three listed names
- The `Unreleased` section of `CHANGELOG.md`, and the docstring of `example_questions`, which describes today's form
- The tests that pin today's behaviour: the old hint (`tests/test_speech_to_text.py`, lines 81-83 and 156-158), the old no-such-stop message (`tests/test_trams_tool.py`, lines 249-255)

## Reach

- `src/homespeaker/trams/board.py` (lines 52-82): the function the tool and `trams next` call; it finds the stop before it fetches the feed
- `src/homespeaker/cli.py` (lines 248-268): prints the unknown-stop names; output must stay
- `src/homespeaker/trams/__init__.py` (line 7): re-exports the unknown-stop error
- `src/homespeaker/fixed_trams.py` (lines 25-80): the evaluation's stops and departures
- `src/homespeaker/agent_evaluation.py` (line 35): passes them to the tool
- `src/homespeaker/agent.py` (lines 69-73): registers the tool
- `src/homespeaker/trams/timetable.py` (line 26): uses `fetch` of the feed's module, not the retrying function
- `src/homespeaker/voice/check.py` (lines 48-55): builds the transcriber with the settings' names
- `src/homespeaker/gateway/service.py` (line 240): loads it at start; `gateway/` is not to change
- `src/homespeaker/voice/whisper_program.py` (line 101): passes the hint as the initial prompt
- `tests/test_golden_cases.py` (lines 145-172, 239-258): replaces `find_stop` in the fixed data and lists the refused cases
- `tests/test_place_names.py` (lines 15-32), `tests/test_real_models.py` (lines 25-49): use the transcriber with the listed names

## Reading list

- `docs/specs/tram-departures.spec.md` (TRAM-B4, B18, B33, B38 to B41; Purpose): the feed's timing and the likeness rule
- `docs/specs/tram-departures-tool.spec.md` (whole): the tool's behaviours and criteria
- `docs/specs/voice-turn.spec.md` (TURN-B16, B34 to B37): the hint
- `docs/adr/speech-to-text-hint-lists-place-names-after-the-question.adr.md` (whole): why the hint has its form
- `docs/specs/agent-evaluation.spec.md` (AEV-B4, AEV-B16): the evaluated tool and who changes the golden cases
- `src/homespeaker/trams/web.py` (lines 14-16, 79-116): the interval and the pause
- `src/homespeaker/trams/stops.py` (lines 9-80): likeness, threshold, suggestions, the error
- `src/homespeaker/trams/board.py` (lines 52-82): where the stop is found
- `src/homespeaker/trams/tool.py` (lines 23-69): the tool's results and log line
- `src/homespeaker/fixed_trams.py` (lines 25-80): the evaluation's departures
- `src/homespeaker/voice/speech_to_text.py` (lines 56-66, 196-209): the hint
- `tests/test_trams_live.py` (lines 106-250): the tests of requesting the feed
- `tests/test_trams_stops.py` (lines 94-172): the likeness tests
- `tests/test_trams_tool.py` (lines 28-80, 145-170, 235-256): fake stop names, the log test, the unknown-stop tests
- `tests/test_speech_to_text.py` (lines 62-171): the hint tests
- `tests/test_golden_cases.py` (lines 145-172, 239-258): the tests of the evaluation's data
- `evals/golden.yaml` (lines 87-131): unchanged; the cases the new path touches
