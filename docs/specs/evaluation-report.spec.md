# Evaluation report

## Purpose

The report of an evaluation says what was measured and what came of each run, as text for a person and as a JSON file for a program. Two reports are compared with each other, and a verdict is given on one.

## Depends on

- `evaluation.spec.md`: the cases of a file, their runs and expectations, and the cost limit
- `question-journal.spec.md`: when the higher prices of a long prompt apply
- Outside: JSON, the format of a report file
- Outside: git, which leaves the report files out of the repository

## Does not own

- The format of a case file, how a run is made and checked and when runs stop: `evaluation.spec.md`
- What `homespeaker eval` states about the agent and where it keeps its reports: `agent-evaluation.spec.md`
- The accepted score taken from a report and the merge check: `evaluation-scores.spec.md`
- The scores that the model judge adds to a saved report: `model-judge.spec.md`

## Behaviours

### EVAL-B19 The report gives each case's result

WHEN the cases have run THE harness SHALL report for each case its id, whether it passed and the share of its runs that passed, from 0 to 1.

- GIVEN a case with 4 runs of which 3 passed WHEN the report is made THEN it gives the case as failed with a share of 0.75

### EVAL-B20 The report says why a run failed

WHEN a run failed THE harness SHALL report why: each expectation that did not hold and each check of every answer (EVAL-B15) that failed, with what was expected and what was seen, or the error that the function under test raised.

- GIVEN a run in which two expectations did not hold WHEN the report is made THEN it lists both, each with what was expected and what was seen
- GIVEN a run in which the function under test raised an error WHEN the report is made THEN it gives that error

### EVAL-B21 The report gives the share of cases passed

WHEN the cases have run THE harness SHALL report the share of cases passed, from 0 to 1: the number of cases that passed divided by the number of cases.

- GIVEN 4 cases of which 3 passed WHEN the report is made THEN the share is 0.75

### EVAL-B22 The report gives the median and 95th percentile of time

WHEN the cases have run THE harness SHALL report the median and the 95th percentile, in seconds, of the times of every run, of every case, for which the function under test returned a result.

- GIVEN runs that took 1, 2 and 9 seconds WHEN the report is made THEN the median is 2 seconds
- GIVEN runs that took 1 and 3 seconds and one that raised an error WHEN the report is made THEN the median is 2 seconds

### EVAL-B23 The report comes as text and as JSON

WHEN a report is made THE harness SHALL give it as text for a person and as a JSON file for a program, each holding what EVAL-B19, EVAL-B20, EVAL-B21 and EVAL-B22 report.

- GIVEN a report with one failed case WHEN its text is read THEN it names that case and why it failed
- GIVEN the same report WHEN a JSON parser reads its file THEN it holds the same case, reason, share and times
- GIVEN 200 cases of which 199 passed WHEN the text is read THEN it says `199 of 200` beside the rounded share

### EVAL-B31 The JSON report says what was measured

WHEN the caller states the model and the instructions of the function under test THE harness SHALL record in the JSON report the model's name and a fingerprint of the instructions, a value computed from their text alone.

- GIVEN a caller that states a model's name WHEN the JSON file is read THEN it holds that name
- GIVEN two reports made with the same instructions WHEN their JSON files are read THEN both hold the same fingerprint
- GIVEN instructions that differ by one character WHEN a report is made with each THEN the two fingerprints differ

### EREP-B1 The JSON report names the suite

WHEN the cases of a file that names a suite (EVAL-B37) have run THE harness SHALL give that name as `suite` in the JSON report.

- GIVEN a case file with `suite: travel` WHEN its cases have run THEN the report's `suite` is `travel`
- GIVEN a case file that names no suite WHEN its cases have run THEN the report names no suite

### EREP-B2 The JSON report fingerprints each prompt

WHEN the caller states the prompts of the function under test, each by its name and fingerprint, the SHA-256 of its text's UTF-8 bytes in hexadecimal, THE harness SHALL give as `prompts` in the JSON report a mapping from each name to that fingerprint.

- GIVEN a prompt `travel-agent` with the text `Be brief.` WHEN the report is made THEN `prompts` maps `travel-agent` to the SHA-256 of that text
- GIVEN two texts that differ by one character WHEN a report is made with each THEN the two values differ

### EREP-B3 The JSON report names the models

WHEN the caller states which setting chose each model of the function under test THE harness SHALL give as `models` in the JSON report a mapping from each setting's name to the model's name.

- GIVEN a function whose model a setting `TRAVEL_MODEL` chose WHEN the report is made THEN `models` maps `TRAVEL_MODEL` to that model's name

### EREP-B4 The JSON report fingerprints the cases

WHEN the cases have run THE harness SHALL record in the JSON report a fingerprint computed from every field of every case as the file is loaded, and from nothing else that the file holds.

- GIVEN two case files that differ only in a comment WHEN each is run THEN both reports hold the same fingerprint
- GIVEN two case files that differ in one case's question, expectations, `runs` or `must_pass` WHEN each is run THEN the fingerprints differ

### EREP-B5 The JSON report fingerprints the tool definitions

WHEN the caller states the tools that the function under test offers its model THE harness SHALL record in the JSON report a fingerprint computed from all that the model is told of those tools, their names, descriptions and arguments, plus, of a tool that the model's provider runs, all that its declaration holds, and from nothing else.

- GIVEN two sets of tools that differ in one tool's description, or only in whether one argument may be left out, WHEN a report is made with each THEN the two fingerprints differ
- GIVEN two sets that differ only in how many uses are declared for a tool that the provider runs WHEN a report is made with each THEN the two fingerprints differ
- GIVEN the same tools WHEN two reports are made THEN both hold the same fingerprint

### EREP-B6 The JSON report is dated

WHEN a report is made THE harness SHALL record in the JSON report the date on which it is made.

- GIVEN a report made on 3 June WHEN its file is read THEN it holds that date

### EREP-B7 The JSON report keeps a case's own fields

WHEN the cases have run THE harness SHALL give in the JSON report, for each case, its `must_pass`, `covers` and `judge` as the case holds them (EVAL-B38).

- GIVEN a must-pass case with two notes for a judge WHEN the report file is read THEN its result has `must_pass` true and the two notes
- GIVEN a case with none of the three fields WHEN the report file is read THEN its result has `must_pass` false, covers nothing and has no note

### EREP-B8 The JSON report says what each run was given

WHEN a run is put in the JSON report THE harness SHALL give as `question` and `earlier` the case's question and earlier exchanges and as `asked_at` the local date and time that the function says its agent was told (EVAL-B13), or null.

- GIVEN a case with two earlier exchanges WHEN the report file is read THEN each of its runs holds the question and both exchanges, the oldest first
- GIVEN a function that says nothing of a date and time WHEN the report file is read THEN `asked_at` is null

### EREP-B9 The JSON report says what each run did

WHEN the function under test has returned a result for a run THE harness SHALL give in the JSON report that run's `answer`, its spoken part where the function gives one and, under `tool_calls`, each call's `name`, `arguments` and `result`, with a null `result` where the function gave none.

- GIVEN a run with one tool call whose result the function gives WHEN the report file is read THEN `tool_calls` holds its name, arguments and result
- GIVEN a function that gives no result for a call WHEN the report file is read THEN that call's `result` is null
- GIVEN a function that gives a spoken part that differs from its answer WHEN the report file is read THEN the run holds both

### EREP-B10 Each code check of a run is a score

WHEN a run's result is checked THE harness SHALL give under the run's `scores` in the JSON report one score for each item of the case's `expect` list and for each check of every answer (EVAL-B15): `name` its kind (EVAL-B2) or the check's name, `annotator_kind` `CODE`, `score` 1 or 0 as it held or not, `label` `pass` or `fail`, and an empty mapping `metadata`.

- GIVEN a case with `contains` and `max_words` and an answer that meets the first alone WHEN the report file is read THEN the run's `scores` are `contains` with 1 and `pass`, and `max_words` with 0 and `fail`
- GIVEN a case with two `contains` expectations WHEN the report file is read THEN the run holds a score named `contains` for each
- GIVEN a case with one `any_of` item of two alternatives WHEN the report file is read THEN the run holds one score for it, named `any_of`, and none for the expectations inside

### EREP-B11 A failed check's score says why

WHEN an expectation of a run did not hold, or a check of every answer failed, THE harness SHALL give as the `explanation` of its score what was expected and what was seen.

- GIVEN `contains: rain` and the answer `Sunny.` WHEN the report file is read THEN that score's explanation holds the expected text and the answer
- GIVEN an expectation that held WHEN the report file is read THEN its score has no explanation

### EREP-B20 The report says what each alternative lacked

WHEN a list of alternatives (EVAL-B47) did not hold in a run THE harness SHALL give, in the run's reason for it (EVAL-B20) and in its score's explanation (EREP-B11), for each alternative, told apart by its number in the list from 1, every expectation of that alternative that did not hold, with what was expected and what was seen.

- GIVEN the alternatives `contains: rain` and `handed_over: true` WHEN the run was not handed over and answered `Sunny.` THEN both numbers are given, the first with the answer and the second with the lack of a hand-over
- GIVEN an alternative with two expectations of which the answer meets one WHEN the report is made THEN of that alternative it gives the other alone

### EREP-B12 Scores that others add are read

WHEN a JSON report holds a score of `annotator_kind` `LLM` or `HUMAN`, its `score` from 0 to 1 or null for one that cannot tell, THE harness SHALL read the report with that score, every run and case keeping the pass mark that its code checks gave.

- GIVEN a passed run to whose scores one of kind `LLM` with a score of 0 was added WHEN the report file is read THEN the run is still passed
- GIVEN an added score of kind `HUMAN` whose `score` is null WHEN the report file is read THEN the report is accepted

### EREP-B13 A run that raised has no answer and no score

WHEN the function under test raised an error in a run THE harness SHALL give that run in the JSON report with a null `answer`, a null `asked_at` and empty lists of `tool_calls` and `scores`.

- GIVEN a function that raises WHEN the report file is read THEN the run holds its question and the error (EVAL-B20), and no answer, tool call or score

### EREP-B19 The report marks a run whose model could not be asked

WHEN a run failed because a request to the model got no answer of the model, the request having failed, run out of time or been answered with an error status, THE harness SHALL say for that run, in the text report and in the JSON report, that the model could not be asked.

- GIVEN a refused key, a failed connection, a time-out, a rate limit, an overload or another error status that ends a run, or a run whose time ran out while a request waited, WHEN the report is made THEN the run is marked
- GIVEN a run stopped at a limit of the function under test, or one that returns an answer after a request that failed, WHEN the report is made THEN it is not marked

### EREP-B14 The report says that the evaluation stopped

WHEN the harness has stopped at the cost limit (EVAL-B40) THE harness SHALL say in the text report and in the JSON report that the evaluation stopped at its limit.

- GIVEN an evaluation that stopped with runs still due WHEN its report is read THEN it says that it stopped at the cost limit
- GIVEN an evaluation whose last run reached the limit, with no run still due, WHEN its report is read THEN it does not say that it stopped

### EVAL-B32 The report gives the tokens and their cost

WHEN a report is made THE harness SHALL give the sum of the input tokens, cached ones included, and the sum of the output tokens of the runs that state them and, when the caller gives a price for each of their model calls, that of the model the call names or else of the model stated (EVAL-B31), their cost in US dollars; in a report without a run that states them, each is given as not known.

- GIVEN two runs of 1,000 input and 100 output tokens each and a price of $0.10 and $0.50 per million WHEN the report is made THEN it gives 2,000 and 200 tokens and a cost of $0.0003
- GIVEN no price WHEN the report is made THEN it gives the tokens and no cost
- GIVEN a report file without tokens WHEN it is read for a comparison THEN it is accepted

### EVAL-B36 Each model call of a run is priced on its own

WHEN a report's cost is worked out from a price that has higher prices for a long prompt THE harness SHALL count each model call of a run at the prices that the input tokens of that call alone give (JRN-B16).

- GIVEN a run with two model calls of 60,000 input tokens each WHEN the report is made THEN both are counted at the prices for a shorter prompt
- GIVEN a run with one model call of 100,001 input tokens WHEN the report is made THEN it is counted at the prices for a long prompt
- GIVEN an answer function that gives only the totals of a run WHEN the report is made THEN the run is counted as one call of those totals

### EREP-B17 Each call is counted at its own model, with its cache and searches

WHEN a model call of a run states its model, its cache reads and writes or its web searches THE harness SHALL count that call in the cost as JRN-B9 and JRN-B16 count it, at the prices of the call's own model.

- GIVEN a run whose calls used two models of different prices and one web search WHEN the report is made THEN each call is priced at its own model and the search is added
- GIVEN a call that names a model for which the caller gives no price WHEN the report is made THEN it gives the tokens and no cost

### EREP-B18 A failed run's answered calls are counted

WHEN the function under test raised an error in a run and states the model calls that had been answered in it THE harness SHALL count their tokens and cost in the report and toward the cost limit (EVAL-B40).

- GIVEN a run that fails after two answered calls WHEN the report is made THEN their tokens and cost are in its totals
- GIVEN a limit of $1.20 and failed runs whose answered calls cost $0.60 each WHEN six runs are due THEN two are made

### EVAL-B24 A comparison lists the newly failing cases

WHEN two JSON reports are compared, an earlier and a later one, THE harness SHALL list as newly failing each case, matched by its id, that passed in the earlier report and failed in the later.

- GIVEN a case that passed earlier and failed later WHEN the reports are compared THEN it is listed
- GIVEN a case that failed in both WHEN they are compared THEN it is not listed
- GIVEN a failed case that only the later report has WHEN they are compared THEN it is not listed

### EVAL-B25 A comparison lists the newly passing cases

WHEN two JSON reports are compared, an earlier and a later one, THE harness SHALL list as newly passing each case, matched by its id, that failed in the earlier report and passed in the later.

- GIVEN a case that failed earlier and passed later WHEN the reports are compared THEN it is listed
- GIVEN a passed case that only the later report has WHEN they are compared THEN it is not listed

### EVAL-B26 A comparison gives the change in median time

WHEN two JSON reports are compared, an earlier and a later one, THE harness SHALL give the later report's median time minus the earlier report's median time, in seconds.

- GIVEN medians of 2 seconds earlier and 3 seconds later WHEN they are compared THEN the change is +1 second

### EVAL-B27 The verdict is a pass or a failure

WHEN the caller asks for the verdict on a report, with a threshold from 0 to 1 and with or without a comparison, THE harness SHALL return a failure when the share of cases passed is below the threshold or the comparison lists a newly failing case, and a pass otherwise.

- GIVEN a share of 0.75, a threshold of 0.75 and no comparison WHEN the verdict is asked THEN it is a pass
- GIVEN a share of 0.5 and a threshold of 0.75 WHEN the verdict is asked THEN it is a failure
- GIVEN a share above the threshold and a comparison that lists a newly failing case WHEN the verdict is asked THEN it is a failure

### EREP-B15 A report may lack parts

WHEN a report file that holds what EVAL-B19, EVAL-B20, EVAL-B21 and EVAL-B22 report is read THE harness SHALL accept it whether or not it holds any other part of a report, taking each part that it lacks as not known.

- GIVEN a file with results and times alone in which case `a` passed WHEN it is compared with a later report in which `a` failed THEN `a` is listed as newly failing (EVAL-B24)
- GIVEN a file that also names a model and gives tokens, and holds no score of any run, WHEN it is read THEN it is accepted
- GIVEN a file with results and times alone, a median time among them, WHEN it is compared with a later report THEN the change in median time is given (EVAL-B26)

### EREP-B16 Report files are kept out of the repository

WHEN a file is written under `evals/reports/` THE repository SHALL have git ignore it.

- GIVEN a report written under `evals/reports/` WHEN the changes of the repository are listed THEN the file is not among them

### EREP-B21 Writing a report replaces the file

WHEN a report is written to a path that already holds a file THE harness SHALL replace that file's content with the report.

- GIVEN a file with other text at the path WHEN the report is written there THEN the file reads as that report

### EREP-B22 Scores that others add change no verdict

WHEN a JSON report holds scores of `annotator_kind` `LLM` or `HUMAN` THE harness SHALL reach on it the verdict (EVAL-B27), with or without a comparison, that it reaches without those scores.

- GIVEN a report whose share is at the threshold, to whose runs `LLM` scores of 0 were added, WHEN the verdict is asked THEN it is a pass
- GIVEN an earlier and a later report that differ only in such scores WHEN they are compared THEN no case is newly failing

## Acceptance criteria

- EVAL-AC19 (EVAL-B19): A case with 4 runs of which 3 passed is reported as failed with a share of runs passed of 0.75
- EVAL-AC20 (EVAL-B20): The report of a failed run gives each expectation that did not hold with what was expected and what was seen, or the error raised
- EVAL-AC21 (EVAL-B21): With 3 of 4 cases passed the report gives 0.75 as the share of cases passed
- EVAL-AC22 (EVAL-B22): The report's median and 95th percentile are those of the times of the runs for which the function returned
- EVAL-AC23 (EVAL-B23): The text report and the JSON file give the same cases, reasons, share of cases passed and times
- EVAL-AC31 (EVAL-B31): The JSON report made with a stated model and instructions holds that model's name and a fingerprint that is the same for the same instructions and different for instructions that differ
- EREP-AC1 (EREP-B1): The JSON report of a case file that names a suite holds that name as `suite`, and that of a file that names none holds none
- EREP-AC2 (EREP-B2): `prompts` maps each stated prompt's name to the SHA-256 of its text, and a change of one character changes that value
- EREP-AC3 (EREP-B3): `models` maps each stated setting's name to the model's name
- EREP-AC4 (EREP-B4): The fingerprint of the cases is the same for files that differ only in a comment, and differs after a change to a question, an expectation, `runs` or `must_pass` of a case
- EREP-AC5 (EREP-B5): The fingerprint of the tools differs after a change to a tool's name, description or arguments, or to the declaration of a tool that the provider runs, and is the same for the same tools
- EREP-AC6 (EREP-B6): The JSON report holds the date on which it was made
- EREP-AC7 (EREP-B7): Each case result of the JSON report holds `must_pass`, `covers` and `judge` as its case has them
- EREP-AC8 (EREP-B8): Each run of the JSON report holds the case's `question` and `earlier`, and `asked_at` as the function gave it or null
- EREP-AC9 (EREP-B9): Each run that returned a result holds its `answer` and its `tool_calls` with name, arguments and result, a result that the function did not give being null
- EREP-AC10 (EREP-B10, EREP-B11): Each item of a case's `expect` list gives one score of kind `CODE` in a run, 1 and `pass` without an explanation when it held, 0 and `fail` with one when it did not
- EREP-AC11 (EREP-B12): A saved report to which scores of kind `LLM` and `HUMAN` were added, one of them null, is read with every pass mark unchanged
- EREP-AC12 (EREP-B13): A run whose function raised holds its question and error, a null answer and no tool call and no score
- EREP-AC13 (EREP-B14): The text and the JSON report of an evaluation that stopped at its limit say so, and those of one that made every run that was due do not
- EVAL-AC32 (EVAL-B32): The text report and the JSON file give the sums of the runs' input and output tokens and, with a price, their cost, and a report without them can still be read
- EVAL-AC37 (EVAL-B36): With a price that has higher prices for a long prompt, the report's cost counts a model call of 100,001 input tokens at the higher prices and two calls of 60,000 at the others
- EVAL-AC24 (EVAL-B24): Of two compared reports, the newly failing list holds the case that passed earlier and failed later, and no other
- EVAL-AC25 (EVAL-B25): The newly passing list holds the case that failed earlier and passed later, and no other
- EVAL-AC26 (EVAL-B26): For medians of 2 seconds and then 3 seconds the change in median time is +1 second
- EVAL-AC27 (EVAL-B27): The verdict is a failure below the threshold or with a newly failing case, and a pass at the threshold with none
- EREP-AC14 (EREP-B15): A report file with results and times, with or without other parts such as a model's name and tokens, is read and compared, its pass marks and its median used
- EREP-AC15 (EREP-B16): Git lists no file written under `evals/reports/` as a change of the repository
- EREP-AC16 (EREP-B17): The cost of a report with calls of two models, a cached input and a web search is that of each call at its model's prices plus the search, and with one model unpriced no cost is given
- EREP-AC17 (EREP-B18): The answered calls of a failed run are in the report's tokens and cost, and they count toward the cost limit
- EREP-AC18 (EREP-B19): A run ended by a failed model request is marked in both forms of the report, and one ended by a limit or answered despite a failed request is not
- EREP-AC19 (EREP-B10, EREP-B20): A failed list of alternatives gives one score named `any_of`, and its explanation, like the run's reasons in the text report, gives for each alternative, by number, each expectation that did not hold with what was expected and seen
- EREP-AC20 (EREP-B21): A report written to a path that holds another file is what that path then holds
- EREP-AC21 (EREP-B22): A report's verdict, alone or against an earlier report, is the same with and without scores of kinds `LLM` and `HUMAN`
