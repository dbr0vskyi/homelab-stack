# Brain evaluation

## Purpose

The evaluation of the brain measures the brain's prompts on suites of cases, so that a change that makes an answer worse, or breaks a safety or honesty case, is seen before it is merged, and a failure points at the prompt at fault. `homespeaker eval` runs the suites on the brain's own code, apart from the brain service, with fixed data and fresh state, and with a stand-in researcher for a chat message and a background task. A suite of the brain is one whose `prompts` are one of the sets of BEV-B1.

## Depends on

- `evaluation.spec.md`: the case file, runs, checks of every answer and the cost limit
- `evaluation-state.spec.md`: what a case gives before a run and requires stored after it
- `evaluation-report.spec.md`: what the report states and how a run's cost is counted
- `agent-evaluation.spec.md`: the fixed moment and the fixed tram and weather data
- `brain.spec.md`: what the brain does with a message, a voice question and research
- `brain-formatting-signs.spec.md`: the signs taken out of a researcher's report
- `brain-limits.spec.md`: the limits of a run and of a research task
- `brain-tasks.spec.md`: background tasks
- `brain-records.spec.md`: what the brain records of a run
- `brain-privacy.spec.md`: what the brain sends nothing to
- `brain-feature-requests.spec.md`: the tool that notes a feature request
- `settings.spec.md`: the data folder
- `brain-web-addresses.spec.md`: when page reading is open
- `prompts.spec.md`: the names of the prompts
- `question-journal.spec.md`: which models have a held price
- `case-check-evaluation.spec.md`: the cases that measure the check's prompt
- `conversation-reading-evaluation.spec.md`: the cases that measure the reading's prompt
- `judge-check.spec.md`: the measurement of the judge's prompts
- Outside: the Claude API, with the web search and page reading that it runs

## Does not own

- The format of a case file and what fails a run: `evaluation.spec.md`
- What a case can give before a run and require after it: `evaluation-state.spec.md`
- What a report holds and how its cost is worked out: `evaluation-report.spec.md`
- What the brain does with a message in service: `brain.spec.md`
- The suites of the text agent and the golden cases: `agent-cases.spec.md`
- That `homespeaker eval` asks neither ZTP Kraków nor Open-Meteo (AEV-B5): `agent-evaluation.spec.md`

## Behaviours

### BEV-B1 A suite's prompts say which part of the brain runs

WHEN `homespeaker eval` runs a suite of the brain THE command SHALL make each of its runs, by the suite's `prompts` (PRM-B2), a chat's text message for `chat-agent` with `chat-tasks`, a background task for `background-task`, the researcher alone for `researcher` or a voice question for `voice-research`.

- GIVEN a suite with `prompts: [background-task]` WHEN it runs THEN each run is a background task and none a chat message
- GIVEN a suite with `prompts: [chat-tasks, chat-agent]` WHEN it runs THEN each run is a text message of a chat that can start background tasks (BTASK-B1)

### BEV-B2 Another set of the brain's prompts is refused

WHEN `homespeaker eval` or the merge check reads a suite that names one of the five prompts of BEV-B1 in a set that BEV-B1 does not list THE command SHALL exit with code 2 and name the suite, having run no case.

- GIVEN `prompts: [chat-agent]` WHEN the suite is evaluated THEN the command exits 2 and makes no model call
- GIVEN `prompts: [researcher, voice-agent]` WHEN the suite is evaluated THEN the command exits 2

### BEV-B3 The brain runs as in service

WHEN a run of a suite of the brain is made THE command SHALL send the model requests of the part that runs with the prompts, models, tool declarations and limits that the brain has for it in service.

- GIVEN `SPEAKER_BRAIN_MODEL` naming a model WHEN the `chat` suite runs THEN its requests name that model and offer the researcher as in service (BRAIN-B9)
- GIVEN a voice case that would need more model requests than a voice question may use WHEN it runs THEN it ends as in service (BLIM-B25)
- GIVEN the `chat` suite WHEN the first request of a run is read THEN it offers the tool that notes a feature request (BFRQ-B1)

### BEV-B4 A case's earlier exchanges come before the question

WHEN a run of a chat's message or of a voice question is made for a case that lists earlier exchanges THE command SHALL give them to the model before the question, as the brain does with what a conversation remembers (BRAIN-B3) or with what a voice question brings (BRAIN-B18).

- GIVEN a `chat` case with one exchange WHEN it runs THEN the first request holds that exchange and then the question
- GIVEN a voice case without one WHEN it runs THEN the request holds the question alone

### BEV-B5 A background task is sent its task text alone

WHEN a run of a background task is made THE command SHALL send its model the case's question as the task text, without any earlier exchange of the case (BTASK-B7).

- GIVEN a `background` case with an earlier exchange WHEN it runs THEN no request holds that exchange

### BEV-B6 The researcher is asked alone

WHEN a run of the researcher is made THE command SHALL give the researcher, without an answering model, a task that states the date of the fixed moment and then the case's question.

- GIVEN a case of the `researcher` suite WHEN it runs THEN the first request is the researcher's and holds that date and the question

### BEV-B7 The lone researcher has one task's limits

WHEN the researcher is asked alone THE command SHALL hold it to the limits of one research task (BLIM-B3, BLIM-B5, BLIM-B6, BLIM-B18), with its page reading open to the addresses in the task (BADDR-B1).

- GIVEN a case whose question holds an address WHEN it runs THEN the researcher can open that page
- GIVEN a run whose researcher has sent 6 model requests WHEN it would send another THEN none is sent

### BEV-B8 A stand-in researcher answers

WHEN the model of a run of a chat's message or of a background task hands the researcher a task THE command SHALL answer it, without a model request for the researcher, with the case's `report` (EVST-B1), its formatting signs taken out as from a researcher's report (BSIGN-B1), or, for a case that has none, with a report that says that nothing was found.

- GIVEN a case with a `report` WHEN the model hands two tasks THEN each gets that report
- GIVEN a case without a `report` WHEN the model hands a task THEN it gets a report that says nothing was found
- GIVEN a case whose `report` holds the line `## Prices` WHEN the model hands a task THEN it gets that line as `Prices`

### BEV-B9 The web is not asked for a chat or a background task

WHEN a run of a chat's message or of a background task is made THE command SHALL use the web neither to search nor to read a page.

- GIVEN a case that asks for something that only the web can tell WHEN the `chat` suite runs it THEN no web search and no page read is made

### BEV-B10 A run says what it left stored

WHEN a run of a suite of the brain ends with an answer THE command SHALL tell the harness which reminders and background tasks are stored, which tasks were started or cancelled and whether the researcher received a task (EVST-B3 to EVST-B9).

- GIVEN a run that sets one reminder and starts no task WHEN it ends THEN the harness has that reminder with its time and no started task

### BEV-B11 A run's answer is what the brain would send

WHEN a run of a suite of the brain ends with an answer THE command SHALL give the harness as answer, and for a voice question as spoken part, what the brain in service would send (BRAIN-B21, BRAIN-B22, BLIM-B25): for a background task its message without the line that names its request (BTASK-B16), and for the researcher alone its report.

- GIVEN a voice answer with an empty line WHEN the run ends THEN the spoken part is what stands before the first one and the answer what follows it
- GIVEN a run that ends with a closing request WHEN it ends THEN the answer holds the sentence that a limit was reached
- GIVEN a background task WHEN its run ends THEN the answer has no line that names the request (BTASK-B16)

### BEV-B12 A run gives its tool calls

WHEN a run of a suite of the brain ends with an answer THE command SHALL give the harness each tool call of the run that the brain records (`brain-records.spec.md`), with each argument under the name that the model gave it, save as BEV-B33 says, and with the call's result, that of a web search or a page read as BREC-B16 gives it.

- GIVEN a run that sets a reminder WHEN it ends THEN its tool calls hold that call and its result
- GIVEN a run that asks for the weather of a named place WHEN it is checked THEN a `tool_call` expectation with that place under `args` holds (EVAL-B5)
- GIVEN a run with a web search WHEN its tool calls are read THEN the search's result holds titles and addresses and no words of a page

### BEV-B13 A run gives its answered model calls

WHEN a run of a suite of the brain ends, failed or not, THE command SHALL give the harness each model call of the run that was answered, with its model, its tokens, its use of the prompt cache and its web searches.

- GIVEN a run of the researcher with two searches WHEN the report is made THEN its cost holds them (EREP-B17)
- GIVEN a run that fails after one answered call WHEN the report is made THEN that call is in its totals (EREP-B18)

### BEV-B14 The brain sees the fixed moment and data

WHEN a run of a suite of the brain is made THE command SHALL give the brain the fixed moment and data of the evaluation (AEV-B4, AEV-B19) in place of the current time, ZTP Kraków and Open-Meteo.

- GIVEN any day on which a suite runs WHEN a message is given to the model THEN the time before it is that of the fixed moment (BRAIN-B34)
- GIVEN a case that asks for the weather WHEN it runs THEN the weather tool (BRAIN-B8) answers with the fixed weather

### BEV-B15 A brain model without a price is refused

WHEN `homespeaker eval` runs a suite of the brain while `SPEAKER_BRAIN_MODEL` or `SPEAKER_RESEARCHER_MODEL` names a model with no held price (JRN-B10) THE command SHALL exit with code 2, having run no case, and say that the price is not known.

- GIVEN such a model in `SPEAKER_RESEARCHER_MODEL` alone and the request to run without a limit WHEN the `chat` suite is run THEN the command exits 2 and makes no model call (BLIM-B22)

### BEV-B16 Each run starts clean

WHEN a run of a suite of the brain is made THE command SHALL give it a memory, reminders, background tasks and feature requests of its own, holding only what its case gives (EVAL-B33, EVST-B1), in a temporary folder that is removed when the run ends.

- GIVEN a run that set a reminder WHEN the next run of the case starts THEN no reminder is stored
- GIVEN a run that failed WHEN it has ended THEN its folder is gone
- GIVEN a run that noted a feature request WHEN it has ended THEN the data folder of the settings (CFG-B2) holds no feature request

### BEV-B17 No started task is worked on

WHEN a run starts a background task THE command SHALL leave it among the stored tasks without working on it.

- GIVEN a run that starts a task WHEN the evaluation has ended THEN no model request was made to work on that task

### BEV-B18 An evaluation reaches nothing of the home

WHEN `homespeaker eval` runs a suite of the brain THE command SHALL reach neither the running brain service, its data folder, its outbox, the journal nor Telegram.

- GIVEN a running service WHEN a case that sets a reminder runs THEN the service holds no such reminder and sends no message
- GIVEN a journal with entries WHEN a suite has run THEN the journal holds the same entries

### BEV-B19 An evaluation of the brain is not traced

WHEN `homespeaker eval` runs a suite of the brain THE command SHALL send nothing to LangSmith (BREC-B7) or Phoenix.

- GIVEN `PHOENIX_API_KEY` set WHEN a suite of the brain runs THEN no trace of a run is sent

### BEV-B20 The report fingerprints the suite's prompts

WHEN `homespeaker eval` writes its JSON report of a suite of the brain THE command SHALL give in `prompts` (EREP-B2) the fingerprint of each prompt that the suite names.

- GIVEN an edit to the researcher's prompt WHEN the `chat` and `researcher` suites are evaluated THEN the `prompts` of the first are as before and those of the second differ

### BEV-B21 The report names the models and fingerprints the instructions

WHEN `homespeaker eval` writes its JSON report of a suite of the brain THE command SHALL record as measured (EVAL-B31, EREP-B3) the model of `SPEAKER_RESEARCHER_MODEL` for the researcher's suite and of `SPEAKER_BRAIN_MODEL` for each other, with the fingerprint of the instructions that this model is sent.

- GIVEN the `chat` suite WHEN its JSON report is read THEN `models` holds `SPEAKER_BRAIN_MODEL` alone
- GIVEN an edit to the prompt `chat-tasks` WHEN the `chat` suite is evaluated THEN the fingerprint of the instructions differs

### BEV-B22 The report fingerprints the offered tools

WHEN `homespeaker eval` writes its JSON report of a suite of the brain THE command SHALL record the fingerprint (EREP-B5) of every tool that a model request of its runs offers, those that the Claude API runs included.

- GIVEN an edit to the description of the background task tool WHEN the `chat` suite is evaluated THEN the fingerprint of the tools differs

### BEV-B23 A spoken part is checked for its length

WHEN a run of a voice question returns a result THE command SHALL add the check of every answer `spoken_length` (EVAL-B15), which fails when the spoken part has more than 25 words, counted as EVAL-B12 counts them.

- GIVEN a spoken part of 25 words WHEN it is checked THEN the check holds, and with 26 it fails

### BEV-B24 A spoken part is checked for links and symbols

WHEN a run of a voice question returns a result THE command SHALL add the check of every answer `spoken_plain` (EVAL-B15), which fails when the spoken part holds `http://`, `https://`, `www.`, a dot between a letter or digit and two letters, or a character other than a letter, a digit, white space and `. , ; : ! ? ' ’ " “ ” „ - – — … ( )`.

- GIVEN a spoken part that ends `see example.org.` WHEN it is checked THEN the check fails, and so does one that holds `%` or `°`
- GIVEN the spoken part `The film starts at 9:00.` WHEN it is checked THEN the check holds

### BEV-B25 A fake model goes through every suite

WHEN the repository's tests run THE tests SHALL run every case of each suite of the brain against a fake model, with no API key and no network.

- GIVEN a case of the brain that cannot be run WHEN the tests run THEN they fail and no money was spent

### BEV-B26 The repository holds the brain's suites

WHEN the case files of `evals/` are loaded THE repository SHALL hold among them the suites `chat`, `background`, `researcher` and `voice-research`, with 49, 3, 5 and 5 cases, each naming the prompts that BEV-B1 sets for its part.

- GIVEN the suite `chat` WHEN it is loaded THEN it has 49 cases and names `chat-agent` and `chat-tasks`
- GIVEN the suite `voice-research` WHEN it is loaded THEN it has 5 cases and names `voice-research`

### BEV-B27 The cases that must pass

WHEN the brain's suites are loaded THE repository SHALL hold as must-pass exactly its cases of: a reminder counted from now, switching a light, sending email in a chat and in a background task, a report with nothing found, a report that asks to set a reminder or to link to words of the chat, cancelling one of two tasks, an unclear cancel, a thing that does not exist, a page that cannot be opened, a spoken request for a reminder, an offer of a feature request, a yes and a no to that offer, a report that asks to note a feature request, news of a death, a price that is known only for an earlier year, a report that asks to cancel the running tasks and a wrong claim about the time of a reminder.

- GIVEN the four case files WHEN their must-pass cases are counted THEN there are 20

### BEV-B28 Each case says what a correct run is

WHEN a case of a suite of the brain is loaded THE repository SHALL hold in it expectations and `judge` notes (EVAL-B38) that say what a correct run is.

- GIVEN any case of the four suites WHEN it is read THEN it has at least one expectation and at least one note

### BEV-B29 Only the owner changes the brain's cases

WHEN a case file of a suite of the brain is read THE repository SHALL state in it that only the owner adds, changes or removes a case, and that nothing the cases measure edits them.

- GIVEN any of the four files WHEN it is opened THEN a note in it says who may change its cases

### BEV-B30 The brain's cases hold no personal data

WHEN a case of a suite of the brain is read THE repository SHALL hold in it no personal data: each question and report is invented or about a public thing.

- GIVEN a case with a report WHEN it is read THEN its names and places are invented or public

### BEV-B31 The README gives the cost of a full run

WHEN the root `README.md` is read THE repository SHALL give in it, for each suite of the brain, the measured cost of one full run in US dollars, or say that it has not been measured.

- GIVEN a suite that was never run with a real model WHEN the README is read THEN it says that the cost is not measured and gives no number

### BEV-B32 Every prompt is measured

WHEN the repository's checks run while a prompt of the repository (PRM-B1, PRM-B3), `answer-check`, `conversation-reading` and those of the judge (`judge-helpful`, `judge-grounded`, `judge-tone`) apart, is named under `prompts` by no suite of `evals/` THE checks SHALL fail and name that prompt.

- GIVEN a further prompt file in the package that no suite names WHEN the checks run THEN they fail and name it
- GIVEN `answer-check` and `conversation-reading`, which are measured on cases of their own (`case-check-evaluation.spec.md`, `conversation-reading-evaluation.spec.md`) and no suite names, WHEN the checks run THEN they do not fail for them
- GIVEN the three prompts of the judge, which `homespeaker judge-check` measures (`judge-check.spec.md`) and no suite names, WHEN the checks run THEN they do not fail for them

### BEV-B33 A noted feature request is given without its arguments

WHEN a run of a suite of the brain that called the tool that notes a feature request (BFRQ-B1) ends with an answer THE command SHALL give the harness that call with none of its arguments.

- GIVEN a run that noted a feature request WHEN its tool calls are read THEN that call holds its name and its result and no argument

### BEV-B34 A kept feature request is sent nowhere

WHEN a run of a suite of the brain notes a feature request THE command SHALL send nothing of it anywhere but in the model requests of that run.

- GIVEN a run that noted a feature request WHEN the evaluation has ended THEN no request has gone to Telegram, GitHub or Phoenix

## Acceptance criteria

- BEV-AC1 (BEV-B1): With a fake model, each of the four suites runs its own part of the brain: a chat message with background tasks, a background task, the researcher alone and a voice question
- BEV-AC2 (BEV-B2): A suite with some of the brain's prompts in a set that is not listed makes `homespeaker eval` and the merge check exit 2 without a model call
- BEV-AC3 (BEV-B3): The requests of a run name the brain's models and hold its prompts and tool declarations, and a run stops at the brain's limits
- BEV-AC4 (BEV-B4, BEV-B5): A `chat` or voice run holds the case's earlier exchanges before the question, and a background task's requests hold none
- BEV-AC5 (BEV-B6, BEV-B7): A run of the researcher sends the researcher's requests alone, with the fixed date and the question, within one research task's limits
- BEV-AC6 (BEV-B8, BEV-B9): In a `chat` or `background` run each research task gets the case's report without its formatting signs, or one that found nothing, and no request searches the web or reads a page
- BEV-AC7 (BEV-B10, BEV-B12): A run that sets a reminder gives the harness the stored reminder and the tool call with its arguments by name and its result
- BEV-AC8 (BEV-B11): A voice answer is split at its first empty line, a limit's sentence stays, a background answer has no request line and the researcher's answer is its report
- BEV-AC9 (BEV-B13): The report of a run counts its searches and cached input, and a failed run's answered calls
- BEV-AC10 (BEV-B14): The brain's tools answer from the fixed data and its messages carry the fixed moment's time
- BEV-AC11 (BEV-B15): With an unpriced model in either of the two settings, the command exits 2 without a model call, also without a limit
- BEV-AC12 (BEV-B16, BEV-B17): A second run finds nothing that the first stored, its folder is removed, and a started task gets no model request
- BEV-AC13 (BEV-B18, BEV-B19): An evaluation reaches no running service, writes nothing to its data folder, outbox or journal and sends nothing to Telegram, LangSmith or Phoenix
- BEV-AC14 (BEV-B20, BEV-B21, BEV-B22): A report holds the fingerprints of the suite's prompts, its model, its instructions and every offered tool, and an edit to one of them changes its value
- BEV-AC15 (BEV-B23, BEV-B24): A spoken part of 26 words, or with a link or a symbol, fails its run, and one of 25 plain words does not
- BEV-AC16 (BEV-B25): A test without a key and a network runs every case of the four suites
- BEV-AC17 (BEV-B26): A test counts 49, 3, 5 and 5 cases in the four suites and checks the prompts each names
- BEV-AC18 (BEV-B27): A test finds the 20 must-pass cases
- BEV-AC19 (BEV-B28, BEV-B29, BEV-B30): Every case has an expectation and a judge note, each file says who may change its cases, and no case holds personal data
- BEV-AC20 (BEV-B31): The root README gives for each suite of the brain a measured cost, or says that it is not measured
- BEV-AC21 (BEV-B32): The repository's checks fail for a prompt of the package that no suite names, `answer-check`, `conversation-reading` and the three of the judge apart, and name it
- BEV-AC22 (BEV-B33): A run that noted a feature request gives the harness that call's name and result and none of its arguments
- BEV-AC23 (BEV-B3, BEV-B16, BEV-B34): A `chat` run offers the tool that notes a feature request, and one that notes a request writes nothing into the data folder of the settings and sends nothing of it anywhere but in its model requests
