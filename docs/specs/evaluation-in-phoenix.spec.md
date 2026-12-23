# Evaluations in Phoenix

## Purpose

Phoenix, which keeps the traces, also shows what evaluations found: the cases of a suite as a dataset and each report as an experiment, with its runs and their scores, so that the owner reads them beside the traces and compares two prompt versions run by run. `homespeaker eval-send` sends a saved report there. The repository stays the source of the cases, the scoring and the accepted scores, and Phoenix only shows them.

## Depends on

- `evaluation-report.spec.md`: the report that is sent, with its suite, prompts, models, cost, shares, runs and scores
- `evaluation.spec.md`: the case file of a suite and its cases
- `agent-evaluation.spec.md`: where the latest report of each suite is kept
- `evaluation-scores.spec.md`: the score file of a suite
- `prompts.spec.md`: a prompt's version
- `text-agent.spec.md`: where what is sent to Phoenix may go
- `settings.spec.md`: `PHOENIX_URL`, `PHOENIX_API_KEY` and the masking of secrets
- Outside: Arize Phoenix, whose REST API takes datasets, experiments, runs and their evaluations

## Does not own

- What a report holds and how one is read: `evaluation-report.spec.md`
- The option of `homespeaker eval` that sends its report, and the exit code of that command: `agent-evaluation.spec.md`
- Accepted scores and the merge check: `evaluation-scores.spec.md`
- Traces, what they hold and when they are sent: `text-agent.spec.md`
- The `phoenix` service, its key, its limits and what it deletes: `trace-store.spec.md`

## Behaviours

### PHX-B1 One command sends a suite's latest report

WHEN `homespeaker eval-send` is given a suite's name (EVAL-B37) and no `--report` THE command SHALL send to Phoenix the latest report that is kept for that suite (AEV-B38).

- GIVEN an evaluation of the suite `voice-agent` that has ended WHEN `homespeaker eval-send voice-agent` runs THEN Phoenix holds that report as an experiment of the dataset `voice-agent`

### PHX-B2 Another saved report of the suite can be named

WHEN `homespeaker eval-send` is given a suite's name and, after `--report`, the path of a saved report of that suite THE command SHALL send that report in place of the suite's latest one.

- GIVEN a copy of a report kept under another name, made with the cases of the suite's file, WHEN it is named after `--report` THEN Phoenix holds that report

### PHX-B3 The dataset has an example for each case

WHEN a report is sent THE command SHALL have Phoenix hold a dataset named for the suite with one example for each case of the suite's case file, each with the case's id, question, earlier exchanges (EVAL-B33) and expectations (EVAL-B2) as the file holds them.

- GIVEN a suite of 20 cases WHEN its first report is sent THEN Phoenix holds one dataset, named for the suite, with 20 examples
- GIVEN a case with two earlier exchanges WHEN its example is read THEN it holds the question, both exchanges oldest first, each expectation and the case's id
- GIVEN a report of an evaluation that stopped at its limit before one case ran WHEN it is sent THEN the dataset holds that case's example too

### PHX-B4 Unchanged cases add nothing to the dataset

WHEN a report is sent while the suite's dataset holds the cases as the case file has them THE command SHALL add no dataset, no example and no version of the dataset.

- GIVEN a report that was sent WHEN a later report of the unchanged file is sent THEN Phoenix holds one dataset of the suite, with the examples and versions that it had

### PHX-B5 The dataset follows the case file

WHEN a report is sent after a case of its suite was changed, added or removed THE command SHALL change the suite's dataset to hold exactly the cases that the file has.

- GIVEN a case whose question was changed WHEN a report is sent THEN the same example holds the new question and no example is added
- GIVEN one case removed and one added WHEN a report is sent THEN the dataset holds an example of the added case and none of the removed one

### PHX-B6 Earlier experiments keep their results

WHEN a report changes the dataset of its suite THE command SHALL leave the examples, runs and evaluations of every experiment that the dataset already has as they were.

- GIVEN an experiment with runs of a case WHEN that case is removed from the file and a new report is sent THEN the older experiment still shows the case's example with its runs

### PHX-B7 Each report is one experiment

WHEN a report is sent that differs, in more than its scores of kind `LLM` and `HUMAN`, from every report that the suite's dataset holds an experiment of THE command SHALL create one experiment for it in that dataset.

- GIVEN two evaluations of a suite with the same prompts and models WHEN both reports are sent THEN the dataset holds two experiments

### PHX-B8 The experiment is named for its suite and prompts

WHEN the command creates an experiment THE command SHALL name it with the suite's name and, for each entry of the report's `prompts` (EREP-B2), the prompt's name and the first 12 digits of its fingerprint, which for a prompt file is its version (PRM-B6).

- GIVEN a report of the suite `misheard` WHEN it is sent THEN the experiment's name holds `misheard`, `voice-agent` with its version and `spoken-lines` with 12 digits of its fingerprint
- GIVEN reports made before and after an edit of the prompt `voice-agent` WHEN both are sent THEN the names of their experiments differ in that prompt's version

### PHX-B9 The experiment's metadata says what was measured

WHEN the command creates an experiment THE command SHALL give it metadata that holds the report's fingerprints of the prompts (EREP-B2), its models (EREP-B3), its cost in US dollars (EVAL-B32) and its share of cases passed (EVAL-B21).

- GIVEN a report with a share of 0.95 and a cost of $0.03 WHEN its experiment is read THEN the metadata holds both numbers, each prompt's fingerprint and the model that each setting named

### PHX-B10 Every run is in the experiment

WHEN a report is sent THE command SHALL give its experiment one run for each run of each case, on that case's example and numbered from 1 in the report's order, with the answer and the time taken that the report holds for it and, where it raised an error, that error.

- GIVEN a case with 3 runs of which the last raised WHEN the experiment is read THEN the case's example holds runs 1 to 3, two with an answer and a time and the third with its error
- GIVEN a case of which no run was made WHEN the report is sent THEN its example holds no run

### PHX-B11 The experiment has room for the most runs

WHEN the command creates an experiment THE command SHALL give it as its number of repetitions the largest number of runs that a case of the report has, and 1 for a report without a run.

- GIVEN one case with 6 runs and the others with 3 WHEN the report is sent THEN the experiment has 6 repetitions

### PHX-B12 Every score of a run is an evaluation

WHEN a report is sent THE command SHALL give each run of its experiment one evaluation for each score of that run, with the score's name (PHX-B13), annotator kind, score, label, explanation and metadata.

- GIVEN a run whose `max_words` check failed WHEN its evaluations are read THEN one is `max_words`, of kind `CODE`, with score 0, label `fail` and the explanation
- GIVEN an added score of kind `LLM` whose score is null WHEN the report is sent THEN the run has that evaluation without a score

### PHX-B13 Scores of one name stay apart

WHEN a run holds several scores of one name THE command SHALL give each of their evaluations a name of its own: the first the scores' name, each further one that name, a space and its place among them in the report's order, counted from 1.

- GIVEN a run with two `contains` checks WHEN it is sent THEN it has the evaluations `contains` and `contains 2`
- GIVEN a run with a `CODE` score and a later added `HUMAN` score, both named `contains`, WHEN it is sent THEN it has both, as `contains` and `contains 2`

### PHX-B14 A report with added scores reaches its experiment

WHEN a report is sent that differs, in nothing but scores of kind `LLM` or `HUMAN` (EREP-B12), from a report that Phoenix holds as an experiment THE command SHALL send it to that experiment and create no other.

- GIVEN a sent report WHEN a score of kind `LLM` is added to one of its runs and it is sent THEN that run of the same experiment has that evaluation beside the others
- GIVEN a sent report WHEN a copy of its file under another name is sent THEN no experiment is added

### PHX-B15 Nothing is there twice

WHEN a report is sent to an experiment that holds some or all of it THE command SHALL leave Phoenix with one dataset of the suite, one experiment of the report and each of its runs and evaluations exactly once.

- GIVEN a sending that broke off after some of the runs WHEN the report is sent a second time THEN the experiment holds every run and evaluation once
- GIVEN a report that was sent in full WHEN it is sent a second time THEN Phoenix holds what it held

### PHX-B16 Only a suite of the repository is sent

WHEN `homespeaker eval-send` is given a name that no case file in `evals/` names as its suite THE command SHALL send nothing to Phoenix and print the name of every suite.

- GIVEN the suites `voice-agent` and `misheard` WHEN `homespeaker eval-send travel` runs THEN both names are printed and Phoenix gets no request
- GIVEN a case file outside `evals/` that names a suite of its own WHEN `eval-send` is given that name THEN nothing is sent

### PHX-B17 Only a report of the suite's own cases is sent

WHEN a report to be sent does not name the given suite (EREP-B1) or does not hold the fingerprint of the cases in the suite's case file (EREP-B4) THE command SHALL send nothing to Phoenix and say why in one line.

- GIVEN a report made before a question of the file was edited WHEN it is sent THEN one line says that its cases differ from the file and nothing is sent
- GIVEN a report of `misheard` WHEN `homespeaker eval-send voice-agent` names it after `--report` THEN nothing is sent
- GIVEN a report that holds no fingerprint of its cases WHEN it is sent THEN nothing is sent

### PHX-B22 A case file that git does not track is not sent

WHEN a report is to be sent of a suite whose case file git does not track, or while git cannot tell, THE command SHALL send nothing to Phoenix and say why in one line.

- GIVEN a case file put into `evals/` and never added to git WHEN a report of its suite is sent THEN one line says that git does not track the file and nothing is sent
- GIVEN a tracked case file with changes that are not committed and a report made with them WHEN it is sent THEN Phoenix holds that report
- GIVEN a folder that is no git repository WHEN a report is sent THEN one line says that git could not be asked and nothing is sent

### PHX-B18 Without a Phoenix key nothing is sent

WHEN a report is to be sent while `PHOENIX_API_KEY` is not set THE command SHALL send nothing to Phoenix and print one line that names `PHOENIX_API_KEY`.

- GIVEN an environment and a `.env` without that key WHEN `homespeaker eval-send voice-agent` runs THEN one line names `PHOENIX_API_KEY` and no request is made

### PHX-B19 A sending that fails is said in one line

WHEN Phoenix refuses a report or cannot be reached while it is sent THE command SHALL print one line that says so and why, without the key.

- GIVEN a Phoenix that refuses the key WHEN a report is sent THEN one line says that the key was refused and does not hold it
- GIVEN nothing answering at `PHOENIX_URL`, or a Phoenix that never answers, WHEN a report is sent THEN one line says that Phoenix could not be reached or gave no answer
- GIVEN a Phoenix whose storage is full WHEN a report is sent THEN one line says that its storage is full

### PHX-B20 Sending changes nothing in the repository

WHEN a report is sent, whether it arrives or not, THE command SHALL leave the report's file, the case files and the score files (SCORE-B1) as they were.

- GIVEN a report with scores added to it WHEN it is sent to a Phoenix that refuses it THEN its file holds what it held

### PHX-B21 The page on evaluations explains datasets and experiments

WHEN `evals/README.md` is read THE repository SHALL explain in it what a dataset and an experiment are, where Phoenix shows them and how two prompt versions are compared there.

- GIVEN a person who reads the page WHEN they want to compare two prompt versions THEN it leads them from sending the report of each to the two experiments side by side in Phoenix

## Acceptance criteria

- PHX-AC1 (PHX-B1): `homespeaker eval-send voice-agent` sends the report kept for that suite to the Phoenix at `PHOENIX_URL`, and no request goes to another host (AGT-B49)
- PHX-AC2 (PHX-B2): With `--report` and the path of another saved report of the suite, that report is sent and the latest one is not
- PHX-AC3 (PHX-B3): After a first sending Phoenix holds one dataset named for the suite, with one example for each case of its file that holds the case's id, question, earlier exchanges and expectations, also for a case that the report has no run of
- PHX-AC4 (PHX-B4): Sending a second report of unchanged cases adds no dataset, example or dataset version
- PHX-AC5 (PHX-B5): After a case is changed, added or removed, the sending of a report changes the same example, adds one or leaves it out, so that the dataset holds exactly the cases of the file
- PHX-AC6 (PHX-B6): After the dataset changed, an experiment sent earlier holds the examples, runs and evaluations that it held
- PHX-AC7 (PHX-B7): Two reports of one suite that differ in more than added scores give two experiments, also when their suite, prompts and models are equal
- PHX-AC8 (PHX-B8): The experiment's name holds the suite's name and each prompt of the report with the first 12 digits of its fingerprint
- PHX-AC9 (PHX-B9): The experiment's metadata holds the prompts' fingerprints, the models, the cost and the share of cases passed of the report
- PHX-AC10 (PHX-B10): Every run of every case of the report is a run of the experiment on the case's example, with its number and the answer, time and error that the report holds for it
- PHX-AC11 (PHX-B11): The experiment's repetitions are the largest number of runs of a case in the report, at least 1
- PHX-AC12 (PHX-B12): Every score of a run is an evaluation of that run with its name, annotator kind, score, label, explanation and metadata, also one whose score is null
- PHX-AC13 (PHX-B13): Two scores of one name in a run give two evaluations, the second named with the name and `2`
- PHX-AC14 (PHX-B14): A sent report to which `LLM` or `HUMAN` scores were added reaches the same experiment, which then holds those evaluations too
- PHX-AC15 (PHX-B15): A report sent a second time, after a sending that broke off or one that ended, leaves each dataset, experiment, run and evaluation once
- PHX-AC16 (PHX-B16): `eval-send` given a name of no suite of `evals/` sends no request and prints the names of the suites
- PHX-AC17 (PHX-B17): A report that names another suite, or holds no or another fingerprint of the cases than the suite's file has, is not sent and one line says why
- PHX-AC18 (PHX-B18): Without `PHOENIX_API_KEY` no request is made and one line names the variable
- PHX-AC19 (PHX-B19): With a Phoenix that refuses the key, is full, cannot be reached, never answers or answers with a redirect (AGT-B50), one line says so and holds no key
- PHX-AC20 (PHX-B20): After a sending that succeeded and after one that failed, the report file, the case files and the score files are unchanged
- PHX-AC21 (PHX-B21): `evals/README.md` explains what a dataset and an experiment are, where Phoenix shows them and how two prompt versions are compared there
- PHX-AC22 (PHX-B10, PHX-B12): A run's answer and error and a score's explanation that hold the value of a secret setting are kept in Phoenix with `**********` in its place (CFG-B5)
- PHX-AC23 (PHX-B22): A report of a suite whose case file git does not track, or while git cannot be asked, is not sent and one line says why; a tracked file with uncommitted changes is sent
