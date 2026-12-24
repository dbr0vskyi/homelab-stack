# Hand-off: answer-judge

## Problem

Code checks cannot tell whether an answer is helpful, keeps to what was looked up or sounds right. A second model is to score the runs of a saved report on these three, and `homespeaker judge-check` is to measure how far it agrees with the owner before anybody relies on it.

## Gaps closed

- G1: `docs/specs/model-judge.spec.md` (JUDGE-B1 to JUDGE-B33)
- G2: `docs/specs/judge-check.spec.md` (JCHK-B1 to JCHK-B34)
- G3: `docs/specs/settings.spec.md` (CFG-B2)
- G4: `docs/specs/prompts.spec.md` (PRM-B2)
- G5: `docs/specs/question-journal.spec.md` (JRN-B10, JRN-AC11): the rule already asked a price for every default model; its scenario and criterion now cover each of them
- G6: `docs/specs/evaluation-report.spec.md` (EREP-B22, EREP-AC21)
- G7: no document. The three bad answers are made-up cases (JCHK-B25) that `judge-check` judges (JCHK-B26), so no test calls a real model and DEV-B7 and DEV-B9 stand
- G8: `docs/specs/evaluation-report.spec.md` (EREP-B21, the write over an existing file); the safe write of the judge is JUDGE-B32 in `docs/specs/model-judge.spec.md`
- G9: `docs/research/claude-opus-5-6-judge-calls.rsrch.md`
- G10: `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md`

## Uncertainties closed

- U1: Assumed: an answer is spoken where the report's `prompts` names `voice-agent`, as every report of `homespeaker eval` does (AEV-B29, AGT-B6), and is otherwise not known (JUDGE-B31, JUDGE-B4); a rated answer and a made-up case state it. If wrong: answers of another function are judged without knowing how they reach the person.
- U2: Assumed: a run has an answer when `answer` holds more than white space, so a handed-over run (AEV-B21) and a run that raised (EREP-B13) get no score (JUDGE-B27); what a report lacks is given as not known (JUDGE-B4, EREP-B15). If wrong: empty answers need scores, or older reports need another rule.
- U3: Assumed: the model decides. The call about `grounded` holds each tool call's name, arguments and result, a result not known marked as such, and the instructions say when to give `unknown`; the other two calls get nothing of them (JUDGE-B5, JUDGE-B18). If wrong: code must decide, which needs a rule tying the words of an answer to a call.
- U4: Assumed: default a. Only a run with a verdict for every answer it asked about is stored (JCHK-B12); it is stored for each quality under the judge's model and that quality's prompt version, and is shown, not judged anew, whatever option is given and also after a rating changed (JCHK-B13, JCHK-B28). If wrong: kept-aside answers are judged more than once for a version, or a changed rating is not measured until the stored result is removed.
- U5: Assumed: the judge adds no journal entry and sends no trace (JUDGE-B24, JUDGE-B25). No cost limit and no question before the calls: the command prints the model and the number of calls, then their cost, which is "not known" without a held price (JUDGE-B22, JUDGE-B23). If wrong: the spending alerts miss the judge's cost, or a large run is not stopped.
- U6: Assumed: the three bad answers must fail `helpful` (JCHK-B25); a made-up case expects `pass`, `fail` or `unknown`, at least one `grounded` case `unknown` (JCHK-B24); a run on the tuning part judges the made-up cases and one on the part kept aside does not (JCHK-B26). If wrong: cases expect the wrong quality, or are paid for on the wrong runs.
- U7: Assumed: default a. `evals/private/ratings.yaml` holds for each answer `helpful` and `tone`, each `accept`, `reject` or `unsure` with a reason (JCHK-B15), and an answer to be judged without an entry is refused (JCHK-B19). If wrong: ratings are rewritten, or ratings that are not complete cannot be measured.

## Changed documents

- `docs/specs/model-judge.spec.md`: new
- `docs/specs/judge-check.spec.md`: new
- `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md`: new
- `docs/research/claude-opus-5-6-judge-calls.rsrch.md`: new
- `docs/specs/settings.spec.md`: CFG-B2 and its first scenario
- `docs/specs/prompts.spec.md`: Purpose, Does not own, PRM-B2, a scenario of PRM-B3, PRM-AC1, AC2, AC3, AC5, AC7 and AC19
- `docs/specs/question-journal.spec.md`: a scenario of JRN-B10, JRN-AC11
- `docs/specs/evaluation-report.spec.md`: Does not own, EREP-B21, EREP-B22, EREP-AC20, EREP-AC21
- `docs/specs/overview.spec.md`: the Purpose names the two new specs

## Decisions

- U4: default taken a
- U7: default taken a
- The judge asks the model with calls of our own, not Phoenix's evaluators or `arize-phoenix-evals` (`docs/adr/judge-asks-the-model-with-our-own-calls.adr.md`)
- `unknown` and `error` are in no share, since criterion 10 counts them separately (JCHK-B8)
- The three bad answers are made-up cases, not a test against the real model (criterion 13 allows either)
- A missing or broken ratings file refuses the whole command, the made-up cases included (JCHK-B16, JCHK-B17)

## Inferred behaviours

- JUDGE-B2, B3, B7, B8, B12, B13, B14, B15, B16, B17, B19, B20, B21, B22, B23, B24, JCHK-B1, B14, B32, the three names of PRM-B2 and the judge's default in CFG-B2: stated by the task outside its acceptance criteria
- EREP-B21: tested in `tests/test_eval_report.py` (lines 489-516); read in `src/homespeaker/evaluation/report.py` (lines 279-286)
- JUDGE-B9: read in `src/homespeaker/unanswered/check.py` (lines 48-97), one try
- JUDGE-B25: JRN-B4 and CEV-B5, commands that measure leave no journal entry (U5)
- JUDGE-B31: AEV-B29 and AGT-B6 (U1)
- JCHK-B19: the ratings are complete before they are measured (U7)
- JCHK-B21: the shape of a case, after `src/homespeaker/unanswered/evaluation.py` (lines 26-100), whose cases the task names as the pattern
- JCHK-B24, JCHK-B26: U6
- JCHK-B9: that the judge is not asked about an `unsure` answer, since its verdict would be left out
- JCHK-B30: which of two verdicts counts, so that the shares do not depend on the option

## Open questions

- None

## Left to the plan

- U8: what the commands do with an unreadable report, a missing key or a stop halfway (whether finished verdicts are kept), the exit codes of `judge-check`, the option names, and whether rewriting an older report may add empty fields (JUDGE-B29 asks that every part reads as before)
- `homespeaker eval` removes a suite's saved report before it runs (`src/homespeaker/cli.py`, lines 208-215), its judge scores included: whether `evals/README.md` says to keep a judged report under its own name
- `homespeaker eval` writes its reports with the same in-place write, so a stop while it writes can damage the report it just made: outside this task, a candidate issue
- A judge prompt that cannot be read: PRM-B9 covers a run; how the two commands fail before the first call
- Two commands at once on one report or one stored result
- A report with no answered run, a part with no rated answer, and a share of no answers
- No limit on the size of an answer or a tool result that is sent
- The client's limits: `make_client` allows 15 seconds of silence and one retry, while JUDGE-B9 asks for none; `max_tokens` has to hold the thinking (research F5); the effort setting
- A file left beside the report after a write that failed (precedent: `src/homespeaker/outbox.py`, lines 45-57; `src/homespeaker/unanswered/store.py`, lines 145-156)
- Where the stored kept-aside result lies, and that removing it has the part judged anew
- `.env.example` and the setup guide have no line for `SPEAKER_JUDGE_MODEL`; no criterion asks for one
- `evals/README.md` says plainly what is not measured yet (standing decision of the run)
- Made-up cases and rated answers are English only, nothing real stands in any file, commit or test, and tests use invented ratings marked as such (task and standing decisions)
- Standing decisions: changes in `src/homespeaker/cli.py` and `evals/README.md` stay small, no real model call, `main` is not merged; the task leaves `evaluation/{cases,report,runner,checks,interface}.py` unchanged
- A held price for `claude-opus-5-6` adds it to the researcher's cases of BLIM-AC9 and BLIM-AC21 (`tests/test_brain_limits.py`, lines 628 and 1200) and lets the brain take it; those cases were not run. `Price` sets cache prices to 0 by default, so all five are stated
- `tests/test_prompts_sent.py` (lines 25-33) lists seven prompts and `tests/test_costs.py` (lines 127-137) three settings: PRM-AC3, PRM-AC7 and JRN-AC11 now cover the judge's too

## Reach

- `src/homespeaker/evaluation/report.py` (lines 56-129, 279-286): the judge reads and writes reports through these models, which the task leaves unchanged
- `src/homespeaker/evaluation/scores.py` (lines 230-265): `eval-accept` reads a suite's saved report, which the judge may have rewritten
- `src/homespeaker/agent.py` (lines 81-91): `make_client`, with the limits of a turn that someone waits for
- `src/homespeaker/unanswered/check.py` (lines 48-97): the model call of the same kind, which the judge follows
- `src/homespeaker/costs.py` (lines 21-45): adds up calls at `PRICES`, which the printed cost can use
- `src/homespeaker/brain/limits.py` (lines 303-306): looks up the brain's prices in `PRICES`
- `src/homespeaker/brain/service.py` (lines 348-350): refuses a model that has no price in `PRICES`
- `src/homespeaker/telegram/bot.py` (line 311): warns for a model with no price in `PRICES`

## Reading list

- `docs/specs/model-judge.spec.md` (JUDGE-B1 to B33): the judge that the plan builds
- `docs/specs/judge-check.spec.md` (JCHK-B1 to B34): the check that the plan builds
- `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md` (Decision, Risks): how the model is asked
- `docs/research/claude-opus-5-6-judge-calls.rsrch.md` (F1 to F8): prices, thinking, stop reasons, the reply's shape
- `docs/research/checking-a-model-judge.rsrch.md` (F1 to F9): the reasons that the README explains, with their sources
- `docs/specs/settings.spec.md` (CFG-B2): the new default
- `docs/specs/prompts.spec.md` (PRM-B2, PRM-AC2): the three prompts and their setting
- `docs/specs/question-journal.spec.md` (JRN-B9, JRN-B10): the held prices and how calls are added up
- `docs/specs/evaluation-report.spec.md` (EREP-B12, B17, B18): what scores of others leave unchanged
- `src/homespeaker/evaluation/report.py` (lines 36-129, 279-286): prices, report models, read and write
- `src/homespeaker/unanswered/check.py` (lines 24-97): the call with a fixed shape and its stop reasons
- `src/homespeaker/unanswered/evaluation.py` (lines 26-118): the strict loader of made-up cases
- `src/homespeaker/agent.py` (lines 41-46, 81-91): the client and its limits
- `src/homespeaker/cli.py` (lines 57-86, 128-245, 348-366, 588-699): the commands and the parser
- `src/homespeaker/prompts.py` (lines 24-50, 94-103): the registry of prompts and the model settings
- `src/homespeaker/settings.py` (lines 176-183): where the model settings stand
- `src/homespeaker/agent_evaluation.py` (lines 43-54): the held prices
- `evals/rated-answers.yaml` (lines 1-20): the fields and parts of the rated answers
- `evals/case-checks.yaml` (lines 1-30): the pattern of made-up cases with a known verdict
- `evals/README.md` (lines 139-147, 273-283): where the explanation and the advice on reports go
- `docs/prompts-guide.md` (lines 85-91): the steps to add a prompt
- `tests/test_eval_report.py` (lines 700-712): the test that git ignores a file
- `tests/test_prompts_sent.py` (lines 25-53): the test of what a model is sent of each prompt
- `tests/test_settings.py` (lines 83-108): the test of the defaults
- `tests/test_costs.py` (lines 127-137): the test that each default model has a price
- `.gitignore` (lines 84-87): `private/` and `evals/reports/` are ignored already
