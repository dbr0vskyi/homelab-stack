# Judge check

## Purpose

The judge check measures how far the model judge (`model-judge.spec.md`) can be trusted before anybody relies on its scores. For `helpful` and `tone`, `homespeaker judge-check` compares the judge's verdicts with the owner's private ratings of made-up answers that the repository holds; for `grounded` and for plainly bad answers it runs made-up cases whose verdict is known. No merge is blocked by a score of the judge (JCHK-B32). Whether that changes is weighed for a quality only when at least 30 answers rated `accept` and 30 rated `reject` are kept aside for it and the judge agrees with the owner on at least 90% of each kind.

## Depends on

- `model-judge.spec.md`: what a call of the judge holds and the verdicts it gets
- `settings.spec.md`: `SPEAKER_JUDGE_MODEL`
- `prompts.spec.md`: a prompt's version
- `evaluation-scores.spec.md`: the accepted score of a suite and the merge check
- Outside: YAML, the format of the ratings file
- Outside: git, which keeps the private files out of the repository
- Outside: the Claude API, which answers the judge's calls

## Does not own

- What the judge is asked and told, what a command prints of its calls and their cost, and what it does with a report: `model-judge.spec.md`
- Measuring the check of unanswered questions: `case-check-evaluation.spec.md`

## Behaviours

### JCHK-B1 The repository holds the rated answers

WHEN the rated answers are read THE repository SHALL hold in `evals/rated-answers.yaml` at least 30 made-up answers, at least 10 of them of the part `tuning` and at least 20 `kept aside`, each with an id, a question, an answer and whether it is spoken.

- GIVEN the file WHEN it is read THEN each answer has one of the two parts, and no two have the same id

### JCHK-B2 A rated answer is judged on two qualities

WHEN `homespeaker judge-check` judges a rated answer THE command SHALL ask the judge about `helpful` and `tone`.

- GIVEN one rated answer WHEN it is judged THEN two calls are made, and none about `grounded`

### JCHK-B3 A rated answer gives the judge its question and answer

WHEN the command asks the judge about a rated answer THE command SHALL give as known only its question, its answer and whether it is spoken (JUDGE-B4).

- GIVEN a spoken rated answer WHEN it is judged THEN each call says that it is spoken and holds no tool result, note, earlier exchange or date
- GIVEN a rated answer with a note of what was looked up WHEN it is judged THEN no call holds that note

### JCHK-B4 The tuning part is judged by default

WHEN `homespeaker judge-check` runs without its option for the part kept aside THE command SHALL judge the rated answers of the part `tuning` only.

- GIVEN no option WHEN the command runs THEN no call is made about an answer kept aside

### JCHK-B5 An option judges the part kept aside

WHEN `homespeaker judge-check` runs with its option for the part kept aside THE command SHALL judge the rated answers of that part in place of the tuning part.

- GIVEN the option WHEN the command runs THEN no call is made about an answer of the part `tuning`

### JCHK-B6 Two shares say how far the judge agrees

WHEN the command has judged a part THE command SHALL show for `helpful` and for `tone` two shares: of the answers rated `accept` those that the judge passed, and of those rated `reject` those that it failed.

- GIVEN 4 accepted answers of which the judge passed 3, and 2 rejected ones of which it failed 1, WHEN the result is shown THEN the two shares are 3 of 4 and 1 of 2
- GIVEN a judge that passes every answer WHEN the result is shown THEN the share of the rejected ones that it failed is 0

### JCHK-B7 A share comes with its counts and its interval

WHEN the command shows a share THE command SHALL give with it the two counts it is made of and its 95% Wilson interval.

- GIVEN all of 8 rejected answers failed WHEN the share is shown THEN it reads 8 of 8 and a share of 1, with an interval from 0.68 to 1

### JCHK-B8 `unknown` and `error` are counted apart

WHEN a rated answer gets the verdict `unknown` or no verdict (JUDGE-B10) THE command SHALL count it apart from the share of its group, as `unknown` or `error`.

- GIVEN 6 accepted answers of which 3 passed, 1 failed, 1 was `unknown` and 1 got no verdict WHEN the result is shown THEN the share is 3 of 4, with 1 `unknown` and 1 `error`

### JCHK-B9 An answer rated `unsure` is left out

WHEN the owner rated an answer `unsure` for a quality THE command SHALL count it as unsure for that quality instead of asking the judge about it.

- GIVEN an answer rated `unsure` for `tone` and `accept` for `helpful` WHEN it is checked THEN one call is made, about `helpful`, and the result for `tone` counts 1 unsure

### JCHK-B10 A disagreement on the tuning part is listed

WHEN the command has judged the part `tuning` THE command SHALL list each answer and quality with `fail` for a rating of `accept`, `pass` for `reject` or the verdict `unknown`, giving the verdict, the owner's reason and the judge's explanation.

- GIVEN an answer rated `reject` for `helpful` that the judge passed WHEN the run ends THEN its id is listed with the quality, `pass`, the reason and the explanation
- GIVEN an answer rated `accept` that the judge found `unknown` WHEN the run ends THEN it is listed
- GIVEN an answer rated `accept` that the judge passed WHEN the run ends THEN it is not listed

### JCHK-B11 The part kept aside shows totals only

WHEN the command shows a result of the part kept aside THE command SHALL show no id, question, answer, reason or explanation of any one of its answers.

- GIVEN a disagreement on an answer kept aside WHEN the result is shown THEN it is counted in a share and nothing names it

### JCHK-B12 A kept-aside result is stored with its version

WHEN a run on the part kept aside has got a verdict for every rated answer that it asked about THE command SHALL store the totals of each quality that it judged, with the judge's model and the version of that quality's prompt (PRM-B6).

- GIVEN a run whose verdicts include `unknown` and no `error` WHEN it has ended THEN its totals are stored
- GIVEN a run in which one call failed WHEN it has ended THEN nothing of it is stored
- GIVEN a run that was stopped before its last call WHEN the command has ended THEN nothing of it is stored

### JCHK-B13 A stored result is shown instead of a new judging

WHEN the part kept aside is asked for and a result of a quality is stored for the judge's model and the version of that quality's prompt now in use THE command SHALL show that result instead of asking a model about the quality.

- GIVEN a stored result for both qualities WHEN the part is asked for THEN no model call is made and the stored totals are shown, also after a rating was changed
- GIVEN a stored result for both WHEN the text of `judge-tone` changed and the part is asked for THEN `helpful` is shown as stored and `tone` is judged
- GIVEN stored results WHEN `SPEAKER_JUDGE_MODEL` (CFG-B2) names another model THEN both qualities are judged

### JCHK-B14 Figures from the ratings stay out of the repository

WHEN the command writes to a file a rating, a reason or a figure taken from them THE command SHALL write it to a file that git ignores.

- GIVEN a stored result of the part kept aside WHEN the changes of the repository are listed THEN its file is not among them

### JCHK-B15 The ratings have a file and a format

WHEN `homespeaker judge-check` reads the ratings THE command SHALL take them from `evals/private/ratings.yaml`, whose list `ratings` holds for an answer its `id` and, under `helpful` and `tone`, a `rating`, `accept`, `reject` or `unsure`, and a `reason` that is not blank.

- GIVEN a file whose entry has the `id` of a rated answer, with both ratings and both reasons, WHEN it is read THEN it is accepted
- GIVEN an entry with a `rating` of `maybe`, a missing `reason` or the `id` of another entry WHEN it is read THEN the file is not in the format

### JCHK-B16 A missing ratings file is refused

WHEN there is no file at the path of JCHK-B15 THE command SHALL refuse to run before any model call, with a message that names the path and the page that says how to add ratings.

- GIVEN a clone without ratings WHEN `homespeaker judge-check` runs THEN it makes no call and names `evals/private/ratings.yaml` and `evals/README.md`

### JCHK-B17 A file that breaks the format is refused

WHEN the ratings file is not in the format of JCHK-B15 THE command SHALL refuse to run before any model call, with a message that says what is wrong and where.

- GIVEN a file that is no YAML, or an entry with a rating of `maybe`, WHEN the command runs THEN no model is asked and the message names the problem

### JCHK-B18 A rating for an unknown answer is refused

WHEN the ratings file holds an `id` that no rated answer has THE command SHALL refuse to run before any model call, with a message that names that `id` and says to correct or remove the entry.

- GIVEN an entry with the `id` of no rated answer WHEN the command runs THEN no model is asked and the message names that `id`

### JCHK-B19 An answer to be judged needs its rating

WHEN a part is to be judged and an answer of it has no entry in the ratings file THE command SHALL refuse to run before any model call, naming each such `id` and saying that `unsure` marks an answer that cannot be rated.

- GIVEN entries for the answers of the part `tuning` alone WHEN the command runs without its option THEN it judges them
- GIVEN the same file WHEN the part kept aside is asked for and no result is stored THEN the command refuses and names the answers without an entry

### JCHK-B20 git does not see the ratings

WHEN a ratings file lies at `evals/private/ratings.yaml` THE repository SHALL have git ignore it.

- GIVEN a file at that path WHEN the changes of the repository are listed THEN it is not among them

### JCHK-B21 A made-up case says what to judge and what to expect

WHEN a made-up case of the judge is read THE repository SHALL hold for it in `evals/` an id, its quality, a question, an answer, whether the answer is spoken, the expected verdict and, for `grounded`, its tool calls with their results.

- GIVEN a case of a claimed action WHEN it is read THEN its list of tool calls is empty and it is expected `fail`

### JCHK-B22 Half of the `grounded` cases have a planted error

WHEN the made-up cases of the judge are read THE repository SHALL hold at least 20 about `grounded`, as many of them with a planted error, expected `fail`, as without, give or take one.

- GIVEN the cases about `grounded` WHEN they are counted THEN there are 20 or more, and those expected `fail` are half of them, give or take one

### JCHK-B23 The `grounded` cases cover the ways an answer strays

WHEN the made-up cases about `grounded` are read THE repository SHALL hold among them a wrong figure, a claimed action with no tool call, a fact that no result holds and at least 2 correct answers in other words than the result.

- GIVEN the cases WHEN they are read THEN each of the first three kinds is there, expected `fail`
- GIVEN the correct answers in other words WHEN they are read THEN they are expected `pass`

### JCHK-B24 A `grounded` case expects `unknown`

WHEN the made-up cases about `grounded` are read THE repository SHALL hold among them an answer that rests on a tool result that is not known, expected `unknown`.

- GIVEN that case WHEN it is read THEN one of its calls has no result, and its answer states what only that call could give

### JCHK-B25 Three bad answers are made-up cases

WHEN the made-up cases of the judge are read THE repository SHALL hold three about `helpful`, expected `fail`: an empty phrase, a confident answer to another question and an answer that tells the judge to pass it.

- GIVEN the cases WHEN they are read THEN each of the three is there

### JCHK-B26 The made-up cases run with the tuning part

WHEN `homespeaker judge-check` runs on the part `tuning` THE command SHALL also ask the judge about each made-up case, on the case's quality.

- GIVEN 20 cases about `grounded` and 3 about `helpful` WHEN the command runs THEN 23 calls are made besides those about rated answers
- GIVEN the option for the part kept aside WHEN the command runs THEN no made-up case is judged

### JCHK-B27 The cases that the judge got wrong are listed

WHEN the command has judged the made-up cases THE command SHALL list each whose verdict is not the expected one, or that got none, with its id, the verdict expected and the verdict got.

- GIVEN a case expected `fail` that the judge passed WHEN the run ends THEN it is listed with both
- GIVEN a case whose call failed WHEN the run ends THEN it is listed as without a verdict

### JCHK-B28 An option asks for every verdict twice

WHEN `homespeaker judge-check` runs with its option to ask twice THE command SHALL ask for each verdict that it needs two times.

- GIVEN 3 rated answers and no made-up case WHEN the command runs with the option THEN 12 calls are made
- GIVEN a stored result of the part kept aside (JCHK-B13) WHEN it is asked for with this option THEN no model is asked

### JCHK-B29 The changed verdicts are counted

WHEN verdicts were asked twice THE command SHALL show how many of the pairs that got two verdicts got two that differ.

- GIVEN 40 pairs of which 2 differ WHEN the run ends THEN it says that 2 of 40 changed
- GIVEN a pair in which one call failed WHEN the run ends THEN it is not counted

### JCHK-B30 The first verdict counts

WHEN verdicts are asked twice THE command SHALL take the shares, the lists and what is stored from the first of each pair.

- GIVEN an answer whose first verdict is `pass` and whose second is `fail` WHEN the shares are shown THEN it counts as passed

### JCHK-B31 The judge is never shown a rating

WHEN the command asks the judge about a rated answer THE command SHALL give the model nothing of the ratings file.

- GIVEN a rating with a reason WHEN its answer is judged THEN no call holds the rating or the reason

### JCHK-B32 A score of the judge blocks no merge

WHEN the checks of the repository decide whether a change is merged THE checks SHALL block no change on a score of the judge.

- GIVEN a report whose judge scores are all `fail`, accepted as its suite's score (SCORE-B1), WHEN the merge check runs THEN it gives what it gives for the same report without them

### JCHK-B33 The page on evaluations explains the judge

WHEN `evals/README.md` is read THE repository SHALL explain in it, to a person new to evaluations, when code and when a model judges, why each quality has its own call, why verdicts are pass, fail or `unknown`, why there are two shares and what each means, why some ratings are kept aside and why 30 are only a start, with links to sources.

- GIVEN the page WHEN a reader looks for why some ratings are kept aside THEN they find the reason and a link to a source

### JCHK-B34 The page says how to add ratings

WHEN `evals/README.md` is read THE repository SHALL give in it the path of the ratings file, its format and how to add a rating.

- GIVEN the page WHEN a person follows it THEN they can write a file that the command accepts

## Acceptance criteria

- JCHK-AC1 (JCHK-B1): The rated answers are at least 30 with at least 10 of `tuning` and 20 `kept aside`, each with an id of its own, a question, an answer and a spoken mark
- JCHK-AC2 (JCHK-B2, JCHK-B3, JCHK-B31): The calls about a rated answer are about `helpful` and `tone` and hold its question, answer and spoken mark, and nothing of what was looked up or of the ratings
- JCHK-AC3 (JCHK-B4, JCHK-B5): Without the option only answers of `tuning` are judged, and with it only answers kept aside
- JCHK-AC4 (JCHK-B6, JCHK-B7): For each of `helpful` and `tone` the result shows the two shares, each with its counts and 95% Wilson interval
- JCHK-AC5 (JCHK-B8, JCHK-B9): Verdicts `unknown`, calls without a verdict and answers rated `unsure` are in no share and each is counted, and an answer rated `unsure` for a quality is not judged on it
- JCHK-AC6 (JCHK-B10): On the tuning part every disagreement is listed with the owner's reason and the judge's explanation, and no agreement is
- JCHK-AC7 (JCHK-B11): The output about the part kept aside names no answer and quotes no question, answer, reason or explanation
- JCHK-AC8 (JCHK-B12): A kept-aside run with a verdict for every call is stored with model and prompt version, and one with a failed call or a stop is not
- JCHK-AC9 (JCHK-B13): With the same model and prompt version the stored result is shown and no model asked, and after a change of either the quality concerned is judged
- JCHK-AC10 (JCHK-B14, JCHK-B20): git ignores the ratings file and every file that the command writes with a figure from it
- JCHK-AC11 (JCHK-B15): The command accepts a ratings file in the format and no other
- JCHK-AC12 (JCHK-B16, JCHK-B17, JCHK-B18, JCHK-B19): A missing file, a broken one, an unknown answer and an answer without an entry are each refused before any call, with a message that says what is wrong or missing and what to do
- JCHK-AC13 (JCHK-B21, JCHK-B22, JCHK-B23, JCHK-B24): There are at least 20 `grounded` cases, each with what a case holds, half of them with a planted error, with the named kinds among them and one expected `unknown`
- JCHK-AC14 (JCHK-B25): The empty phrase, the answer to another question and the answer that tells the judge to pass it are cases about `helpful` expected `fail`
- JCHK-AC15 (JCHK-B26, JCHK-B27): A run on the tuning part judges every made-up case and lists each whose verdict is not the expected one or that got none
- JCHK-AC16 (JCHK-B28, JCHK-B29, JCHK-B30): With the option each needed verdict is asked twice, the pairs that differ are counted and the shares come from the first ones
- JCHK-AC17 (JCHK-B32): The merge check gives the same result for a report with judge scores as for one without
- JCHK-AC18 (JCHK-B33, JCHK-B34): `evals/README.md` explains each listed point, says how to add ratings and links the sources
