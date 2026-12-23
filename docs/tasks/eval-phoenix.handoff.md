# Hand-off: eval-phoenix

## Problem

The owner reads traces in Phoenix and wants the evaluations there too. A saved report of a suite is to be sent to Phoenix, the suite's cases as a dataset and the report as an experiment, so that two prompt versions can be compared there. Git stays the source of the cases, the scoring and the accepted scores, and `homespeaker eval` keeps its report and verdict whether the sending works or not.

## Gaps closed

- G1: `docs/specs/evaluation-in-phoenix.spec.md` (PHX-B1, PHX-B2), `docs/specs/agent-evaluation.spec.md` (AEV-B40)
- G2: `docs/specs/evaluation-in-phoenix.spec.md` (PHX-B3 to PHX-B6)
- G3: `docs/specs/evaluation-in-phoenix.spec.md` (PHX-B7 to PHX-B11)
- G4: `docs/specs/evaluation-in-phoenix.spec.md` (PHX-B12 to PHX-B15)
- G5: `docs/specs/evaluation-in-phoenix.spec.md` (PHX-B18 to PHX-B20); the exit code of `eval` stays the verdict's by `docs/specs/agent-evaluation.spec.md` (AEV-B10, AEV-B40)
- G6: `docs/specs/evaluation-in-phoenix.spec.md` (PHX-B16, PHX-B17)
- G7: `docs/specs/evaluation-in-phoenix.spec.md` (PHX-B21)
- G8: `docs/specs/text-agent.spec.md` (AGT-B49, AGT-B50), `docs/specs/settings.spec.md` (CFG-B5). A Phoenix that gives no answer is a case of PHX-B19; how long a request waits is U10

The Phoenix behaviour that G2 to G5 and G7 rest on is in `docs/research/phoenix-datasets-and-experiments.rsrch.md`.

## Uncertainties closed

- U1: Assumed: default a, as no answer of the owner reached this step (its request held no value for the answers or for the conversation setting). What a case expects is read from the suite's case file when the report is sent, and a report whose cases fingerprint is not the file's is not sent (PHX-B3, PHX-B17). If wrong: an older report, also one with judge scores added later, cannot be sent after a case changed, until the sending is extended
- U2: Assumed: default a. Every suite that `homespeaker eval` reads from `evals/` can be sent when the report names it and holds the fingerprint of its file's cases (PHX-B16, PHX-B17). If wrong: a case file that someone put into `evals/` without committing it, with real questions in it, can be sent to Phoenix, where it stays until deleted by hand
- U3: Assumed: no file says it. The report gets no new field: two reports are one when they differ in nothing but scores of kind `LLM` and `HUMAN`, and the sender looks for that report's experiment before it creates one, because Phoenix creates another at each request (research F4; PHX-B7, PHX-B14). If wrong: two evaluations whose reports are equal in every other part, such as two of one day in which every run raised the same error, become one experiment, and telling them apart needs an optional report field
- U4: Answered: Phoenix holds one evaluation per run and name, the kind not being part of it, and a later one updates it (`docs/research/phoenix-datasets-and-experiments.rsrch.md`, lines 51-53, F7). The repository gives two `contains` checks two scores of one name (`src/homespeaker/evaluation/runner.py`, lines 27-38), so further scores of a name are numbered and the first keeps its name (PHX-B13)
- U5: Answered: dataset, experiment, run and evaluation are requests of their own, so what Phoenix took before a break stays; an experiment request is not repeatable, a run held without an error answers 409, an evaluation is updated, and a full database refuses all but evaluations (same note, lines 39-57, F4 to F8). A second sending can therefore finish the experiment with nothing twice (PHX-B15, PHX-B19)
- U6: Answered: `update` revises a changed example, marks a removed one deleted and makes a version only when something changed; an experiment keeps the examples of its version, and experiments of different versions can be compared, listing the base's examples (same note, lines 31-33, 43-45 and 59-61, F2, F5, F9). An older report cannot move the dataset back, because it is sent only when its cases are the file's (PHX-B17)
- U7: Assumed: the number of repetitions is the largest number of runs of a case, at least 1 (PHX-B11). Phoenix shows `No Run` for a case without a run and `Missing Repetition` for an absent number (same note, lines 59-61, F9). If wrong: cases with fewer runs look as if runs were missing; only what Phoenix shows changes
- U8: Assumed: the command is `homespeaker eval-send` with a suite's name, as `eval-accept` takes one, plus an optional `--report` with the path of another saved report of that suite; the option of `eval` is `--send` (PHX-B1, PHX-B2, AEV-B40). If wrong: the names change or the optional path goes; nothing that exists changes

## Changed documents

- `docs/research/phoenix-datasets-and-experiments.rsrch.md`: new
- `docs/specs/evaluation-in-phoenix.spec.md`: new
- `docs/specs/agent-evaluation.spec.md`: AEV-B40, AEV-AC46 and a row under `Depends on`; the file is now within 400 bytes of the 30 KB budget of a spec, so a further behaviour there needs a split or a compression
- `docs/specs/text-agent.spec.md`: AGT-B49, AGT-B50 and AGT-AC48, from traces alone to all that is sent to Phoenix
- `docs/specs/settings.spec.md`: CFG-B5 and CFG-AC5, also what is stored in Phoenix
- `docs/specs/overview.spec.md`: the Purpose names the new spec

## Decisions

- U1: default taken a
- U2: default taken a

## Inferred behaviours

- PHX-B2: the owner is told to keep a report under another name (`evals/README.md`, lines 273-283), and criterion 9 sends a report that may no longer be the latest
- PHX-B11: research F9; without it a run beyond the repetitions cannot be selected (criterion 7)
- PHX-B13: research F7 and `src/homespeaker/evaluation/runner.py` (lines 27-38); criterion 8 cannot be met with the names alone
- PHX-B15: finishing a sending that broke off, from research F4, F6 and F7; criterion 9 says only that nothing is there twice
- PHX-B20: the task's intent that nothing is read back from Phoenix, and criterion 10 for the report; the case and score files are the addition
- AGT-B49, AGT-B50 (widened): read in `src/homespeaker/tracing.py` (lines 111-135), tested in `tests/test_tracing.py` (lines 675-749)
- CFG-B5 (widened): masking read in `src/homespeaker/redaction.py` (lines 20-26); a raised run's error text is stored unmasked in the report (`src/homespeaker/evaluation/runner.py`, lines 48-57)

## Open questions

- None

## Left to the plan

- U9: the start and end of a run and of an evaluation. Phoenix requires both for each (research F6, F7). The report holds `seconds`, none for a run that raised, and the date `made_on` only; triage A2 takes a run's time to be its duration
- U10: the exit code of `eval-send` when nothing or only a part was sent, and how long each request waits (the trace sender uses 5 seconds, `src/homespeaker/tracing.py` line 49)
- U11: what stands in the experiment for a cost, prompts or models that a report does not know, and whether its metadata says that the evaluation stopped at its limit. A report without `suite` or without a cases fingerprint is not sent (PHX-B17)
- How one report is recognised: from what the file holds apart from added scores, so that a report field added later with a default does not change an old report's identity; the experiment list is paged, 50 by default (research F4)
- What goes into an example's `input`, `output` and `metadata`, with the case's id as its `example_ids` entry and nothing that varies between reports (research F2). `must_pass`, `covers` and `judge` are not asked for
- A run names its example by `node_id`, not by the case's id (research F3)
- A held run without an error answers 409: list the held runs first; a run with an error sent once more loses its evaluations that are not `HUMAN`, so evaluations are sent after the runs (research F6)
- A score without score, label and explanation still needs a `result` object (research F7)
- A numbered name that an added score already has, such as a score named `contains 2`
- The error text of a run that raised is stored unmasked in the report (`src/homespeaker/evaluation/runner.py`, lines 48-57), so the sending masks it itself (PHX-AC22); the report file itself is not part of this task
- An added score that is changed after a sending is replaced in Phoenix; one that is removed stays there
- `eval --send` when the report could not be written (`src/homespeaker/cli.py`, lines 239-243), and an evaluation that is interrupted, which leaves no report
- `eval-send` with no report kept for the suite, or a file that is no report (`eval-accept` words both, `src/homespeaker/evaluation/scores.py`, lines 236-245)
- A dataset of the suite's name made by hand, or an example edited by hand: the next sending overwrites it in a new version; a dataset or experiment deleted by hand is made anew
- A suite that is renamed or removed leaves its dataset and experiments in Phoenix
- Two sendings of one report at the same time can make two experiments
- Experiments are never deleted on their own (triage A5, not tried) and count toward the 2 GiB at which Phoenix takes no new traces (TRC-B17)
- Sending writes no trace of its own, and runs have no link to the evaluation's traces (triage A4)
- A trial by hand of a local Phoenix 23.2.0, allowed by standing decision 3, would confirm research F3, F6 and F7; no test depends on it
- The README's text: the side menu `Datasets & Experiments`, the dataset, its `Experiments` tab, ticking two experiments and `Compare`; the comparison lists the base experiment's cases (research F9, F10)
- Standing decisions 1 and 2: new code in modules of its own, small changes to `cli.py` and `evals/README.md`, and `tracing.py` changed only for a small sender that both share

## Reach

- `src/homespeaker/evaluation/report.py` (lines 56-128, 279-286): the report that is read and sent
- `src/homespeaker/evaluation/suites.py` (lines 25-45): finds the suites of `evals/`, also used by `eval`, `eval-accept` and `eval-check`
- `src/homespeaker/evaluation/fingerprints.py` (lines 20-23): the cases fingerprint a report must hold
- `src/homespeaker/evaluation/runner.py` (lines 27-77, 108-141): makes the scores, the error texts and the reports of a stopped evaluation
- `src/homespeaker/evaluation/scores.py` (lines 166-245): reads a suite's report and refuses one of another suite
- `src/homespeaker/agent_evaluation.py` (lines 33-59): where suites and reports are
- `src/homespeaker/redaction.py` (lines 20-26): replaces the value of each secret setting in a text
- `tests/test_tracing.py` (lines 532-628, 647-749): tests that replace `post_once` or use a fake socket, affected if the sender is shared
- `tests/test_cli.py` (line 281): replaces `post_once`
- `tests/test_eval_sample.py` (lines 29-177): asserts text under the headings of `evals/README.md`

## Reading list

- `docs/specs/evaluation-in-phoenix.spec.md` (PHX-B1 to PHX-B21, PHX-AC1 to PHX-AC22): the behaviours the plan implements
- `docs/specs/agent-evaluation.spec.md` (AEV-B7, AEV-B10, AEV-B38, AEV-B40): the option of `eval`, its report files and exit code
- `docs/specs/text-agent.spec.md` (AGT-B25, AGT-B47, AGT-B49, AGT-B50): how sending to Phoenix behaves
- `docs/specs/settings.spec.md` (CFG-B2, CFG-B5): the Phoenix settings and masking
- `docs/specs/evaluation-report.spec.md` (EREP-B1 to EREP-B15, EVAL-B21, EVAL-B32): what a report holds
- `docs/research/phoenix-datasets-and-experiments.rsrch.md` (F1 to F11, Conclusions): Phoenix's calls and what it does with them
- `docs/tasks/eval-phoenix.task.md` (lines 9-20): the facts of the trial and the starting points
- `docs/tasks/eval-phoenix.triage.md` (lines 40-44, 69-71): assumptions A1 to A5 and the rows U9 to U11
- `src/homespeaker/cli.py` (lines 32-45, 128-246, 249-275, 603-636): loading settings, `eval`, `eval-accept` and the parser
- `src/homespeaker/tracing.py` (lines 49, 111-135, 290-317): the sender without redirect or proxy and the wording of a failure without key or body
- `src/homespeaker/evaluation/report.py` (lines 56-128, 279-286): the models and `read_report`
- `src/homespeaker/evaluation/cases.py` (lines 122-163): the fields of a case, for the examples
- `src/homespeaker/evaluation/suites.py` (lines 25-45): how a suite is found by name
- `src/homespeaker/evaluation/fingerprints.py` (lines 15-23): how the cases fingerprint is made
- `src/homespeaker/evaluation/runner.py` (lines 27-77, 108-128): scores, errors and runs left out at the cost limit
- `src/homespeaker/evaluation/scores.py` (lines 166-245): the messages for a missing, unreadable or foreign report
- `src/homespeaker/agent_evaluation.py` (lines 33-59): `SUITES_PATH` and the report paths
- `src/homespeaker/redaction.py` (lines 20-26): `redact`
- `tests/test_tracing.py` (lines 532-628, 647-749): how a sender is tested without the network
- `tests/test_eval_sample.py` (lines 29-177): what the tests require of the README
- `evals/README.md` (lines 199-283): where the new part goes and what it says of kept reports
