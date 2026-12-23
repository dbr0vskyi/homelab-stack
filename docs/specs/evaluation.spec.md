# Evaluation

## Purpose

The evaluation harness measures how a function that answers questions behaves on golden cases, so that a change to a prompt, a model or a tool can be judged before it is kept. A golden case is a question with expectations about the answer, the tool calls it leads to and whether it is handed over. A run is one call of the function under test with a case's question. The harness checks every run with plain code, reports what passed and how long the runs took, compares two reports and gives a pass or fail verdict.

## Depends on

- `conversation-memory.spec.md`: what an earlier exchange holds
- `question-journal.spec.md`: when the higher prices of a long prompt apply
- Outside: YAML, the format of a case file
- Outside: Python's regular expression syntax, in which a pattern is written
- Outside: JSON, the format of a report file

## Behaviours

### EVAL-B1 A case file holds cases

WHEN a case file is loaded THE harness SHALL take as its cases the items of the list under its key `cases`, at least one, each with an `id` and a `question`, both text, and a list under `expect` of at least one expectation, no two cases sharing an `id`.

- GIVEN a file whose list holds two items, each with its own `id`, a `question` and one expectation WHEN it is loaded THEN the harness has those two cases
- GIVEN a file whose list is empty WHEN it is loaded THEN it is refused

### EVAL-B2 Each item of the list is one expectation

WHEN a case's `expect` list is read THE harness SHALL take each item as one expectation of one kind, named by its key: `tool_call`, which may have the key `args` beside it, or `no_tool_call`, `contains`, `not_contains`, `matches`, `max_words` or `handed_over`.

- GIVEN an item with both `contains` and `max_words` WHEN the file is loaded THEN it is refused
- GIVEN two items with `contains` in one case WHEN a run is checked THEN each of the two is checked on its own

### EVAL-B3 A file that breaks the format is refused before any case runs

WHEN a case file has an unknown field, a repeated id, a case without an expectation or anything else that breaks its format THE harness SHALL refuse the whole file before any case runs, with a message that names the problem and, where it lies in a case, that case by its id or else its position.

- GIVEN a file whose second case has a field that the format does not have WHEN it is loaded THEN no case runs and the message names that case and the field
- GIVEN a file in which two cases have the same id and a third has an unknown field WHEN it is loaded THEN it is refused and the message names the id and the field
- GIVEN a case whose `expect` list is empty WHEN its file is loaded THEN it is refused and the message names that case

### EVAL-B33 A case may list earlier exchanges

WHEN a case of a case file has the field `earlier` THE harness SHALL take each item of its list, with a `question` and an `answer`, both text, as one exchange (CONV-B1) that came before the case's question, the oldest first.

- GIVEN a case whose `earlier` lists two items WHEN the file is loaded THEN the case holds those two exchanges in the order written
- GIVEN a case without `earlier` WHEN the file is loaded THEN the case holds no earlier exchange
- GIVEN an item of `earlier` that has no `answer`, or a field other than `question` and `answer`, WHEN the file is loaded THEN it is refused and the message names that case (EVAL-B3)

### EVAL-B4 Text is compared without regard to letter case or Polish diacritics

WHEN the harness compares a text that a case expects with a text of a run's answer or tool call argument THE harness SHALL treat two letters as the same when they differ in nothing but letter case and the marks of the Polish letters `ą`, `ć`, `ę`, `ł`, `ń`, `ó`, `ś`, `ź` and `ż`, so that `ź`, `ż` and `z` are one letter.

- GIVEN a case that expects `swietych` WHEN the run's text holds `Świętych` THEN the two match
- GIVEN a case that expects `zrodlo` WHEN the run's text holds `Źródło` THEN the two match
- GIVEN a case that expects `cafe` WHEN the run's text is `café` THEN they differ

### EVAL-B5 A tool call is expected by name and arguments

WHEN a case expects `tool_call` with the name of a tool THE harness SHALL count that expectation as held exactly when the run made a call of exactly that name that has every argument listed under `args`, by its exact name, with an accepted value, whatever other arguments the call has.

- GIVEN `tool_call: weather` with `args` `city: Lodz` WHEN the run calls `weather` with `city` `Łódź` and `days` 2 THEN it holds
- GIVEN the same expectation WHEN the run calls `weather` with `city` `Gdynia` THEN it does not hold
- GIVEN `tool_call: weather` without `args` WHEN the run calls `clock` and then `weather` THEN it holds

### EVAL-B6 An expected argument gives its accepted values

WHEN the harness checks an argument of an expected call THE harness SHALL accept the call's value exactly when it equals one of the accepted values: the items when the expected argument is written as a list, and otherwise the value written.

- GIVEN `days: [1, "1"]` WHEN the call's `days` is the text `"1"` THEN it is accepted
- GIVEN `days: 1` WHEN the call's `days` is the text `"1"` THEN it is not accepted
- GIVEN `cities: [[Lodz, Gdynia]]` WHEN the call's `cities` is the list of `Lodz` and `Gdynia` THEN it is accepted

### EVAL-B7 Values of different kinds are never equal

WHEN the harness tests whether a call's value equals an accepted value THE harness SHALL find them equal exactly when both are of one kind (text, number, boolean, null, list or mapping) and equal: text as EVAL-B4 compares it, numbers by value, lists item by item in order, mappings with exactly the same keys and equal values.

- GIVEN the accepted value `true` WHEN the call's value is the number 1 THEN they are not equal
- GIVEN the accepted value 1 WHEN the call's value is 1.0 THEN they are equal
- GIVEN the accepted value is the list of the text `Lodz` WHEN the call's value is the list of the text `łódź` THEN they are equal

### EVAL-B8 No tool call is expected

WHEN a case expects `no_tool_call`, whose only value is `true`, THE harness SHALL count that expectation as held exactly when the run made no tool call.

- GIVEN `no_tool_call: true` WHEN the run calls any tool THEN it does not hold
- GIVEN `no_tool_call: true` WHEN the run calls no tool THEN it holds

### EVAL-B34 A question is expected to be handed over or not

WHEN a case expects `handed_over` with `true` or `false` THE harness SHALL count that expectation as held exactly when whether the run was handed over (EVAL-B13) equals that value.

- GIVEN `handed_over: true` WHEN the run was handed over THEN it holds, and WHEN it was not THEN it does not hold
- GIVEN `handed_over: false` WHEN the run was handed over THEN it does not hold
- GIVEN `handed_over: maybe` WHEN the file is loaded THEN it is refused (EVAL-B3)

### EVAL-B35 A case cannot demand both

WHEN a case expects `handed_over` both as `true` and as `false` THE harness SHALL refuse the whole file before any case runs (EVAL-B3).

- GIVEN such a case WHEN the file is loaded THEN no case runs and the message names that case

### EVAL-B9 The answer holds a text

WHEN a case expects `contains` with a text THE harness SHALL count that expectation as held exactly when the run's answer holds that text somewhere, also inside a longer word.

- GIVEN `contains: rain` WHEN the answer is `Rainy all day.` THEN it holds
- GIVEN `contains: snow` WHEN the answer is `Rainy all day.` THEN it does not hold

### EVAL-B10 The answer lacks a text

WHEN a case expects `not_contains` with a text THE harness SHALL count that expectation as held exactly when the run's answer holds that text nowhere, not even inside a longer word.

- GIVEN `not_contains: sorry` WHEN the answer is `Sorry, I cannot tell.` THEN it does not hold
- GIVEN `not_contains: sorry` WHEN the answer is `It is noon.` THEN it holds

### EVAL-B11 The answer matches a pattern

WHEN a case expects `matches` with a pattern, a regular expression in Python's syntax, THE harness SHALL count that expectation as held exactly when the pattern matches somewhere in the run's answer, letter case and Polish diacritics being disregarded as EVAL-B4 says.

- GIVEN `matches: '\d+ degrees'` WHEN the answer is `It is 5 degrees.` THEN it holds
- GIVEN `matches: '^warm'` WHEN the answer is `Very warm today.` THEN it does not hold
- GIVEN `matches: '('`, which is not a regular expression, WHEN the file is loaded THEN it is refused

### EVAL-B12 The answer stays within a number of words

WHEN a case expects `max_words` with a whole number of at least 1 THE harness SHALL count that expectation as held exactly when the run's answer has at most that many words, a word being an unbroken run of characters without white space.

- GIVEN `max_words: 3` WHEN the answer is `In five minutes.` THEN it holds
- GIVEN `max_words: 3` WHEN the answer is `In five more minutes.` THEN it does not hold

### EVAL-B13 Each run comes from the function under test

WHEN a run is made THE harness SHALL take its answer text, its tool calls, each with a name and arguments, whether it was handed over and its time taken in seconds from what the function under test, given by the caller, returns for the case's question and its earlier exchanges (EVAL-B33).

- GIVEN a function that returns a fixed answer and calls no model WHEN a case runs THEN the run is checked against that answer
- GIVEN a function that returns at once and reports 2 seconds WHEN a case runs THEN the run's time is 2 seconds
- GIVEN a case with two earlier exchanges WHEN it runs THEN the function under test is given those two, in the order written, with the question

### EVAL-B14 A case runs as often as it says

WHEN a case is run THE harness SHALL make the number of runs that its `runs` gives, a whole number of at least 1, or one run when the case has no `runs`.

- GIVEN `runs: 3` WHEN the case runs THEN the function under test is called three times with its question
- GIVEN a case without `runs` WHEN it runs THEN the function under test is called once

### EVAL-B15 A run passes only when every expectation holds

WHEN the function under test returns a result for a run THE harness SHALL count the run as passed exactly when every expectation of its case holds.

- GIVEN a case with `contains: noon` and `max_words: 2` WHEN the answer is `It is noon.` THEN the run fails
- GIVEN the same case WHEN the answer is `Noon.` THEN the run passes

### EVAL-B16 A case passes only when every run passes

WHEN all runs of a case have ended THE harness SHALL count the case as passed exactly when every one of them passed.

- GIVEN a case with 3 runs WHEN all 3 pass THEN the case passed
- GIVEN a case with 3 runs WHEN 2 pass and 1 fails THEN the case failed

### EVAL-B17 An error fails its run

WHEN the function under test raises an error in a run THE harness SHALL count that run as failed with that error.

- GIVEN a function that raises for a case's question WHEN the case runs THEN the case failed and its failed run holds that error

### EVAL-B18 An error does not stop the other runs

WHEN a run fails with an error THE harness SHALL still make every remaining run of that case and of every other case.

- GIVEN two cases and a function that raises for the first question WHEN the cases run THEN the second case is run and checked
- GIVEN a case with 2 runs of which the first raises WHEN it runs THEN the second run is made

### EVAL-B19 The report gives each case's result

WHEN the cases have run THE harness SHALL report for each case its id, whether it passed and the share of its runs that passed, from 0 to 1.

- GIVEN a case with 4 runs of which 3 passed WHEN the report is made THEN it gives the case as failed with a share of 0.75

### EVAL-B20 The report says why a run failed

WHEN a run failed THE harness SHALL report why: each expectation that did not hold, with what was expected and what was seen, or the error that the function under test raised.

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

### EVAL-B30 A run without cases is refused

WHEN the caller asks to run an empty list of cases THE harness SHALL refuse it with an error that says there is no case to run.

- GIVEN a caller that filters the loaded cases down to none WHEN it runs them THEN it gets that error and no report

### EVAL-B32 The report gives the tokens and their cost

WHEN a report is made THE harness SHALL give the sum of the input tokens and the sum of the output tokens of the runs whose result states them and, when the caller gives the model's price, their cost in US dollars; in a report without a run that states them, each is given as not known.

- GIVEN two runs of 1,000 input and 100 output tokens each and a price of $0.10 and $0.50 per million WHEN the report is made THEN it gives 2,000 and 200 tokens and a cost of $0.0003
- GIVEN no price WHEN the report is made THEN it gives the tokens and no cost
- GIVEN a report file from before the tokens were given WHEN it is read for a comparison THEN it is accepted

### EVAL-B36 Each model call of a run is priced on its own

WHEN a report's cost is worked out from a price that has higher prices for a long prompt THE harness SHALL count each model call of a run at the prices that the input tokens of that call alone give (JRN-B16).

- GIVEN a run with two model calls of 60,000 input tokens each WHEN the report is made THEN both are counted at the prices for a shorter prompt
- GIVEN a run with one model call of 100,001 input tokens WHEN the report is made THEN it is counted at the prices for a long prompt
- GIVEN an answer function that gives only the totals of a run WHEN the report is made THEN the run is counted as one call of those totals

### EVAL-B28 The repository holds a sample case file

WHEN the sample case file is read THE repository SHALL hold in it at least three cases that together use every kind of expectation that EVAL-B2 lists.

- GIVEN the sample case file WHEN the harness loads it THEN it is accepted
- GIVEN the same file WHEN its expectations are listed THEN `tool_call`, `no_tool_call`, `contains`, `not_contains`, `matches`, `max_words` and `handed_over` each appear

### EVAL-B29 The repository explains how to add a case

WHEN the page on adding a case is read THE repository SHALL give in it, for a person learning Python, the steps to add a case to a case file, an example of a case with earlier exchanges and the reason tool calls are checked by code and not by a model.

- GIVEN the repository WHEN the page on adding a case is read THEN it shows the steps to add a case and says why code, not a model, checks a tool call
- GIVEN the same page WHEN it is read THEN it explains the field `earlier` of a case and shows an example of it

## Acceptance criteria

- EVAL-AC1 (EVAL-B1): A case file with two cases, each with its own id, a question and an expectation, loads as two cases
- EVAL-AC2 (EVAL-B2): A case holding one item of each kind loads with seven expectations
- EVAL-AC3 (EVAL-B2, EVAL-B3): A file with an item that names two kinds is refused
- EVAL-AC4 (EVAL-B3): A file with an unknown field, a repeated id or a case without an expectation is refused with a message that names the case and the problem, without one call of the function under test
- EVAL-AC5 (EVAL-B4): The expected text `swietych` matches `Świętych` both in the answer and in a tool call argument
- EVAL-AC6 (EVAL-B5): A `tool_call` expectation holds for a call of that name with every expected argument among others, and not for a call that lacks one or has a different value
- EVAL-AC7 (EVAL-B6): An argument given as a list of accepted values accepts each of them and no other value, and a single value accepts only itself
- EVAL-AC8 (EVAL-B7): The number 1 equals neither the text "1" nor `true`, and two lists are equal when their items are equal in order, text in them compared as EVAL-B4 says
- EVAL-AC9 (EVAL-B8): `no_tool_call: true` holds for a run without a tool call and not for a run with one
- EVAL-AC10 (EVAL-B9, EVAL-B10): For the answer `Rainy all day.`, `contains: rain` holds and `not_contains: rain` does not hold
- EVAL-AC11 (EVAL-B11): `matches: '\d+'` holds for an answer with a number in its middle and not for an answer without a number
- EVAL-AC12 (EVAL-B3, EVAL-B11): A file whose `matches` is not a regular expression is refused before any case runs
- EVAL-AC13 (EVAL-B12): `max_words: 3` holds for an answer of three words and not for one of four
- EVAL-AC14 (EVAL-B13): A run against a function that returns a fixed answer and reports 2 seconds is checked against that answer and has 2 seconds as its time
- EVAL-AC15 (EVAL-B14): A case with `runs: 3` calls the function under test three times, and a case without `runs` once
- EVAL-AC16 (EVAL-B15): A run with one expectation that does not hold fails, whatever the others do
- EVAL-AC17 (EVAL-B16): A case with 3 runs of which 1 fails is failed
- EVAL-AC18 (EVAL-B17, EVAL-B18): With a function that raises for one case, that case is failed with the error and the other case is still checked
- EVAL-AC19 (EVAL-B19): A case with 4 runs of which 3 passed is reported as failed with a share of runs passed of 0.75
- EVAL-AC20 (EVAL-B20): The report of a failed run gives each expectation that did not hold with what was expected and what was seen, or the error raised
- EVAL-AC21 (EVAL-B21): With 3 of 4 cases passed the report gives 0.75 as the share of cases passed
- EVAL-AC22 (EVAL-B22): The report's median and 95th percentile are those of the times of the runs for which the function returned
- EVAL-AC23 (EVAL-B23): The text report and the JSON file give the same cases, reasons, share of cases passed and times
- EVAL-AC24 (EVAL-B24): Of two compared reports, the newly failing list holds the case that passed earlier and failed later, and no other
- EVAL-AC25 (EVAL-B25): The newly passing list holds the case that failed earlier and passed later, and no other
- EVAL-AC26 (EVAL-B26): For medians of 2 seconds and then 3 seconds the change in median time is +1 second
- EVAL-AC27 (EVAL-B27): The verdict is a failure below the threshold or with a newly failing case, and a pass at the threshold with none
- EVAL-AC28 (EVAL-B28): The sample case file loads without error, holds at least three cases and uses every kind of expectation
- EVAL-AC29 (EVAL-B29): The page on adding a case gives the steps to add one, explains the field `earlier` with an example and says why code checks tool calls
- EVAL-AC30 (EVAL-B30): Running an empty list of cases raises an error that says there is no case to run
- EVAL-AC31 (EVAL-B31): The JSON report made with a stated model and instructions holds that model's name and a fingerprint that is the same for the same instructions and different for instructions that differ
- EVAL-AC32 (EVAL-B32): The text report and the JSON file give the sums of the runs' input and output tokens and, with a price, their cost, and a report without them can still be read
- EVAL-AC33 (EVAL-B33): A case that lists `earlier` exchanges loads them in the order written, and a file with an item that lacks a `question` or an `answer` or has another field is refused before any case runs, with a message that names the case
- EVAL-AC34 (EVAL-B13): The function under test is given a case's earlier exchanges in the order written, and none for a case without them
- EVAL-AC35 (EVAL-B13, EVAL-B34): `handed_over: true` holds for a run that the function reports as handed over and not for one it does not, and `handed_over: false` the other way round
- EVAL-AC36 (EVAL-B35): A case file with a case that expects `handed_over` both as `true` and as `false` is refused before any case runs, with a message that names the case
- EVAL-AC37 (EVAL-B36): With a price that has higher prices for a long prompt, the report's cost counts a model call of 100,001 input tokens at the higher prices and two calls of 60,000 at the others
