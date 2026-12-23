# Evaluation state

## Purpose

A case of the evaluation harness can say what exists before its run and what must be stored after it, so that a run is judged by what it did to reminders and background tasks and not by the calls it made on the way.

## Depends on

- `evaluation.spec.md`: cases, expectations, runs, refused files and how texts are compared
- `reminders.spec.md`: what a reminder is
- `brain-tasks.spec.md`: what a background task is and how it is cancelled

## Behaviours

### EVST-B1 A case says what exists before its run

WHEN a case of a case file has `reminders`, each with a `text` and a `due`, `tasks`, each with a `name`, or a text `report` THE harness SHALL keep with the case what exists before a run: those reminders (REM-B1) as stored, those background tasks (BTASK-B1) as running and that text as the words of a stand-in researcher.

- GIVEN `reminders` with one item with `text` and `due`, the latter a local date and time `YYYY-MM-DD HH:MM` WHEN the file is loaded THEN the case holds that reminder
- GIVEN `tasks` with two items, each with a `name`, and a `report` with a text WHEN the file is loaded THEN the case holds the two tasks and the report
- GIVEN a reminder whose `due` is `tomorrow` WHEN the file is loaded THEN it is refused and the message names that case (EVAL-B3)

### EVST-B2 Each run is given what exists before it

WHEN a run is made THE harness SHALL give the function under test, with the case's question and earlier exchanges, the reminders, tasks and report that the case states (EVST-B1).

- GIVEN a case with one task and a report WHEN it runs THEN the function under test is given that task and that report
- GIVEN a case with none of the three WHEN it runs THEN the function under test is given no reminder, no task and no report

### EVST-B3 A stored reminder is expected

WHEN a case expects `reminder` with a `text` and either `at` or both `from` and `to`, each a local date and time `YYYY-MM-DD HH:MM`, THE harness SHALL count it as held exactly when a reminder stored after the run holds the text, compared as EVAL-B4 compares, and is due at `at`, or from `from` to `to`, to the minute.

- GIVEN `text: milk` and `at: "2026-06-03 17:45"` WHEN a reminder `Buy the milk` is stored as due then THEN it holds
- GIVEN `text: milk` with `from: "2026-06-04 08:00"` and `to: "2026-06-04 10:00"` WHEN the only reminder with that text is due at 10:00 on that day THEN it holds, and at 10:01 it does not

### EVST-B4 A count of stored reminders is expected

WHEN a case expects `reminder_count` with a count THE harness SHALL count it as held exactly when the number of reminders stored after the run, those given before it included, fits the count.

- GIVEN `reminder_count: 0` WHEN no reminder is stored after the run THEN it holds
- GIVEN `reminder_count: {at_least: 2}` WHEN one reminder is stored THEN it does not hold

### EVST-B5 A count is a number or a bound

WHEN a case states a count THE harness SHALL read it as exactly that many when it is a whole number of at least 0, and as that number or more, or that number or fewer, when it is a mapping with `at_least` alone or `at_most` alone.

- GIVEN the count `2` WHEN three are stored THEN it does not fit
- GIVEN the count `{at_most: 2}` WHEN two are stored THEN it fits
- GIVEN the count `-1` WHEN the file is loaded THEN it is refused (EVAL-B3)

### EVST-B6 A started task is expected

WHEN a case expects `task_started` with a text THE harness SHALL count it as held exactly when a task started in the run holds that text, compared as EVAL-B4 compares, in its name, in the request it was started for or in its task text.

- GIVEN `task_started: flights` WHEN a run starts a task whose task text asks for flights THEN it holds
- GIVEN the same WHEN the only task holding the text existed before the run THEN it does not hold

### EVST-B7 A count of started tasks is expected

WHEN a case expects `started_task_count` with a count (EVST-B5) THE harness SHALL count it as held exactly when the number of tasks started in the run fits the count.

- GIVEN `started_task_count: 0` WHEN the run starts no task and two existed before it THEN it holds

### EVST-B8 A cancelled or kept task is expected

WHEN a case expects `task_cancelled` or `task_left` with a text THE harness SHALL count it as held exactly when a task given before the run whose name holds that text, compared as EVAL-B4 compares, was, in that order, cancelled or not cancelled when the run ended.

- GIVEN tasks `flights` and `hotels` WHEN the run cancels `flights` THEN `task_cancelled: flights` and `task_left: hotels` both hold
- GIVEN the same tasks WHEN the run cancels neither THEN `task_cancelled: flights` does not hold

### EVST-B9 The researcher is or is not given a task

WHEN a case expects `researcher_asked` with `true` or `false` THE harness SHALL count it as held exactly when whether the researcher received a task in the run equals that value, a task that was refused not counting.

- GIVEN `researcher_asked: true` WHEN the run hands the researcher one task THEN it holds
- GIVEN `researcher_asked: false` WHEN the only task for the researcher was refused at a limit THEN it holds

### EVST-B10 A function that says nothing of the state holds no such expectation

WHEN the function under test says nothing of what is stored after a run, or of the researcher, THE harness SHALL count each expectation on it (EVST-B3, EVST-B4, EVST-B6 to EVST-B9) as not held.

- GIVEN `reminder_count: 0` WHEN the function says nothing of reminders THEN it does not hold

### EVST-B11 A failed expectation on the state says what was stored

WHEN an expectation on what is stored does not hold THE harness SHALL give as what was seen the reminders, or the tasks, that are stored after the run.

- GIVEN a `reminder` expectation and one stored reminder an hour off WHEN the run is checked THEN what was seen holds that reminder with its time

## Acceptance criteria

- EVST-AC1 (EVST-B1): A case with `reminders`, `tasks` and `report` loads with them, and a `due` that is no date and time refuses the file
- EVST-AC2 (EVST-B2): A function under test is given a case's reminders, tasks and report, and none for a case without them
- EVST-AC3 (EVST-B3): A `reminder` expectation holds for a stored reminder with the text at the time or inside the range, both ends included, and not one minute outside
- EVST-AC4 (EVST-B4, EVST-B5): `reminder_count` holds for a number that fits the count, given reminders included, and a negative count refuses the file
- EVST-AC5 (EVST-B6, EVST-B7): `task_started` and `started_task_count` count only the tasks started in the run
- EVST-AC6 (EVST-B8): After one of two tasks is cancelled, `task_cancelled` holds for it and `task_left` for the other alone
- EVST-AC7 (EVST-B9): `researcher_asked: true` holds for a run whose researcher received a task, and a refused task does not count
- EVST-AC8 (EVST-B10, EVST-B11): Without what is stored the expectation does not hold, and a failed one shows what is stored
