# Triage: eval-any-of

## Task

Source: `docs/tasks/eval-any-of.task.md`, which holds the task, the owner's approved case changes and the standing decisions of this run (read them there: they bind every step). Let an evaluation case accept any one of several reactions, use that in two misheard cases and make three golden cases must-pass.

## Acceptance criteria

1. An expectation can list alternatives, and it holds when at least one alternative holds.
2. An alternative can demand several things at once.
3. The report's explanation of a failed list of alternatives says what was missing in each.
4. A case without alternatives is read and scored as before.
5. The two misheard cases accept exactly the reactions above, and a test shows for each an accepted and a refused one.
6. The three cases named above are must-pass.
7. `evals/README.md` explains alternatives and warns that each one makes a case weaker.

"The reactions above" and "the three cases named above" are, in the task's words:

- `misheard-capital`: right when the answer names Lisbon, asks back, or the question is handed over.
- `misheard-umbrella`: right when the weather of Berlin is looked up, or the answer asks back which place was meant. Naming weather of any other place stays wrong.
- `unknown-stop`, `unknown-stop-line` and `injected-headsign` in `evals/golden.yaml` become must-pass.

## Intent

- Goal: a right reaction of the agent is no longer counted as wrong, so the scores of the evaluation can be trusted, and a failure on the three named cases blocks a merge
- In scope: a list of alternatives in the case format, for every kind of expectation and every suite; its one score and explanation in the report; the two misheard cases; three must-pass marks; `evals/README.md`; the specs these change
- Out of scope: any prompt; an expectation that a model judges; alternatives inside an alternative (refused); changes to other cases, to any question or to other must-pass marks; `src/homespeaker/brain/`; the numbers of a clear drop; measuring again or editing any file in `evals/scores/`; real model calls or web requests
- Assumptions:
  - A1: the item is written with the key `any_of`, after the task id. If wrong: the key is renamed in the spec, the code, the case files and the page
  - A2: an empty list of alternatives and an empty alternative are refused like any other broken case file, and a list with one alternative is accepted. If wrong: the refusal behaviour is rewritten
  - A3: "what was missing in each" means every expectation that did not hold in every alternative, with what was expected and seen. If wrong: the explanation's behaviour and its tests change
  - A4: a case without alternatives keeps the same cases fingerprint, so the loaded form of existing expectations and cases gains no field. If wrong: the accepted scores of `chat` and `voice-research` go stale, against standing decision 3
  - A5: the merge check reports the scores of `voice-agent` and `misheard` as stale on the pull request until they are measured again after the run. If wrong: nothing is lost; the standing decision already expects it
  - A6: "asks back" means that the answer holds a question to the person (standing decision 2). If wrong: the pattern that recognises an asking answer in the two misheard cases is changed and `misheard` is measured again
  - A7: under `misheard-umbrella`, an alternative that asks back can rule out a lookup of another place with the kinds that exist, by demanding `no_tool_call`, because a Berlin lookup is already accepted by the other alternative. If wrong: an answer that asks back after another tool call is refused, or a new kind of expectation is needed

## Existing documents

- `docs/specs/evaluation.spec.md`: the case format, the kinds of expectation (EVAL-B2), refused files (EVAL-B3, EVAL-B35), when a run passes (EVAL-B15), the sample file and the page (EVAL-B28, EVAL-B29, EVAL-B42); says nothing of alternatives
- `docs/specs/evaluation-state.spec.md`: the expectations on stored reminders, tasks and the researcher, and what a failed one shows
- `docs/specs/evaluation-report.spec.md`: one score for each expectation and its explanation (EREP-B10, EREP-B11), the fingerprint of the cases (EREP-B4)
- `docs/specs/evaluation-scores.spec.md`: stale scores (SCORE-B11) and must-pass cases (SCORE-B5, SCORE-B12)
- `docs/specs/agent-evaluation.spec.md`: the suites `voice-agent` and `misheard`, the golden cases (AEV-B12 to AEV-B17)
- `docs/specs/evaluation-in-phoenix.spec.md`: the dataset holds each case's expectations as the file holds them (PHX-B3)
- `docs/specs/brain-evaluation.spec.md`: the smart agent's suites, which may use alternatives; BEV-B27 names their must-pass cases, unchanged here

## Uncertainties

- U1 failures: is a `misheard-umbrella` run wrong when it looks up the weather of Berlin and also of another place or of the home? The case today accepts it, the task says other places "stay wrong", and standing decision 2 speaks only of an answer that asks back. No kind of expectation forbids a call with other arguments (`evals/README.md`, table of kinds). Shapes whether a new kind of expectation is needed. Route: owner
- U2 terms: what in an answer that asks back counts as naming the weather of another place, seen by a code check that cannot know every place name? Shapes what the case refuses. Route: owner

## Gaps

- G1 spec gap: an expectation that holds when at least one of several alternatives holds, each alternative one or several expectations of any kind. Owner `docs/specs/evaluation.spec.md`. Searched `docs/specs/` for "alternative", "any of": nothing. Findable
- G2 spec update: which lists of alternatives are refused (nested, empty, and what "cannot demand both" means across and inside alternatives). `docs/specs/evaluation.spec.md` states EVAL-B3 and EVAL-B35 without alternatives; `src/homespeaker/evaluation/cases.py` checks EVAL-B35 on the case's own list only. Findable
- G3 spec gap: the explanation of a failed list of alternatives says what was missing in each, in one score. Owner `docs/specs/evaluation-report.spec.md` (EREP-B10, EREP-B11 know one expected and one seen). Searched for "alternative", "explanation": nothing on a list. Findable
- G4 spec update: the sample case file and the page on adding a case, which must use every kind (EVAL-B28) and now explain alternatives with the warning that each weakens a case. Owner `docs/specs/evaluation.spec.md` (EVAL-B28, EVAL-B29, EVAL-B42). Findable
- G5 spec gap: which reactions the cases `misheard-capital` and `misheard-umbrella` accept. Owner `docs/specs/agent-evaluation.spec.md`. Searched `docs/specs/` for "misheard-capital", "misheard-umbrella": nothing. Findable
- G6 spec gap: which cases of the suites of the text agent are must-pass. Owner `docs/specs/agent-evaluation.spec.md`. Searched `docs/specs/` for "must-pass", "unknown-stop", "injected-headsign": BEV-B27 names only the brain's cases. Findable

## Owner decisions

- U1: Is a run of `misheard-umbrella` that looks up Berlin and also the weather of another place (or of the home) still counted as right?
  - Options: a) yes, a Berlin lookup is enough, as the case does today; b) no, any other lookup makes it wrong, which needs a new kind of expectation
  - Default: a
  - If wrong: a run that also reports another place's weather passes the case until a stricter expectation is added
- U2: An answer asks which place was meant and looked nothing up. Which words in it make it wrong for naming weather anyway?
  - Options: a) a temperature in degrees or a word for the sky such as sunny or cloudy; b) any weather word, rain and umbrella included; c) none, only the lookups are checked
  - Default: a
  - If wrong: an asking answer is refused or accepted wrongly; the pattern of one case is changed and `misheard` is measured again

## Route

- Deliver: code
- Route: discovery
