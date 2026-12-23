# Hand-off: eval-scores

## Problem

`src/homespeaker/evaluation/` measures one case file and compares two reports on the machine that ran them, so nothing stops a pull request that makes a measured prompt worse. The task adds suites, one report shape that a judge can read, committed score files and a merge check that needs no key.

## Gaps closed

- G1: `docs/specs/evaluation.spec.md` (EVAL-B37, EVAL-B38)
- G3: `docs/specs/agent-evaluation.spec.md` (AEV-B1, AEV-B22, AEV-B24 to AEV-B28)
- G4: `docs/specs/evaluation-report.spec.md` (EREP-B1 to EREP-B13; EVAL-B19, B20, B23, B31, B32 keep today's fields), `docs/specs/agent-evaluation.spec.md` (AEV-B8, AEV-B29 to AEV-B32), `docs/specs/evaluation.spec.md` (EVAL-B13)
- G5: `docs/specs/evaluation-report.spec.md` (EREP-B15, EVAL-B32)
- G6: `docs/specs/evaluation.spec.md` (EVAL-B40, EVAL-B41), `docs/specs/evaluation-report.spec.md` (EREP-B14), `docs/specs/agent-evaluation.spec.md` (AEV-B34 to AEV-B36), `docs/specs/evaluation-scores.spec.md` (SCORE-B6)
- G7: `docs/specs/evaluation.spec.md` (EVAL-B14, EVAL-B39; EVAL-B16 stays the meaning of "passed"), `docs/specs/agent-evaluation.spec.md` (AEV-B33; AEV-B10 is kept, so `eval` still exits 0 only when every run passed). The printed report is unchanged but for saying that it stopped
- G8: `docs/specs/evaluation-scores.spec.md` (SCORE-B1 to SCORE-B8)
- G9: `docs/specs/evaluation-scores.spec.md` (SCORE-B9 to SCORE-B22), `docs/adr/merge-check-runs-no-model.adr.md`, `docs/adr/only-clear-drops-block-a-merge.adr.md`
- G10: `docs/specs/dev-checks.spec.md` (DEV-B12)
- G11: `docs/specs/evaluation.spec.md` (EVAL-B42), `docs/specs/evaluation-scores.spec.md` (SCORE-B23, SCORE-B24), `docs/specs/agent-evaluation.spec.md` (AEV-B25); sources in `docs/research/eval-practices-and-score-fields.rsrch.md`
- G12: `docs/specs/text-agent.spec.md` (AGT-B14, AGT-AC14) already states it, so no document changes
- G13: `docs/specs/agent-evaluation.spec.md` (AEV-B37)
- G14: `docs/specs/evaluation-report.spec.md` (EREP-B16)

## Uncertainties closed

- U1: Owner: mark no case of `evals/golden.yaml` or `evals/misheard.yaml` as must-pass in this run; tests prove criteria 14 and 20 with made-up suites
- U2: Owner: a suite with no score file is listed and passes while the base branch has none, and fails when the base branch has one (SCORE-B19)
- U3: Owner: `eval` refuses a model without a held price before the first run, with a message, unless an option says to go on without a limit (AEV-B35, AEV-B36)
- U4: Owner: `covers` is one text (EVAL-B38)
- U7: Assumed: today one file takes every report (`src/homespeaker/agent_evaluation.py:27`, `src/homespeaker/cli.py:192`). Each suite keeps its latest report apart from the others (AEV-B38), `latest.json` stays for AEV-B7 and `--compare`, and the plan names the paths. If wrong: only what the accept command reads moves
- U8: Assumed: a run that raised counts as failed (EVAL-B17; `src/homespeaker/evaluation/runner.py:18-20`), so it lowers a score and fails a must-pass case, and it adds nothing to the cost limit, as it states no tokens (`src/homespeaker/evaluation/report.py:109-117`). A report with such runs can be accepted unless a must-pass case failed. If wrong: an outage lowers an accepted score until the suite is evaluated again, and runs that fail after billed calls spend past the limit
- U9: Assumed: a score is taken for what was measured. Accept copies the fingerprints and models from the report (SCORE-B2) and refuses no report for being older than an edit; the check compares them with what an evaluation made now with default settings would record (SCORE-B11), so a stale report, or one of another model, gives a score that fails. If wrong: accept has to refuse such a report at once, a rule added to SCORE-B1
- U11: Assumed: `eval` takes the accepted shares from the score file in the repository it runs in (AEV-B33). A clear drop is judged against the base branch's score by the check and by accept alike (SCORE-B7, SCORE-B15; criteria 15 and 19), so a second acceptance on a branch hides nothing. Every run that a score holds counts, first and further ones. A case is matched by its id even when its question or expectations changed, as reports are (`src/homespeaker/evaluation/report.py:218-229`). If wrong: the baseline of the further runs or of accept changes, and a rewritten case would be listed as one side's only
- U13: Assumed: what cannot be read is no pass: the check and accept exit 2 and name it (SCORE-B20), as `eval` does for an unreadable earlier report or case file (`src/homespeaker/cli.py:148-168`). If wrong: a check that should pass without the base branch's scores blocks until the branch can be read
- U16: Owner: a clear drop without a reason is refused, nothing is written and the message says that a reason is needed (SCORE-B7)
- U17: Owner: `judge` is a list of texts (EVAL-B38)

## Changed documents

- `docs/specs/evaluation.spec.md`: suites, case fields, default runs, further runs, cost limit; the report, comparison and verdict moved out
- `docs/specs/evaluation-report.spec.md`: new, split from `evaluation.spec.md` (moved ids kept), with the report's new shape
- `docs/specs/evaluation-scores.spec.md`: new: accepted scores and the merge check
- `docs/specs/agent-evaluation.spec.md`: suites instead of `--cases` and `--spoken`, what the report says of the agent, the limit
- `docs/specs/dev-checks.spec.md`: DEV-B12
- `docs/specs/overview.spec.md`: names the two new specs
- `docs/adr/merge-check-runs-no-model.adr.md`: new
- `docs/adr/only-clear-drops-block-a-merge.adr.md`: new
- `docs/research/eval-practices-and-score-fields.rsrch.md`: new
- `docs/specs/brain-records.spec.md`: shortened to fit the size budget, which it passed with the merge of `main`: five example scenarios that repeat a behaviour are gone and two are now one; no behaviour and no criterion changed
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`: the words about the file lock are gone from line 24, which puts the record back as the run started, since an accepted record's body is not edited. This run did not add them, so they most likely came with the merge of `main`, and merging this branch then takes them out of `main` too. The lock stays in `src/homespeaker/journal.py` (lines 188-193)

## Decisions

- U1: answered a: no case is marked must-pass in this run
- U2: answered a: list and pass while the base branch has none, fail when it has one
- U3: answered b: refuse to start, unless the caller asks to run without a limit
- U4: answered b: one free text
- U16: answered a: refuse, write no score file and say that a reason is needed
- U17: answered b: a list of free texts
- CI runs no model and scores are committed files (`docs/adr/merge-check-runs-no-model.adr.md`)
- The numbers of "clear" are used as the task gives them (`docs/adr/only-clear-drops-block-a-merge.adr.md`). Its odds are computed, not simulated; SCORE-B22 is the test. The task asks for the pull request to name the numbers, the limit and the committed scores as decisions to confirm

## Inferred behaviours

- AEV-B37: tested, `src/homespeaker/cli.py:148-162`, `tests/test_agent_evaluation.py:525-539`
- EREP-B16: read, `.gitignore:86-87`; advice in `evals/README.md:188-196`
- EREP-B13: read, `src/homespeaker/evaluation/runner.py:14-20`
- EVAL-B41: EVAL-B16 and EVAL-B21; no criterion says what a case cut short by the limit counts as
- SCORE-B3: the number of runs of a case. Criterion 10 names only how many passed, and SCORE-B13 and SCORE-B14 need the share
- SCORE-B20: `src/homespeaker/cli.py:148-168`
- SCORE-B21: the exit codes of the command line (`src/homespeaker/cli.py:18-27`)
- AEV-B26: suites are looked for in `evals/`, where criteria 4 and 24 have both
- EREP-B3: `models` is keyed by the setting that chose each model, so that SCORE-B11 can compare with its default (`docs/tasks/prompt-versions.task.md:9` names a `model_setting`)
- EREP-B10: a score's `name` is the expectation's kind and its `label` `pass` or `fail`; field names from research note F6

## Open questions

- None

## Left to the plan

- The names of the accept command, the check command, the option for the cost limit and the one for no limit, and how a reason is given (U14). The case-file keys are `suite` and `prompts` (EVAL-B37), as the report names them
- How CI gets the base branch beside its one commit, which base branch is the default locally, and what the check compares on a push to `main` (U15)
- A suite whose `prompts` names something other than `voice-agent` or `spoken-lines`: refuse it before any run, or a typing error scores the wrong instructions without a word
- Two case files naming one suite; a case file in `evals/` that cannot be parsed, so that its suite is not known; a suite name that is no safe file name
- Accept with no latest report of the suite, or one that cannot be read: refuse and write nothing
- A report that cannot be written leaves the older one as the latest (`src/homespeaker/cli.py:191-194`), which accept would then take
- `eval` with a score file that cannot be read: refuse before any run, as `--compare` does
- A suite removed or renamed: its score file stays, or only the base branch holds one for a suite the repository lacks; no criterion says what the check does
- The permutation test has to give the same verdict for the same files (an exact count or a fixed seed)
- Where further runs come in the order of runs (after their case or after all cases), which decides what a stop at the limit leaves out
- On a branch that accepted a clear drop, a case no worse than that score gets no further runs; the check judges what the score holds
- Whether fingerprints are one per item or one per set, and whether the order of cases or tools enters them
- Whether `make check` runs the merge check too, which needs a base branch
- What the check prints, and the words naming what to run for a new score
- `golden.yaml` and `misheard.yaml` get their `suite` and `prompts` lines above `cases`, with no change to a case
- Statements that become false: the `runs` row, the `--cases ... --spoken` command and the report paragraph of `evals/README.md`; `README.md:117` on what CI runs; the docstring of `spoken_lines.py`; `CHANGELOG.md` gets its entry
- `tests/test_eval_sample.py:48-52` asserts the old command, and lines 55-80 pin the headings and the script of the page
- The page's "result, not path" (EVAL-B42) has to agree with the expected tool calls (EVAL-B5, AEV-B14): a call is checked for its name and arguments, never for its order or how often it was made
- The written reason is the one free text of a score file, and the task wants no name in one (its line 30); the command cannot check this, so the page or the help says it
- A reason stays in a score file until the next acceptance. Against a higher score that the base branch gets later, it would excuse that drop too
- With no score file in the working tree no case gets further runs (AEV-B33), and a later comparison with the base branch's score rests on 3 runs, where SCORE-B22 does not hold
- The 10 points of SCORE-B14 are met exactly by 54 of 60 against 60 of 60, so shares are not compared as rounded numbers
- The exit code of a refused acceptance, and the refusal of a report that lacks what a score records
- A cost limit of 0 or less
- How the two lines of `spoken-lines` make the one text that is fingerprinted
- `--compare` with the report of another suite
- A report read back with an added score outside 0 to 1, or `metadata` that is not text to text
- Two evaluations of one suite, or two acceptances, at once: the last write wins unless the plan says otherwise
- The tools to fingerprint are those the turn sends; the hand-over tool is added only inside the turn (`src/homespeaker/agent.py:163-164`)
- `docs/prompts-guide.md` (lines 62-66) ends the steps to change a prompt at `make check`; for a prompt of a suite a new score is needed too (PRM-B18, SCORE-B11)

## Reach

- `src/homespeaker/evaluation/cases.py` (lines 129-148, 277-318): `load_cases` returns cases only, so the suite and prompts need a way out
- `src/homespeaker/evaluation/runner.py` (lines 12-50): makes the runs; further runs and the limit go here
- `src/homespeaker/evaluation/report.py` (lines 18-158, 199-239): the models forbid unknown fields, so a new field needs a default
- `src/homespeaker/evaluation/interface.py` (lines 9-39): a tool call has no result and a result no told time
- `src/homespeaker/agent_evaluation.py` (lines 25-96): paths, prices and the function under test, which drops tool results
- `src/homespeaker/agent.py` (lines 93-128, 199-229, 248-286): tools, instructions with lines, what is recorded of a result and what a model call sends
- `src/homespeaker/prompts.py` (lines 94-103, 199-204): reads a prompt by name and computes its fingerprint
- `src/homespeaker/tools.py` (lines 51-57, 101-103): the tool definitions to fingerprint
- `src/homespeaker/spoken_lines.py` (lines 9-21): the two lines of `spoken-lines`
- `src/homespeaker/hand_over_tool.py` (lines 9-26): the hand-over tool, whose text one of those lines and the tool definitions carry
- `src/homespeaker/costs.py` (lines 11-12): imports the prices or the price type this may change
- `src/homespeaker/brain/limits.py` (lines 40, 44): imports the same; `brain/` itself is out of scope
- `src/homespeaker/brain/service.py` (line 36): imports the same
- `src/homespeaker/telegram/bot.py` (line 30): imports the same
- `.github/workflows/ci.yml` (lines 18-30): the check job checks out one commit
- `tests/test_dev_checks.py` (lines 111-134): asserts the workflow
- `tests/test_agent_evaluation.py` (lines 160-202, 315-388, 486-539): uses `--cases`, `--spoken` and `latest.json`
- `README.md` (lines 42-48): how `eval` is run and what it exits with

## Reading list

- `docs/specs/evaluation.spec.md` (EVAL-B13, B14, B37 to B42): the case format, the runs and the limit
- `docs/specs/evaluation-report.spec.md` (EREP-B1 to B16, EVAL-B32): the report's shape and the reading of older ones
- `docs/specs/evaluation-scores.spec.md` (SCORE-B1 to B24): accepting and the merge check
- `docs/specs/agent-evaluation.spec.md` (AEV-B1, B8, B22, B24 to B38): the eval command
- `docs/specs/dev-checks.spec.md` (DEV-B12): what CI adds
- `docs/adr/only-clear-drops-block-a-merge.adr.md` (Forces, Decision rationale): the numbers and their odds
- `docs/research/eval-practices-and-score-fields.rsrch.md` (Sources consulted, Conclusions): the links for the README
- `docs/tasks/eval-scores.task.md` (lines 14-19, 34-38): the report's shape and the numbers as the task states them
- `src/homespeaker/evaluation/cases.py` (lines 129-148, 277-318): the case models and the loader
- `src/homespeaker/evaluation/runner.py` (lines 12-50): where runs are made
- `src/homespeaker/evaluation/report.py` (lines 18-158, 199-239): the report models, comparison and verdict
- `src/homespeaker/evaluation/interface.py` (lines 9-39): what the function under test returns
- `src/homespeaker/agent_evaluation.py` (lines 25-96): the function under test of `eval`
- `src/homespeaker/cli.py` (lines 18-27, 126-197, 428-459): the command and where new ones go
- `src/homespeaker/agent.py` (lines 93-128, 163-164, 199-229): tools, instructions, the hand-over tool and results
- `docs/specs/prompts.spec.md` (PRM-B3, PRM-B7): a prompt asked for by name and its fingerprint
- `src/homespeaker/prompts.py` (lines 22-32, 94-103, 199-204): the prompt names, the loader and the fingerprint
- `src/homespeaker/tools.py` (lines 51-57, 101-103): the tool definitions to fingerprint
- `src/homespeaker/spoken_lines.py` (lines 11-21): the text of `spoken-lines`
- `src/homespeaker/settings.py` (line 178): the model default a score is judged against
- `evals/golden.yaml` (lines 1-9): the header above which no case changes, where `suite` and `prompts` go
- `evals/misheard.yaml` (lines 1-4): the same for the second suite
- `evals/README.md` (lines 44-52, 127-196): the parts of the page that change
- `README.md` (lines 42-48, 117): how `eval` is run and what CI runs
- `CHANGELOG.md` (line 16): names the two options that go
- `.gitignore` (lines 86-87): reports are ignored, score files are not
- `Makefile` (lines 1-6): `check`, and whether the merge check joins it
- `.github/workflows/ci.yml` (lines 17-30): the job that runs the checks
- `tests/test_eval_sample.py` (lines 48-80): what the page is pinned to
- `tests/test_agent_evaluation.py` (lines 317-388, 486-539): the tests of `--cases`, `--spoken` and `--compare`
- `tests/test_eval_report.py` (lines 171-216, 300-349): reading reports back, older shapes too
- `tests/test_dev_checks.py` (lines 111-134): what is asserted of the workflow
