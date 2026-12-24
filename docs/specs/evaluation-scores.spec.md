# Evaluation scores

## Purpose

A score is the accepted result of a suite, kept in the repository as a small file that holds no words of any run; it is not the score that a report gives to one check of a run (EREP-B10). From the score files alone, with no key and no request, the merge check tells whether a change makes a measured prompt clearly worse or fails a must-pass case.

## Depends on

- `evaluation.spec.md`: suites, must-pass cases and how often a case runs
- `evaluation-report.spec.md`: the report that a score is taken from, its fingerprints, models and date
- `settings.spec.md`: the default of each setting that chooses a model
- Outside: git, from which the files of a base branch are read
- Outside: JSON, the format of a score file

## Does not own

- How a case is run, which cases get further runs and when an evaluation stops: `evaluation.spec.md`
- That CI runs the merge check: `dev-checks.spec.md`
- Which suites the voice agent has: `agent-cases.spec.md`
- Where the latest reports of those suites are kept: `agent-evaluation.spec.md`

## Behaviours

### SCORE-B1 Accepting a report writes the suite's score

WHEN the caller accepts the latest report of a suite (EVAL-B37) and none of SCORE-B5, SCORE-B6, SCORE-B7, SCORE-B20 and SCORE-B27 refuses it THE command that accepts a score SHALL write the score file of that suite in `evals/scores/`, named for the suite with `.json`, from that report.

- GIVEN the latest report of a suite `travel` WHEN it is accepted THEN `evals/scores/travel.json` holds its score
- GIVEN a suite that has a score file WHEN a newer report of it is accepted THEN the file holds the newer score alone

### SCORE-B2 A score says what it was taken for

WHEN a score file is written THE command that accepts a score SHALL record in it the report's fingerprints of the prompts, of the cases and of the tool definitions, its models, its date and its cost.

- GIVEN a report made before an edit to a prompt WHEN it is accepted THEN the score holds the fingerprint of the text that was measured
- GIVEN a report of a run without a limit on a model without a price WHEN it is accepted THEN the score's cost is not known

### SCORE-B3 A score counts the runs of each case

WHEN a score file is written THE command that accepts a score SHALL record in it, for each case of the report, its id, whether it is must-pass, the number of its runs and how many of them passed.

- GIVEN a case that ran 6 times and passed 5 WHEN its report is accepted THEN the score holds 6 runs and 5 passed for it

### SCORE-B4 A score holds no words of a run

WHEN a score file is written THE command that accepts a score SHALL put in it no question, answer, tool call, error text or explanation that the report holds.

- GIVEN a report with a failed run WHEN it is accepted THEN the score file holds neither that run's question nor its answer, error or explanations
- GIVEN a run with a tool call about a named place WHEN its report is accepted THEN the score file holds neither the call's arguments nor its result

### SCORE-B5 A failed must-pass case cannot be accepted

WHEN the report of a suite holds a must-pass case with a failed run THE command that accepts a score SHALL refuse it, with or without a reason, writing nothing and naming the case.

- GIVEN a must-pass case of which 2 of 3 runs passed WHEN its report is accepted with a reason THEN it is refused, the case is named and the score file stays as it was
- GIVEN a must-pass case of which every run passed WHEN its report is accepted THEN the score is written

### SCORE-B6 A stopped report cannot be accepted

WHEN the report of a suite says that the evaluation stopped at its cost limit (EREP-B14) THE command that accepts a score SHALL refuse it, writing nothing and saying why.

- GIVEN a report of an evaluation that stopped with runs still due WHEN it is accepted THEN it is refused and no score file is written

### SCORE-B27 A report of a run that could not ask the model cannot be accepted

WHEN the report of a suite holds a run whose model could not be asked (EREP-B19) THE command that accepts a score SHALL refuse it, with or without a reason, writing nothing and saying to evaluate again.

- GIVEN a suite that has no score file yet and a report with one such run WHEN it is accepted THEN it is refused, the message says to evaluate again and no score file is written
- GIVEN a report with no such run whose failed run was stopped at a limit WHEN it is accepted THEN this rule does not refuse it

### SCORE-B7 A clear drop needs a reason

WHEN a case or the suite of a report has clearly dropped (SCORE-B13, SCORE-B14) from the score on the base branch and the caller gives no reason THE command that accepts a score SHALL refuse it, writing nothing and saying that a reason is needed.

- GIVEN a case that passed 3 of 3 in the base branch's score and 2 of 6 in the report WHEN it is accepted without a reason THEN it is refused and the message says that a reason is needed
- GIVEN that report WHEN it is accepted with a reason THEN the score file is written

### SCORE-B8 The reason stands in the score

WHEN a score file is written for a caller who gave a written reason THE command that accepts a score SHALL record that reason in it.

- GIVEN the reason `shorter answers` WHEN a report is accepted with it THEN the score file holds those words

### SCORE-B9 The merge check needs no key

WHEN the merge check runs THE check SHALL need no key and make no request to any service.

- GIVEN no API key in the environment or in `.env` WHEN the check runs on a repository whose scores agree with it THEN it passes and no model call is made

### SCORE-B10 The check reads the repository and a base branch

WHEN the merge check runs THE check SHALL judge the score file of each suite against the repository and against the score file of that suite on a base branch, which the caller can name.

- GIVEN a developer's clone with a base branch WHEN the check runs there THEN it judges every suite against that branch's score files
- GIVEN the caller names another base branch WHEN the check runs THEN that branch's score files are compared

### SCORE-B11 A stale score fails

WHEN the fingerprints or models in a suite's score file differ from those that an evaluation of the suite, made now with each setting at its default (CFG-B2), would record (EREP-B2 to EREP-B5) THE check SHALL fail, naming the suite and the command to run for a new score.

- GIVEN suites `travel` and `news` that both measure a prompt `helper` WHEN `helper` is edited THEN the check fails and names both
- GIVEN a prompt `headlines` that `news` measures and `travel` does not WHEN it is edited THEN the check names `news` and not `travel`
- GIVEN a score taken with a model other than the default of the setting that chooses it WHEN the check runs THEN it fails and names that suite

### SCORE-B12 A failed must-pass case fails the check

WHEN a suite's score file holds a must-pass case (EVAL-B38) that did not pass every one of its runs THE check SHALL fail and name the case.

- GIVEN a score in which a must-pass case passed 5 of 6 runs WHEN the check runs THEN it fails and names that case

### SCORE-B13 When a case has clearly dropped

WHEN a case passed at least two thirds of its runs in the base branch's score and at most one third of them in the result compared with it THE comparison SHALL count the case as clearly dropped.

- GIVEN 3 of 3 runs passed in the base branch's score and 2 of 6 in the result WHEN they are compared THEN the case has clearly dropped
- GIVEN 2 of 3 runs passed in the score and 3 of 6 in the result WHEN they are compared THEN it has not
- GIVEN 1 of 3 runs passed in the score and 0 of 6 in the result WHEN they are compared THEN it has not

### SCORE-B14 When a suite has clearly dropped

WHEN the share of runs passed, over the cases that the base branch's score and the compared result both hold, is at least 10 percentage points lower in that result and a one-sided paired permutation test, on the sum over those cases of how far each case's own share fell, each case's two shares being kept or swapped, gives a chance below 5 percent THE comparison SHALL count the suite as clearly dropped.

- GIVEN 20 cases that passed 3 of 3 runs, of which 6 now pass 2 of 3, WHEN compared THEN the suite has clearly dropped by 10 points, the chance being 1 in 64
- GIVEN four cases that did worse and none that did better WHEN compared THEN the suite has not clearly dropped, whatever the size of the drop
- GIVEN four cases that went from 3 of 3 to 3 of 6 and a fifth from 2 of 3 to 4 of 6 WHEN compared THEN the suite has not clearly dropped, because a case whose share is the same counts for nothing in the test

### SCORE-B15 A clear drop without a reason fails

WHEN a case or a suite has clearly dropped from the base branch's score and the suite's score file holds no reason THE check SHALL fail and name the case or the suite.

- GIVEN a case that clearly dropped and a score file without a reason WHEN the check runs THEN it fails and names the case

### SCORE-B16 A clear drop with a reason passes

WHEN a case or a suite has clearly dropped from the base branch's score and the suite's score file holds a reason THE check SHALL pass on that drop and print the drop with the reason.

- GIVEN a case that clearly dropped and a score file with a reason WHEN the check runs THEN it prints the case and the reason and does not fail for that drop

### SCORE-B17 A drop that is not clear is printed

WHEN a case or a suite passes a smaller share of its runs than in the base branch's score and has not clearly dropped THE check SHALL pass on that drop and print it.

- GIVEN a case that passed 3 of 3 on the base branch and passes 4 of 6 now WHEN the check runs THEN it prints the case's drop and does not fail for it

### SCORE-B18 A case of one side only is listed

WHEN only one of the two scores of a suite holds a case THE check SHALL list the case and count it as no drop.

- GIVEN a case that the base branch's score lacks and the other holds WHEN the check runs THEN it lists the case and does not fail for it
- GIVEN a case that only the base branch's score holds WHEN the check runs THEN it lists the case and does not count it in the suite's share

### SCORE-B19 A suite without a score

WHEN a suite has no score file THE check SHALL list the suite, and fail for it exactly when the base branch holds a score file of it.

- GIVEN a suite without a score file in the repository and on the base branch WHEN the check runs THEN it lists the suite and passes on it
- GIVEN a suite whose score file the base branch holds and the repository does not WHEN the check runs THEN it fails for that suite

### SCORE-B25 A score whose suite is gone

WHEN a score file in the repository or on the base branch is of a suite that no case file in the repository names THE check SHALL fail for that suite, name it and list the cases of its score.

- GIVEN a pull request that removes the case file of a suite with a score on the base branch WHEN the check runs THEN it fails and lists that suite's cases
- GIVEN a suite with a score that is renamed WHEN the check runs THEN it fails for the old name

### SCORE-B26 A check that finds no suite is no pass

WHEN the merge check finds no suite to judge, because it is started in a folder that is not the root of the repository or no case file names one, THE check SHALL exit with code 2 and say that it found no suite.

- GIVEN a stale score WHEN the check is started in the folder `src` of the repository THEN it exits 2 and says that it found no suite

### SCORE-B20 What cannot be read is no pass

WHEN the base branch or a score file that the merge check or the accepting of a score needs cannot be read THE command SHALL exit with code 2, writing nothing, and name what it cannot read.

- GIVEN a base branch that the clone does not have WHEN the check runs THEN it exits 2 and names the branch
- GIVEN a score file that is not a score WHEN the check runs THEN it exits 2 and names the file

### SCORE-B21 The exit code is the verdict

WHEN the merge check has judged every suite THE check SHALL exit with code 1 when it failed for any of them and with code 0 otherwise.

- GIVEN one suite that is stale and one that is not WHEN the check ends THEN it exits 1
- GIVEN drops that are not clear and nothing that fails WHEN the check ends THEN it exits 0

### SCORE-B22 How often an unchanged suite is stopped

WHEN two scores of an unchanged suite of 20 cases, each passing 95 percent of its runs, are compared, each case that did worse in the second having had its further runs (EVAL-B39), THE check SHALL find a clear drop in at most 5 percent of such comparisons.

- GIVEN two such scores that differ in one case, which passed 3 of 3 in the first and 5 of 6 in the second, WHEN they are compared THEN nothing has clearly dropped
- GIVEN two such scores in which one case passed 3 of 3 in the first and, by chance, 2 of 6 in the second WHEN they are compared THEN that case has clearly dropped, although nothing measured has changed

### SCORE-B23 The page explains the merge check

WHEN `evals/README.md` is read THE repository SHALL explain in it how must-pass cases differ from others and what the merge check can and cannot see, also for a case that passes only sometimes, each with a link to a source of the practice.

- GIVEN a person who reads the page WHEN they look for what the merge check misses THEN they read that a suite's drop under 10 percentage points and a case that passes only sometimes can pass the check

### SCORE-B24 The page gives the steps to a merged change

WHEN `evals/README.md` is read THE repository SHALL give in it the steps from an edited prompt to a merged pull request.

- GIVEN a person who has edited a prompt WHEN they follow the page THEN it takes them through the evaluation, the accepting of the score and the check to the merged pull request

## Acceptance criteria

- SCORE-AC1 (SCORE-B1): Accepting the latest report of a suite `travel` writes `evals/scores/travel.json`
- SCORE-AC2 (SCORE-B2): A score file holds the fingerprints of the prompts, the cases and the tool definitions, the models, the date and the cost of its report
- SCORE-AC3 (SCORE-B3): A score file holds for each case its id, whether it is must-pass, its number of runs and how many passed
- SCORE-AC4 (SCORE-B4): A score file of a report with failed runs holds none of the report's questions, answers, tool calls, error texts or explanations
- SCORE-AC5 (SCORE-B5): A report with a failed run of a must-pass case is refused with and without a reason, the case is named and no file is written
- SCORE-AC6 (SCORE-B6): A report of an evaluation that stopped at its limit is refused and no file is written
- SCORE-AC7 (SCORE-B7): A clear drop from the base branch's score is refused without a reason, with a message that a reason is needed, and nothing is written
- SCORE-AC8 (SCORE-B8, SCORE-B16): A clear drop accepted with a reason leaves the reason in the score file, and the check prints it and passes
- SCORE-AC9 (SCORE-B9, SCORE-B10): The check runs on a developer's machine without a key or a request and compares with the score files of a base branch
- SCORE-AC10 (SCORE-B11): A change to a prompt, a model's default, a tool definition or a case of a suite fails the check, which names the suite and the command to run
- SCORE-AC11 (SCORE-B11, SCORE-B21): A change that touches no prompt, model, tool definition or case passes the check without a new score
- SCORE-AC12 (SCORE-B11): A change to a prompt that one of two suites measures makes the score of that suite stale and not that of the other
- SCORE-AC13 (SCORE-B12): A score with a failed run of a must-pass case fails the check, which names the case
- SCORE-AC14 (SCORE-B13, SCORE-B14, SCORE-B15): A clear drop of a case, and one of a suite, against the base branch fails the check
- SCORE-AC15 (SCORE-B22): A simulation of an unchanged suite of 20 cases, each passing 95 percent of its runs, gives a clear drop in at most 5 percent of the comparisons
- SCORE-AC16 (SCORE-B17): A drop that is not clear passes the check and is printed
- SCORE-AC17 (SCORE-B18): Cases that only one side has are listed and counted as no drop
- SCORE-AC18 (SCORE-B19): A suite without a score file is listed and passes while the base branch has none, and fails when the base branch has one
- SCORE-AC19 (SCORE-B20): With a base branch or a score file that cannot be read, the check exits 2, writes nothing and names what it cannot read
- SCORE-AC20 (SCORE-B21): The check exits 1 when it fails for a suite and 0 when it fails for none
- SCORE-AC21 (SCORE-B23): `evals/README.md` explains must-pass cases and what the merge check can and cannot see, with links to sources
- SCORE-AC22 (SCORE-B24): `evals/README.md` gives the steps from an edited prompt to a merged pull request
- SCORE-AC23 (SCORE-B25): A score, here or on the base branch, of a suite that no case file names fails the check, which names the suite and lists its cases
- SCORE-AC24 (SCORE-B26): The check started in a subfolder of the repository, or where no case file names a suite, exits 2 and says that it found no suite
- SCORE-AC25 (SCORE-B27): A report with a run whose model could not be asked is refused with and without a reason, also as a first score, with a message to evaluate again, and no file is written
