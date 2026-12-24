# Hand-off: eval-any-of

## Problem

A case can only demand all of its expectations, so a right reaction among several is counted as wrong. The case format gets a list of alternatives, `any_of`, and an expectation on every call of a tool, `every_call`; the two misheard cases use alternatives and three golden cases become must-pass.

## Gaps closed

- G1: `docs/specs/evaluation.spec.md` (EVAL-B2 lists `any_of`, EVAL-B47 says when it holds, EVAL-B48; EVAL-AC49, EVAL-AC50)
- G2: `docs/specs/evaluation.spec.md` (EVAL-B35 covers alternatives, EVAL-B47 refuses an empty list and an empty alternative, EVAL-B48 refuses nesting; EVAL-AC36, EVAL-AC50)
- G3: `docs/specs/evaluation-report.spec.md` (EREP-B10, EREP-B20; EREP-AC10, EREP-AC19)
- G4: `docs/specs/evaluation.spec.md` (EVAL-B28 covers the sample file as it stands, since the new kinds are listed by EVAL-B2; EVAL-B49 and EVAL-AC51 for the page)
- G5: `docs/specs/agent-cases.spec.md` (ACASE-B1, ACASE-B2, ACASE-B4, ACASE-B5; ACASE-AC1, ACASE-AC2, ACASE-AC4, ACASE-AC5), and `docs/specs/evaluation.spec.md` (EVAL-B50, EVAL-AC52) for the expectation that ACASE-B4 needs
- G6: `docs/specs/agent-cases.spec.md` (ACASE-B3; ACASE-AC3)

## Uncertainties closed

- U1: Assumed: the default a, for an answer that asks nothing back: a weather call for Berlin is enough, whatever else was looked up or said (ACASE-B2). An answer that asks back is not open: standing decision 2 makes it wrong when another place's weather was looked up, so Berlin plus another place or the home, followed by a question, is wrong (ACASE-B4). If wrong: a run that also looks up another place and asks nothing passes until the first alternative of the case demands `every_call` too, and `misheard` is measured again.
- U2: Assumed: the default a. An asking answer after no weather call is wrong when it holds a temperature in degrees or a word for the sky; ACASE-B5 closes the list so that it can be checked. Words of rain are not in it, so such an answer that names rain elsewhere passes. If wrong: the list and the pattern of one case are changed and `misheard` is measured again.

## Changed documents

- `docs/specs/evaluation.spec.md`: `any_of` and `every_call` added to EVAL-B2; EVAL-B35 and EVAL-AC36 edited; EVAL-B47 to EVAL-B50 and EVAL-AC49 to EVAL-AC52 new
- `docs/specs/evaluation-report.spec.md`: EREP-B10 and EREP-AC10 edited; EREP-B20 and EREP-AC19 new
- `docs/specs/agent-cases.spec.md`: new; AEV-B28 and AEV-B12 to AEV-B17 with their criteria, moved unchanged from the agent evaluation, plus ACASE-B1 to ACASE-B5
- `docs/specs/agent-evaluation.spec.md`: the moved behaviours and criteria removed, one `Does not own` row added, and the Purpose leaves the rule on who changes golden cases to AEV-B16; with the new case rules it would have gone over the budget of 30 KB
- `docs/specs/overview.spec.md`: the Purpose names the new spec
- `docs/specs/brain-evaluation.spec.md`, `docs/specs/case-check-evaluation.spec.md`, `docs/specs/evaluation-scores.spec.md`: `Does not own` rows name the new spec for the rules that moved there

## Decisions

- U1: default taken a
- U2: default taken a
- The key is `any_of` (triage A1). Each alternative is always a list of expectations, also a list of one: it reads like `expect` itself and there is one form to learn.
- `every_call` is a kind of its own (EVAL-B50). No existing kind can forbid a call with other arguments, and a new field on `tool_call` would change the fingerprint of every case that has one (standing decision 3).
- Triage A7 does not hold. An alternative with `no_tool_call` would refuse a question back after any tool, and the Berlin alternative would still accept Berlin plus another place followed by a question, against standing decision 2.
- Standing decision 2 also speaks of another place's weather being named. Words are checked only after no weather call (ACASE-B5): after a call for Berlin a weather word may mean Berlin's weather, and refusing it would refuse a right answer (criterion 5). An asking answer that looked up Berlin alone and makes up another place's weather therefore passes; only a model that judges could tell, which the task leaves out.
- `any_of` and `every_call` stand before the kinds on stored state in EVAL-B2's list, so that "the last seven kinds" of its scenario stays true.
- "A case cannot demand both" is judged on what must hold together: the case's own expectations with those of one alternative. Opposite values in two different alternatives are accepted.
- The agent evaluation spec is split by capability: the command stays, the cases move.

## Inferred behaviours

- EVAL-B50: no criterion names it; ACASE-B4 needs it (standing decision 2). Read in `src/homespeaker/evaluation/checks.py` (lines 262-274): `tool_call` holds when any call matches and `no_tool_call` only when none was made. That it needs an argument is chosen here, as without one it would hold for every run
- EVAL-B35 (the rule for alternatives): no criterion asks for it; it carries the rule that the code has (`src/homespeaker/evaluation/cases.py`, lines 259-266) to the new place where an expectation can stand
- EVAL-B47 (an empty list and an empty alternative are refused, a list of one is accepted): triage A2; `expect` already needs one item (`src/homespeaker/evaluation/cases.py`, line 253)
- EREP-B20 (alternatives are told apart by their number from 1): chosen here, so that "what was missing in each" can be read and tested

## Open questions

- None

## Left to the plan

- The triage note has no `Detail` row
- How the cases are written. One way for `misheard-umbrella` is three alternatives: the Berlin `tool_call` with `not_contains: "?"`; the Berlin `tool_call` with the Berlin `every_call`; and `contains: "?"` with the Berlin `every_call` and one `not_matches` for the words of ACASE-B5. It relies on `every_call` holding when the tool was not called
- `every_call` compares arguments as `tool_call` does, and a failed one can show the run's calls as `tool_call` does
- `evals/sample.yaml` must use `every_call` as well as `any_of` (EVAL-B28)
- The page's table of kinds (`evals/README.md`, lines 92-109) needs a row for `every_call`; no behaviour asks for it
- The text of a failed list's reason and explanation: how numbers, expected and seen are written into the two strings of `Failure`
- The cases fingerprint of a case without the new kinds stays as it is (standing decision 3): add no field to `Case` or to an existing expectation model
- A bad item inside an alternative is refused with a message that names the case and field without pydantic's tag parts: `_without_tag` removes only the first level
- Two lists of alternatives in one case, each of one alternative, with opposite `handed_over`: not refused by EVAL-B35, and the case can never pass
- Other pairs that can never hold, such as `handed_over: true` with `no_tool_call: true`, are not refused inside an alternative either
- The page's sentence on demanding both hand-over values (`evals/README.md`, line 122) says nothing of alternatives, which EVAL-B35 covers
- An asking answer without a `?` does not count as asking (triage A6)
- Test helpers that read `case.expect` as a flat list do not see what is inside alternatives (`tests/test_golden_cases.py`, lines 121-135 and 182-190)
- A test takes any row of the form backtick-word-backtick in the first table column of the section "Add a case" for a case field (`tests/test_eval_sample.py`, lines 158-165): write the rows of the new kinds as the other rows of the kinds table are written
- The headers of `evals/golden.yaml` (line 1) and `evals/misheard.yaml` (line 2) and the docstring of `tests/test_golden_cases.py` name the agent evaluation spec for rules that are now in `docs/specs/agent-cases.spec.md`
- The merge check reads the must-pass mark from the score file, so the three marks count there once a new score of `voice-agent` is accepted; this run changes no file in `evals/scores/`

## Reach

- `src/homespeaker/evaluation_in_phoenix.py` (lines 214-222): dumps every item of `expect` into the Phoenix dataset (PHX-B3), so a nested list passes through it
- `src/homespeaker/evaluation/fingerprints.py` (lines 20-23): the cases fingerprint dumps every field of every case
- `src/homespeaker/evaluation/merge_check.py` (lines 60-70 and 133-137): compares that fingerprint with the score files and reads the must-pass marks
- `src/homespeaker/evaluation/scores.py` (lines 200-207 and 252-255): copies `must_pass` into a score and refuses a failed must-pass case

## Reading list

- `docs/specs/evaluation.spec.md` (EVAL-B2, EVAL-B35, EVAL-B47 to EVAL-B50, EVAL-AC36, EVAL-AC49 to EVAL-AC52): the format, its refusals and the page
- `docs/specs/evaluation-report.spec.md` (EREP-B10, EREP-B20, EREP-AC10, EREP-AC19): the score and its explanation
- `docs/specs/agent-cases.spec.md` (ACASE-B1 to ACASE-B5, ACASE-AC1 to ACASE-AC5): the two cases and the must-pass marks
- `src/homespeaker/evaluation/cases.py` (lines 29-45, 57-116, 187-219, 253-282, 385-390, 446-451): the kinds, the models, the tagged union, `Case.expect`, the hand-over validator and the error paths
- `src/homespeaker/evaluation/checks.py` (lines 110-125, 262-294): how one call is matched and calls are described, and `check`, one expectation against one run
- `src/homespeaker/evaluation/runner.py` (lines 34-45, 97-119): one `Failure` and one score for each item of `expect`
- `src/homespeaker/evaluation/report.py` (lines 25-29, 323-346): `Failure` and the text report
- `src/homespeaker/evaluation/interface.py` (lines 74-82): `AgentResult`, which a test of a case builds
- `evals/misheard.yaml` (lines 62-65, 75-79): the two cases as they are
- `evals/golden.yaml` (lines 112-133, 219-228): the three cases that get `must_pass`
- `evals/sample.yaml` (lines 1-68): must hold the new kinds (EVAL-B28)
- `evals/README.md` (lines 35-126): "Add a case" with its field table, kinds table and notes
- `tests/test_eval_cases.py` (lines 64-104, 282-287): one item of each kind, with their count in the test's name, and the refusal of both values, whose message the test expects to hold `both true and false`
- `tests/test_eval_sample.py` (lines 49-70, 158-193): the kinds the sample uses and what the page is checked for
- `tests/test_golden_cases.py` (lines 121-135): `_passes`, how a case is checked against a made-up run
- `tests/test_eval_report.py` (lines 274-296): the pinned form of a score's explanation
