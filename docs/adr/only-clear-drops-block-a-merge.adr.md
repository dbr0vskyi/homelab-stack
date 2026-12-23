# Cases run several times and only a clear drop blocks a merge

## Context

The same prompt gives different answers from run to run. A check that blocks at any lower number would stop good changes and soon be ignored. The rule and its numbers have to be chosen before the merge check is built.

## Current state

A case of a suite runs three times unless its file says otherwise, and a case of a file that names no suite once (`src/homespeaker/evaluation/cases.py`). A case passes only when every one of its runs passed (`src/homespeaker/evaluation/report.py`). The verdict on a comparison fails on any case that newly fails (`src/homespeaker/evaluation/report.py`). No case of `evals/golden.yaml` or `evals/misheard.yaml` sets `runs`.

## Forces

- C1 (constraint): an unchanged suite of 20 cases, each passing 95 percent of its runs, is stopped as a clear drop in at most 5 percent of the comparisons. Source: `docs/tasks/eval-scores.task.md`, acceptance criterion 15
- C2 (constraint): a must-pass case that failed a run blocks. Source: `docs/tasks/eval-scores.task.md`, acceptance criterion 14
- F1: a check that stops good changes is soon ignored
- F2: a real drop should be caught
- F3: every run costs money and time
- F4: the owner, who is learning, should be able to say what the rule does

## Options considered

### Block on any case that newly fails

How it works: the comparison of two reports that exists today decides the merge.
Against: breaks C1, because a case that passes 95 percent of its runs fails one of three runs 14 times in 100, so among 20 such cases almost every comparison shows a new failure.

### A fixed margin on the share of runs passed

How it works: the check blocks when the share of runs passed, of the suite or of a case, is more than a set margin below the accepted one.
For: easy to state (F4), no further runs (F3). Against: in a small suite a margin narrow enough to catch a real drop (F2) is crossed by a few unlucky runs (F1).

### Further runs, a rule for a case and a tested drop for a suite

How it works: a suite's case runs 3 times and, when it did worse than accepted, 3 times more. A case drops clearly from a share of at least two thirds to at most one third. A suite drops clearly when its share of runs passed falls by at least 10 percentage points and a one-sided paired permutation test over the cases gives a chance below 5 percent. The test sums how far each case's own share fell and swaps the two shares of a case, not its counts of runs, because the number of runs can differ between the two sides.
For: an unchanged suite is rarely stopped (C1, F1), and further runs are paid only for cases that did worse (F3). Against: small drops pass (F2), and the test is harder to explain than a margin (F4).

## Decision

We will run a suite's cases three times, give a case that did worse three more runs, block only a clear drop of a case or a suite, and block every failed run of a must-pass case (`evaluation.spec.md`, `evaluation-scores.spec.md`).

## Decision rationale

C1 is met with room: with every case at 95 percent and the further runs made, the case rule stops an unchanged suite of 20 about 2 times in 1,000, and the 10 points that the suite rule asks for are reached by chance about 1 time in 100; a simulation in the tests shows the whole figure. It rests on the further runs: judged on 3 runs alone, the case rule would stop that suite about 13 times in 100. C2 is met by a rule of its own that no margin weakens. F1 is met. F2 is given up in part: a suite's drop below 10 points, or one spread over fewer than five cases, never counts as clear, because with four differing cases the smallest chance the test can give is 1 in 16; a case is then caught only when it falls to a third. F3 is met, since only cases that did worse run again. F4 is the price of the permutation test, which `evals/README.md` explains. The numbers were decided for the owner and are named in the pull request as decisions to confirm.

## Consequences

A merge can lower a suite a little, or make one case pass less often, and the check prints it without stopping. A must-pass case that fails one run in many blocks until the run passes or the case or prompt changes.

## Risks

- Several drops that are each unclear are merged one after another and add up. Limited by: the check prints every drop. Noticed by: the history of the score files in git.
- A case that passes about half of its runs looks dropped or recovered by chance. Limited by: a case counts as clearly dropped only from a share of two thirds or more. Noticed by: the same case printed as an unclear drop in one pull request after another.
- A result measured while the repository held no score file of its suite has no further runs, and an unchanged suite is stopped more often than C1 allows. Limited by: the check fails a deleted score file anyway, and a drop can be accepted with a reason. Noticed by: a clear drop of a case that the score file gives 3 runs.

## Assumptions

- A1: the runs of a case are independent of each other, and its chance to pass does not change between the runs of one evaluation and the next. Check: evaluate an unchanged suite several times. If wrong: unchanged suites are stopped more often than computed

## Revisit when

The check stops a pull request that a second evaluation shows to be no worse, or a change that passed the check is reverted for worse answers.
