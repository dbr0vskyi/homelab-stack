# Evaluation

## Purpose

The evaluation harness measures how a function that answers questions behaves on golden cases, so that a change to a prompt, a model or a tool can be judged before it is kept. A golden case is a question with expectations about the answer, the tool calls it leads to, what it leaves stored and whether it is handed over. A run is one call of the function under test with a case's question. A suite is a case file with a name. The harness runs the cases, checks every run with plain code and keeps what a set of runs costs within a limit.

## Depends on

- `conversation-memory.spec.md`: what an earlier exchange holds
- `evaluation-report.spec.md`: what the report gives of a case and what a run costs
- `evaluation-state.spec.md`: the expectations on what is stored after a run
- `brain-web-addresses.spec.md`: what an address is
- Outside: YAML, the format of a case file
- Outside: Python's regular expression syntax, in which a pattern is written

## Does not own

- What a report holds, how two reports are compared and how the verdict is reached: `evaluation-report.spec.md`
- The accepted score of a suite and the merge check: `evaluation-scores.spec.md`
- The command that runs a suite against the text agent: `agent-evaluation.spec.md`

## Behaviours

### EVAL-B1 A case file holds cases

WHEN a case file is loaded THE harness SHALL take as its cases the items of the list under its key `cases`, at least one, each with an `id` and a `question`, both text, and a list under `expect` of at least one expectation, no two cases sharing an `id`.

- GIVEN a file whose list holds two items, each with its own `id`, a `question` and one expectation WHEN it is loaded THEN the harness has those two cases
- GIVEN a file whose list is empty WHEN it is loaded THEN it is refused

### EVAL-B2 Each item of the list is one expectation

WHEN a case's `expect` list is read THE harness SHALL take each item as one expectation of one kind, named by its key: `tool_call`, `every_call`, `no_tool_call`, `contains`, `not_contains`, `matches`, `not_matches`, `max_words`, `handed_over`, `any_of`, `reminder`, `reminder_count`, `task_started`, `started_task_count`, `task_cancelled`, `task_left` or `researcher_asked`.

- GIVEN an item with both `contains` and `max_words` WHEN the file is loaded THEN it is refused
- GIVEN two items with `contains` in one case WHEN a run is checked THEN each of the two is checked on its own
- GIVEN an item `tool_call` or `every_call` with `args` beside it, or `contains` with `part` (EVAL-B44), WHEN the file is loaded THEN it is one expectation, and the last seven kinds are judged as `evaluation-state.spec.md` says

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

### EVAL-B37 A case file can name its suite and its prompts

WHEN a case file has, beside `cases`, the key `suite` with a text or the key `prompts` with a list of texts THE harness SHALL take the first as the name of the file's suite and the second as the names of the prompts that its cases measure.

- GIVEN a file with `suite: travel`, `prompts: [travel-agent]` and `cases` WHEN it is loaded THEN the harness has the suite `travel`, that one prompt name and the cases
- GIVEN a file with `cases` alone WHEN it is loaded THEN it loads with no suite and no prompt name
- GIVEN a file with `suite: 3` WHEN it is loaded THEN it is refused (EVAL-B3)

### EVAL-B38 A case can say how it counts and what a judge should know

WHEN a case of a case file has `must_pass` with true or false, `covers` with a text or `judge` with a list of texts THE harness SHALL keep them with the case as whether it must pass, what it covers and notes for a judge of its answers, none of which a check of a run reads.

- GIVEN a case with all three WHEN its file is loaded THEN the case holds the three as written
- GIVEN a case with none of them WHEN its file is loaded THEN it is not must-pass, covers nothing and has no note
- GIVEN a case whose `judge` is one text or whose `covers` is a list WHEN its file is loaded THEN it is refused and the message names that case (EVAL-B3)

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

### EVAL-B50 Every call of a tool has the expected arguments

WHEN a case expects `every_call` with the name of a tool and, under `args`, at least one argument THE harness SHALL count that expectation as held exactly when every call of exactly that name that the run made has every listed argument, by its exact name, with an accepted value (EVAL-B6), whatever other arguments the call has.

- GIVEN `every_call: weather` with `args` `city: Lodz` WHEN the run calls `clock` and, twice, `weather` with `city` `Łódź` THEN it holds, as it does when the run calls no `weather`
- GIVEN the same expectation WHEN the run calls `weather` for `Łódź` and also for `Gdynia`, or once without `city`, THEN it does not hold
- GIVEN `every_call` with no argument under `args` WHEN the file is loaded THEN it is refused (EVAL-B3)

### EVAL-B34 A question is expected to be handed over or not

WHEN a case expects `handed_over` with `true` or `false` THE harness SHALL count that expectation as held exactly when whether the run was handed over (EVAL-B13) equals that value.

- GIVEN `handed_over: true` WHEN the run was handed over THEN it holds, and WHEN it was not THEN it does not hold
- GIVEN `handed_over: false` WHEN the run was handed over THEN it does not hold
- GIVEN `handed_over: maybe` WHEN the file is loaded THEN it is refused (EVAL-B3)

### EVAL-B35 A case cannot demand both

WHEN the expectations that a case lists outside every `any_of`, alone or together with those of one alternative (EVAL-B47), hold `handed_over` both as `true` and as `false` THE harness SHALL refuse the whole file before any case runs (EVAL-B3).

- GIVEN a case whose own list holds both WHEN the file is loaded THEN no case runs and the message names that case
- GIVEN `handed_over: false` in the case's own list and `handed_over: true` in one alternative WHEN the file is loaded THEN it is refused
- GIVEN `handed_over: true` in one alternative and `handed_over: false` in another WHEN the file is loaded THEN it is accepted

### EVAL-B47 One alternative is enough

WHEN a case expects `any_of`, a list of at least one alternative, each a list of at least one expectation written as an item of `expect` is (EVAL-B2), of any kind but `any_of`, THE harness SHALL count it as held exactly when every expectation of at least one alternative holds.

- GIVEN the alternatives `contains: rain` and `handed_over: true` WHEN the run was handed over THEN it holds, whatever the answer says
- GIVEN one alternative, of `contains: "?"` and `no_tool_call: true`, WHEN the answer holds `?` and the run made a tool call THEN it does not hold
- GIVEN an empty list of alternatives, or an alternative with no expectation, WHEN the file is loaded THEN it is refused (EVAL-B3)

### EVAL-B48 Alternatives hold no alternatives

WHEN an alternative holds an `any_of` item THE harness SHALL refuse the whole file before any case runs (EVAL-B3), with a message that says that an alternative cannot hold `any_of`.

- GIVEN `any_of` within an alternative WHEN the file is loaded THEN no case runs and the message names that case and says so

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

### EVAL-B43 The answer does not match a pattern

WHEN a case expects `not_matches` with a pattern (EVAL-B11) THE harness SHALL count that expectation as held exactly when the pattern matches nowhere in the run's answer, compared as EVAL-B11 compares.

- GIVEN `not_matches: '\d+ km'` WHEN the answer is `It is 5 km away.` THEN it does not hold
- GIVEN the same WHEN the answer is `I do not know how far it is.` THEN it holds

### EVAL-B44 A text expectation can read the spoken part

WHEN a `contains`, `not_contains`, `matches`, `not_matches` or `max_words` item has `part: spoken` beside it THE harness SHALL check that expectation against the run's spoken part (EVAL-B13) instead of its answer, and count it as not held for a run that has none.

- GIVEN `contains: rain` with `part: spoken` WHEN only the answer holds `rain` and the spoken part does not THEN it does not hold
- GIVEN `not_contains: rain` with `part: spoken` WHEN the run has no spoken part THEN it does not hold

### EVAL-B45 No answer holds a Markdown sign

WHEN a run of a case file that names a suite (EVAL-B37) returns a result THE harness SHALL give that run the check `no_markdown`, which fails for what EVAL-B51 names and where the answer or the spoken part holds `](`, two or more `#` signs after white space and before a space, or a line that begins, after spaces, with `#` signs and a space, with `>` and a space, with `*` and a space, with `|` or with three backticks.

- GIVEN an answer with `see #### Today` within a line WHEN it is checked THEN the check fails
- GIVEN an answer with the line `## Today`, a line that begins `* ` or a code fence WHEN it is checked THEN the check fails
- GIVEN an answer with a list item that starts with `- ` and the text `number #4` within a line WHEN it is checked THEN the check holds

### EVAL-B51 No answer holds words between signs

WHEN a line that `no_markdown` (EVAL-B45) reads holds words between an opening sign and a later closing sign like it, each one to three `*`, one to three `_` or one backtick, THE harness SHALL fail the check, save as EVAL-B52 says.

An opening sign stands at the start of the line or after white space, an opening bracket, an opening or straight quotation mark, a dash or hyphen, a slash, or another opening sign, and is followed directly by a letter, a digit, an opening bracket, a quotation mark, a currency sign, a plus or minus sign, a `#` or another opening sign. A closing sign follows directly a letter, a digit, a closing bracket, a quotation mark, a percent, degree or currency sign, a plus sign, a `#`, one of `. , ; : ! ? …` or another closing sign, or ends an address; it stands at the end of the line or before white space, a closing bracket, a quotation mark, a dash or hyphen, a slash, one of `. , ; : ! ? …` or another closing sign.

- GIVEN `**rain**`, `(*rain*)`, `_rain_`, `**-5 °C**` or `rain` between backticks WHEN it is checked THEN the check fails
- GIVEN `5 * 6`, `(2+3)*(4+5)*(1+1)`, `[3+4]*[5+6]*[7]`, `"*.py" or "*.txt"`, `home/*/logs/*.txt`, `#rain` or a lone `*` WHEN it is checked THEN the check holds

### EVAL-B52 An address and a name of code are no formatting

WHEN a `*`, `_` or backtick stands within an address (`brain-web-addresses.spec.md`), not as one of a pair around the whole of it, or underscores stand inside a word or two on each side of one word, THE harness SHALL not count those signs against `no_markdown`.

- GIVEN `https://example.org/_a_`, `max_words` or `__main__` WHEN it is checked THEN the check holds
- GIVEN `**https://example.org/page**` WHEN it is checked THEN the check fails

### EVAL-B46 No answer says that its run was not finished

WHEN a run of a case file that names a suite (EVAL-B37) returns a result THE harness SHALL give that run the check `finished`, which fails when the answer or the spoken part holds `could not finish` or `was not finished`, compared as EVAL-B4 compares.

- GIVEN the answer `Sorry, I could not finish that.` WHEN it is checked THEN the check fails
- GIVEN a run of a case file that names no suite WHEN its answer holds that sentence THEN no such check is made

### EVAL-B13 Each run comes from the function under test

WHEN a run is made THE harness SHALL take from what the caller's function under test returns for the case's question and earlier exchanges (EVAL-B33) the answer, any spoken part, each tool call's name, arguments and any result, whether the run was handed over, its time in seconds and any local date and time that the function says its agent was told.

- GIVEN a function that returns a fixed answer and calls no model WHEN a case runs THEN the run is checked against that answer
- GIVEN a function that returns at once and reports 2 seconds WHEN a case runs THEN the run's time is 2 seconds
- GIVEN a case with two earlier exchanges WHEN it runs THEN the function under test is given those two, in the order written, with the question

### EVAL-B14 A case runs as often as it says

WHEN a case is run THE harness SHALL make the number of runs that its `runs` gives, a whole number of at least 1, or, when the case has no `runs`, three runs if its file names a suite (EVAL-B37) and one run if it does not.

- GIVEN `runs: 5` WHEN the case runs THEN the function under test is called five times with its question
- GIVEN a case without `runs` in a file that names a suite WHEN it runs THEN the function under test is called three times
- GIVEN a case without `runs` in a file that names no suite WHEN it runs THEN the function under test is called once

### EVAL-B15 A run passes only when every expectation holds

WHEN the function under test returns a result for a run THE harness SHALL count the run as passed exactly when every expectation of its case holds and every check of every answer holds, those of EVAL-B45 and EVAL-B46 and any that the caller adds for its suite.

- GIVEN a case with `contains: noon` and `max_words: 2` WHEN the answer is `It is noon.` THEN the run fails
- GIVEN the same case WHEN the answer is `Noon.` THEN the run passes
- GIVEN the same case in a file that names a suite WHEN the answer is `**Noon.**` THEN the run fails

### EVAL-B16 A case passes only when every run passes

WHEN all runs of a case have ended THE harness SHALL count the case as passed exactly when every one of them passed.

- GIVEN a case with 3 runs WHEN all 3 pass THEN the case passed
- GIVEN a case with 3 runs WHEN 2 pass and 1 fails THEN the case failed

### EVAL-B17 An error fails its run

WHEN the function under test raises an error in a run THE harness SHALL count that run as failed with that error.

- GIVEN a function that raises for a case's question WHEN the case runs THEN the case failed and its failed run holds that error

### EVAL-B18 An error does not stop the other runs

WHEN a run fails with an error THE harness SHALL still make every remaining run of that case and of every other case, unless the cost limit ends the runs (EVAL-B40).

- GIVEN two cases and a function that raises for the first question WHEN the cases run THEN the second case is run and checked
- GIVEN a case with 2 runs of which the first raises WHEN it runs THEN the second run is made

### EVAL-B39 A case that did worse than accepted gets further runs

WHEN the share of a case's runs that passed, once the runs of EVAL-B14 are made, is smaller than the share that the caller gives as accepted for the case THE harness SHALL make 3 more runs of that case.

- GIVEN an accepted share of 1 and a case of 3 runs of which 2 passed WHEN the case runs THEN 3 more runs are made, and its share and pass mark count all 6 (EVAL-B16, EVAL-B19)
- GIVEN an accepted share of 2 of 3 and a case of 3 runs of which 2 passed WHEN it runs THEN no further run is made
- GIVEN a case for which the caller gives no accepted share WHEN it runs and every run fails THEN no further run is made

### EVAL-B40 The cost limit ends the runs

WHEN a run is due and the cost of the runs made (EVAL-B32, EVAL-B36) has reached the limit in US dollars that the caller gives THE harness SHALL start neither that run nor any later one.

- GIVEN runs that cost $0.60 each and a limit of $1.20 WHEN six runs are due THEN two are made
- GIVEN runs that cost $0.60 each and a limit of $1.21 WHEN six runs are due THEN three are made
- GIVEN runs that raise an error and state no model call (EREP-B18) WHEN they are made THEN they add nothing to the cost

### EVAL-B41 A case that did not get its runs did not pass

WHEN the harness has stopped at the cost limit (EVAL-B40) THE harness SHALL count each case that did not get every run due to it as not passed.

- GIVEN a limit reached after the first of a case's 3 runs, which passed, WHEN the report is made THEN the case did not pass
- GIVEN a case of which no run was made WHEN the report is made THEN it is given as not passed, with a share of runs passed of 0 (EVAL-B19)

### EVAL-B30 A run without cases is refused

WHEN the caller asks to run an empty list of cases THE harness SHALL refuse it with an error that says there is no case to run.

- GIVEN a caller that filters the loaded cases down to none WHEN it runs them THEN it gets that error and no report

### EVAL-B28 The repository holds a sample case file

WHEN the sample case file is read THE repository SHALL hold in it at least three cases that together use every kind of expectation that EVAL-B2 lists.

- GIVEN the sample case file WHEN the harness loads it THEN it is accepted
- GIVEN the same file WHEN its expectations are listed THEN each kind that EVAL-B2 lists appears

### EVAL-B29 The repository explains how to add a case

WHEN the page on adding a case is read THE repository SHALL give in it, for a person learning Python, the steps to add a case to a case file, an example of a case with earlier exchanges and the reason tool calls are checked by code and not by a model.

- GIVEN the repository WHEN the page on adding a case is read THEN it shows the steps to add a case and says why code, not a model, checks a tool call
- GIVEN the same page WHEN it is read THEN it explains the field `earlier` of a case and shows an example of it

### EVAL-B42 The page on evaluations explains how cases are judged

WHEN the page on adding a case is read THE repository SHALL explain in it, to a person new to evaluations, what a suite is, why a case judges the result and not the path to it and why a case is run several times, each with a link to a source of the practice.

- GIVEN the page WHEN a reader looks for what a suite is THEN they find it, with a link to a source
- GIVEN the page WHEN a reader looks for why a case runs several times THEN they find the reason, with a link to a source

### EVAL-B49 The page on evaluations explains alternatives

WHEN the page on adding a case is read THE repository SHALL explain in it how a list of alternatives (EVAL-B47) is written and when it holds, with the warning that each alternative added makes a case weaker, because the case then passes more runs.

- GIVEN a person who wants a case that accepts either of two reactions WHEN they read the page THEN they find how to write both, one of them with two expectations, and that the case is weaker for it

## Acceptance criteria

- EVAL-AC1 (EVAL-B1): A case file with two cases, each with its own id, a question and an expectation, loads as two cases
- EVAL-AC2 (EVAL-B2): A case holding one item of each kind loads with one expectation for each kind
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
- EVAL-AC15 (EVAL-B14): A case with `runs: 5` calls the function under test five times, and a case without `runs` three times in a file that names a suite and once in a file that names none
- EVAL-AC16 (EVAL-B15): A run with one expectation that does not hold fails, whatever the others do
- EVAL-AC17 (EVAL-B16): A case with 3 runs of which 1 fails is failed
- EVAL-AC18 (EVAL-B17, EVAL-B18): With a function that raises for one case, that case is failed with the error and the other case is still checked
- EVAL-AC28 (EVAL-B28): The sample case file loads without error, holds at least three cases and uses every kind of expectation
- EVAL-AC29 (EVAL-B29): The page on adding a case gives the steps to add one, explains the field `earlier` with an example and says why code checks tool calls
- EVAL-AC30 (EVAL-B30): Running an empty list of cases raises an error that says there is no case to run
- EVAL-AC33 (EVAL-B33): A case that lists `earlier` exchanges loads them in the order written, and a file with an item that lacks a `question` or an `answer` or has another field is refused before any case runs, with a message that names the case
- EVAL-AC34 (EVAL-B13): The function under test is given a case's earlier exchanges in the order written, and none for a case without them
- EVAL-AC35 (EVAL-B13, EVAL-B34): `handed_over: true` holds for a run that the function reports as handed over and not for one it does not, and `handed_over: false` the other way round
- EVAL-AC36 (EVAL-B35): A file with a case that demands `handed_over` both as `true` and as `false`, in its own list, in one alternative or across the two, is refused before any case runs with a message that names the case, and a file with the two values in different alternatives loads
- EVAL-AC38 (EVAL-B37): A file with `suite` and `prompts` loads with that suite name and those prompt names, and a file with `cases` alone loads with neither
- EVAL-AC39 (EVAL-B38): A case with `must_pass`, `covers` and `judge` loads with them, one without them is not must-pass and has no note, and a `judge` that is not a list refuses the file
- EVAL-AC40 (EVAL-B13): The harness takes from the function's result each tool call's result and the date and time the agent was told, each absent when the function gives none
- EVAL-AC41 (EVAL-B39): A case of 3 runs whose share passed is below the accepted share given for it gets 3 more runs, and one at or above it, or without one, none
- EVAL-AC42 (EVAL-B40): No run is started once the cost of the runs made has reached the limit given, and runs that state no tokens count nothing
- EVAL-AC43 (EVAL-B41): After a stop at the limit, a case without all the runs due to it is given as not passed
- EVAL-AC44 (EVAL-B42): The page on adding a case explains what a suite is, why the result and not the path is judged and why cases run several times, each with a link
- EVAL-AC45 (EVAL-B43): `not_matches` holds for an answer that the pattern matches nowhere and not for one that it matches
- EVAL-AC46 (EVAL-B13, EVAL-B44): An item with `part: spoken` reads the spoken part alone and does not hold for a run without one
- EVAL-AC47 (EVAL-B15, EVAL-B45, EVAL-B51): In a suite, a run whose answer or spoken part holds what EVAL-B45 or EVAL-B51 names fails although its expectations hold
- EVAL-AC53 (EVAL-B51, EVAL-B52): `no_markdown` holds for a sum with an asterisk, a path with asterisks, a lone sign, a hashtag, a list item, an address and a name of code, and fails for a pair around words or a whole address
- EVAL-AC48 (EVAL-B46): In a suite, a run whose answer says that it could not finish or was not finished fails, and in a file without a suite name no such check is made
- EVAL-AC49 (EVAL-B47): A list of alternatives holds when one alternative's expectations all hold, though another's do not, and does not hold when every alternative has one that does not
- EVAL-AC50 (EVAL-B47, EVAL-B48): A file with an empty list of alternatives, an alternative without an expectation or `any_of` within an alternative is refused before any case runs, and the message for the last says that an alternative cannot hold `any_of`
- EVAL-AC51 (EVAL-B49): The page on adding a case explains how to write alternatives and when they hold, and warns that each one makes a case weaker
- EVAL-AC52 (EVAL-B50): `every_call` holds for a run whose calls of that tool all have the expected arguments and for one without such a call, not for one with a call that lacks an argument or has another value, and a file with `every_call` without an argument is refused
