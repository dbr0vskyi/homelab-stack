# Agent evaluation

## Purpose

The agent evaluation measures the text agent on a suite of cases with the real model, the suite `voice-agent` unless another is named, so that the owner can tell whether a change to the instructions, the model or a tool made the agent better or worse. The `homespeaker eval` command runs it, with the instructions of `homespeaker ask` or, for a suite that names them, with those of a spoken question. The golden cases are the measure: only the owner changes them, and every evaluation gives the agent the same clock, the same tram data and the same weather.

## Depends on

- `evaluation.spec.md`: the case file, suites, the checks, the runs, further runs and the cost limit
- `evaluation-report.spec.md`: the report, the comparison and the verdict
- `evaluation-scores.spec.md`: the accepted score of a suite
- `text-agent.spec.md`: the turn, its tools, its model, the hand-over tool that ends a turn and its traces
- `text-agent-instructions.spec.md`: the instructions of a turn
- `prompts.spec.md`: a prompt's fingerprint and version
- `agent-traces.spec.md`: what a trace names of a turn's prompts
- `voice-hand-over.spec.md`: the hand-over tool of the voice gateway and its line for the instructions
- `voice-turn.spec.md`: the line on speech recognition of a spoken question
- `tram-departures.spec.md`: what the departure board answers and what it requests
- `stop-names.spec.md`: how a stop name is matched
- `tram-departures-tool.spec.md`: what the tram departures tool gives for a line that never stops at a stop
- `weather-forecast.spec.md`: what the weather forecast answers and what it requests
- `settings.spec.md`: `ANTHROPIC_API_KEY`, the model's name and the home's position
- `brain-evaluation.spec.md`: which suites are the brain's and when one is refused for a model's price
- `evaluation-in-phoenix.spec.md`: how a report is sent to Phoenix
- Outside: the Claude API, which answers the model calls

## Does not own

- The format of a case file, how a run is checked, how often a case runs and when runs stop: `evaluation.spec.md`
- What a report holds, how two reports are compared and how the verdict is reached: `evaluation-report.spec.md`
- Accepting a suite's score and the merge check: `evaluation-scores.spec.md`
- How a turn runs, which tools there are and what a trace holds: `text-agent.spec.md`
- Which departures a stop has and when live data or a timetable is unavailable: `tram-departures.spec.md`
- What the weather forecast gives and when the weather is not available: `weather-forecast.spec.md`
- What a run of a suite of the brain does, what of the home it reaches, what is traced of it and what its report states: `brain-evaluation.spec.md`

## Behaviours

### AEV-B1 The eval command runs a suite against the agent

WHEN `homespeaker eval` runs THE command SHALL run the cases of one suite, `voice-agent` unless the caller gives another suite's name after `eval`, each as often as EVAL-B14 and EVAL-B39 say unless the cost limit ends the runs (AEV-B34, AEV-B36), each run of a suite of the text agent, which is any that BEV-B1 does not take, being one turn of that agent that is given the case's question and its earlier exchanges (EVAL-B33, AGT-B40).

- GIVEN a case with `runs: 2` and `SPEAKER_LLM_MODEL` naming a model WHEN `homespeaker eval` runs THEN the agent takes two turns with its question, with model calls that name that model (AGT-B4)
- GIVEN a case that lists an earlier exchange WHEN `homespeaker eval` runs it THEN the model calls of its turn hold that exchange before the question
- GIVEN the suite `misheard` WHEN `homespeaker eval misheard` runs THEN the cases of that suite run and no golden case does

### AEV-B26 A suite is found by its name

WHEN `homespeaker eval` is given a suite's name THE command SHALL run the cases of the case file in `evals/` that names that suite (EVAL-B37).

- GIVEN a case file in `evals/` with `suite: travel` WHEN `homespeaker eval travel` runs THEN the cases of that file run
- GIVEN a case file in `evals/` that names no suite WHEN `homespeaker eval` runs THEN its cases are not run

### AEV-B27 An unknown suite is refused

WHEN `homespeaker eval` is given a name that no case file in `evals/` names as its suite THE command SHALL exit with code 2 and print the name of every suite, having run no case.

- GIVEN the suites `voice-agent` and `misheard` WHEN `homespeaker eval travel` runs THEN it exits 2, the output names both suites and no model call is made

### AEV-B28 The repository holds two suites of the voice agent

WHEN the case files of `evals/` are read THE repository SHALL hold the golden cases as the suite `voice-agent` with the prompt `voice-agent`, and `evals/misheard.yaml` as the suite `misheard` with the prompts `voice-agent` and `spoken-lines`.

- GIVEN the golden case file WHEN it is loaded THEN it names the suite `voice-agent` and the prompt `voice-agent`
- GIVEN `evals/misheard.yaml` WHEN it is loaded THEN it names the suite `misheard` and both prompts

### AEV-B39 A suite names only prompts that are measured

WHEN `homespeaker eval` or the merge check reads a suite of `evals/` whose `prompts` hold a name that is none of `voice-agent`, `spoken-lines`, `chat-agent`, `chat-tasks`, `background-task`, `researcher` and `voice-research` THE command SHALL exit with code 2 and name the suite and that name, having run no case.

- GIVEN a suite with `prompts: [voice-agent, spoken_lines]` WHEN it is evaluated THEN the command exits 2, names `spoken_lines` and makes no model call

### AEV-B2 Evaluating needs the Claude API key

WHEN `homespeaker eval` runs with `ANTHROPIC_API_KEY` not set THE command SHALL exit with code 2 and print the name `ANTHROPIC_API_KEY`, having run no case.

- GIVEN an environment and a `.env` that leave `ANTHROPIC_API_KEY` not set, its default (CFG-B2), WHEN `homespeaker eval` runs THEN it exits 2, the output names `ANTHROPIC_API_KEY` and no model call is made

### AEV-B3 An evaluated agent has the tools of ask and a hand-over stand-in

WHEN a turn of `homespeaker eval` calls the model THE command SHALL offer it the tools of `homespeaker ask`, a stand-in for the hand-over tool of the voice gateway (AGT-B54) and no other tool, each named and described to the model as `ask` or the gateway names and describes it (AGT-B8, AGT-B9).

- GIVEN the tools that a model call of `homespeaker ask` names WHEN `homespeaker eval` runs a case THEN its model calls name those tools and `ask_smart_agent`
- GIVEN the description of `ask_smart_agent` that the voice gateway offers (HAND-B2) WHEN `homespeaker eval` runs a case THEN its model calls describe the tool in the same words

### AEV-B22 An evaluated agent has the instructions of ask

WHEN a turn of `homespeaker eval` calls the model for a suite of the text agent whose prompts do not name `spoken-lines` THE command SHALL send it the same instructions as a turn of `homespeaker ask`, with no line of the voice gateway added (HAND-B5, TURN-B40).

- GIVEN the suite `voice-agent` WHEN `homespeaker eval` runs a case of it THEN the instructions of its model calls name no `ask_smart_agent` and hold no line on speech recognition

### AEV-B24 The lines of a spoken question can be added

WHEN a turn of `homespeaker eval` calls the model for a suite whose prompts name `spoken-lines` THE command SHALL send the instructions that the voice gateway gives the agent for a spoken question that is no follow-up: those of `homespeaker ask` with the lines of HAND-B5 and TURN-B40.

- GIVEN the suite `misheard` WHEN `homespeaker eval misheard` runs a case THEN the instructions of its model calls hold both lines and no follow-up instruction (AGT-B60)

### AEV-B25 The page on case files says how to run the misheard cases

WHEN `evals/README.md` is read THE repository SHALL give in it the command `homespeaker eval misheard` and say that it asks the misheard cases with the lines of a spoken question.

- GIVEN a person who reads `evals/README.md` WHEN they look for how to run the misheard cases THEN they find `homespeaker eval misheard`

### AEV-B4 An evaluated tool answers from fixed data

WHEN the model calls a tool of `homespeaker ask` during `homespeaker eval` THE command SHALL answer the call as `homespeaker ask` would if one fixed moment were the current one, fixed data were what ZTP Kraków and Open-Meteo give and the home's position were set, the same in every evaluation.

- GIVEN two evaluations made on different days WHEN a case asks for the time THEN both tell the agent the same moment
- GIVEN a departure that the fixed data puts 4 minutes after the fixed moment WHEN its stop is asked for, typed without Polish diacritics (TRAM-B2), THEN the departure is 4 minutes away
- GIVEN two evaluations, one with `SPEAKER_HOME_POSITION` set and one without, WHEN the model asks for the weather without a place THEN both give the agent the same fixed weather

### AEV-B41 The fixed weather feels colder

WHEN the weather tool answers during `homespeaker eval` THE command SHALL give 2 degrees as what it feels like now, and such values for the snowy day but no other.

- GIVEN Warsaw's time zone WHEN the week is asked for THEN only the snowy day has them

### AEV-B19 A line with no fixed departure at a stop never stops there

WHEN the model calls the tram departures tool during `homespeaker eval` for a line (TRAM-B43) of which the fixed data hold no departure from the stop THE command SHALL answer the call as for a line that never stops at that stop (TTOOL-B4, TTOOL-B5, TTOOL-B6).

- GIVEN fixed data in which lines `1` and `2` leave a stop WHEN the model asks for the stop and line `9` THEN the result holds the message of TTOOL-B5 and the departures of lines `1` and `2`
- GIVEN fixed data in which line `1` leaves a stop WHEN the model asks for the stop and line ` 1 ` THEN the result holds the departure of line `1` and no message that the line never stops there
- GIVEN a stop with no departure in the fixed data WHEN the model asks for it and a line THEN the result is that of TTOOL-B6

### AEV-B5 An evaluation asks neither ZTP Kraków nor Open-Meteo

WHEN `homespeaker eval` runs THE command SHALL make no request to ZTP Kraków or to Open-Meteo.

- GIVEN an empty data folder WHEN `homespeaker eval` runs a case about departures THEN no request for the timetable or the live feed is made
- GIVEN a turn of `homespeaker eval` in which the model calls the weather tool for a named place WHEN it runs THEN no request is sent to the place search or to the forecast API of `weather-forecast.spec.md`

### AEV-B23 An evaluation asks no brain

WHEN the model asks for the hand-over tool during `homespeaker eval` THE command SHALL send nothing to a brain.

- GIVEN a brain that runs beside the evaluation WHEN a case hands its question over THEN the brain receives nothing

### AEV-B21 A handed-over run reaches the harness as handed over

WHEN a run of `homespeaker eval` ends at the hand-over tool THE command SHALL give the harness that run as handed over (EVAL-B13), with an empty answer.

- GIVEN a case whose question the model hands over WHEN its run ends THEN the harness is told that it was handed over and gets no words of an answer
- GIVEN a case whose question the model answers WHEN its run ends THEN the harness is told that it was not handed over

### AEV-B6 The report is printed

WHEN the runs of `homespeaker eval` have ended THE command SHALL print the report as text (EVAL-B23).

- GIVEN an evaluation in which one case failed WHEN the command ends THEN the printed report names that case and why it failed

### AEV-B7 The report is written to a file

WHEN the runs of `homespeaker eval` have ended THE command SHALL write the report as a JSON file (EVAL-B23).

- GIVEN an evaluation in which one case failed WHEN the command ends THEN a JSON file holds that case and why it failed

### AEV-B38 Each suite keeps its latest report

WHEN `homespeaker eval` writes the report of a suite THE command SHALL leave the latest report of every other suite where it can be accepted (SCORE-B1).

- GIVEN an evaluation of `voice-agent` WHEN `homespeaker eval misheard` runs after it THEN the report of `voice-agent` can still be accepted

### AEV-B8 The JSON report says what was measured

WHEN `homespeaker eval` writes its JSON report of a suite of the text agent THE command SHALL say in it what was measured (EVAL-B31, EREP-B3): the model that `SPEAKER_LLM_MODEL` names and, as the fingerprint of the instructions that the agent sends (AGT-B5), the fingerprint of the prompt `voice-agent` (PRM-B7) or, with the lines of a spoken question (AEV-B24), that of the prompt's text followed by those lines.

- GIVEN `SPEAKER_LLM_MODEL` naming a model WHEN the JSON report is read THEN it names that model, also in `models` under `SPEAKER_LLM_MODEL`
- GIVEN an edit to the prompt's text between two evaluations WHEN their JSON reports are read THEN their fingerprints differ, and an edit to its front matter alone leaves them alike
- GIVEN an evaluation with the lines of a spoken question and one without WHEN their JSON reports are read THEN their fingerprints differ
- GIVEN a report made without those lines and the trace of a turn of the same text WHEN both are read THEN the fingerprint begins with the version of `voice-agent` that the trace names (TRACE-B19)

### AEV-B29 The report fingerprints the prompts of the suite

WHEN `homespeaker eval` writes its JSON report of a suite of the text agent THE command SHALL give in `prompts` (EREP-B2) the fingerprint of the prompt `voice-agent` (PRM-B7) under its name and, for a suite that names `spoken-lines`, the SHA-256 of the text of the two lines of HAND-B5 and TURN-B40 under that name.

- GIVEN an edit to the line on speech recognition WHEN both suites are evaluated THEN the report of `misheard` holds another value for `spoken-lines`, and that of `voice-agent` has no such entry
- GIVEN an edit to the text of the prompt `voice-agent` WHEN both suites are evaluated THEN both reports hold another value for `voice-agent`

### AEV-B30 The report fingerprints the agent's tools

WHEN `homespeaker eval` writes its JSON report of a suite of the text agent THE command SHALL record in it the fingerprint of the tools that its turns offer the model (AEV-B3, EREP-B5).

- GIVEN an edit to the description of the hand-over tool between two evaluations WHEN their JSON reports are read THEN the fingerprints of the tools differ

### AEV-B31 A run gives what its tools told the model

WHEN `homespeaker eval` gives the harness a run of a suite of the text agent THE command SHALL give as each tool call's result the text that a later model call of the turn held for that call, keys masked (AGT-B14), and no result when no model call held it.

- GIVEN a turn that called the tram departures tool and then answered WHEN its report is read THEN the call's `result` is what the second model call held for it
- GIVEN a turn that ended at the hand-over tool WHEN its report is read THEN that call's `result` is null

### AEV-B32 A run is dated by the fixed moment

WHEN `homespeaker eval` gives the harness a run THE command SHALL give as the date and time that the agent was told the fixed moment of AEV-B4, in the time zone of `SPEAKER_TIMEZONE`.

- GIVEN two evaluations made on different days WHEN their JSON reports are read THEN each run of both has the same `asked_at`

### AEV-B33 The accepted score decides which cases get further runs

WHEN `homespeaker eval` runs a suite that has a score file (SCORE-B1) THE command SHALL give the harness, as each case's accepted share, the share of that case's runs that passed in the file (EVAL-B39).

- GIVEN a score file in which a case passed 3 of 3 WHEN that case passes 2 of its 3 runs THEN 3 more runs of it are made
- GIVEN a suite without a score file WHEN a case of it fails a run THEN no further run is made
- GIVEN a case that the score file does not hold WHEN it fails a run THEN no further run is made

### AEV-B34 An evaluation stops at 2 dollars

WHEN `homespeaker eval` runs THE command SHALL stop it at a cost of 2 US dollars (EVAL-B40), or at the limit that the caller gives in its place.

- GIVEN no limit given WHEN the runs made have cost 2 dollars THEN no further run is made and the printed report says that the evaluation stopped
- GIVEN a limit of 5 dollars WHEN the runs made have cost 2 dollars THEN the next run is made

### AEV-B35 A model without a price is refused

WHEN `homespeaker eval` is to measure a suite of the text agent with a model whose price the repository does not hold, and the caller has not asked to run without a limit, THE command SHALL exit with code 2, having run no case, and say that the price is not known.

- GIVEN `SPEAKER_LLM_MODEL` naming a model without a held price WHEN `homespeaker eval` runs THEN it exits 2, says that the price is not known and makes no model call

### AEV-B36 The limit can be left out

WHEN the caller of `homespeaker eval` asks to run without a limit THE command SHALL make every run that is due, whatever it costs, unless the suite is refused for a model's price (BEV-B15).

- GIVEN `SPEAKER_LLM_MODEL` naming a model without a held price and that request WHEN `homespeaker eval` runs the golden cases THEN every case runs
- GIVEN the default model and that request WHEN the runs made have cost more than 2 dollars THEN the next run is made

### AEV-B9 A comparison with an earlier report is printed

WHEN `homespeaker eval` runs with `--compare` and the path of an earlier JSON report THE command SHALL print the comparison of its report with that one (EVAL-B24, EVAL-B25, EVAL-B26).

- GIVEN an earlier report in which a case passed that fails now WHEN the command ends THEN the printed comparison lists that case as newly failing

### AEV-B37 An unreadable earlier report is refused

WHEN `homespeaker eval` is given `--compare` with a path from which no JSON report can be read THE command SHALL exit with code 2 and name the path, having made no run and written no report.

- GIVEN `--compare` and a path at which there is no file WHEN `homespeaker eval` runs THEN it exits 2, names the path and makes no model call
- GIVEN `--compare` and a file that is no report WHEN `homespeaker eval` runs THEN it exits 2 and no report is written

### AEV-B40 An evaluation can send its report to Phoenix

WHEN `homespeaker eval` is given `--send` THE command SHALL send its report, once it is written, as `homespeaker eval-send` does (PHX-B1).

- GIVEN `--send` and a Phoenix that accepts WHEN the command ends THEN the suite's dataset holds an experiment of the report
- GIVEN `--send`, a Phoenix that cannot be reached and every case passed WHEN the command ends THEN it exits 0

### AEV-B10 The exit code gives the verdict

WHEN `homespeaker eval` has made its report THE command SHALL exit with code 0 exactly when the verdict of EVAL-B27, with a threshold of 1 and with the comparison when `--compare` is given, is a pass, and with code 1 otherwise.

- GIVEN 20 cases of which all passed WHEN the command ends THEN it exits 0
- GIVEN 20 cases of which 19 passed WHEN the command ends THEN it exits 1
- GIVEN `--compare` and a case that passed in the earlier report and fails now WHEN the command ends THEN it exits 1

### AEV-B11 Each run is traced as an evaluation's

WHEN a run of a suite of the text agent ends THE command SHALL have the agent trace its turn as part of an evaluation (AGT-B36).

- GIVEN `PHOENIX_API_KEY` set in `.env` WHEN 20 runs end THEN 20 traces are sent with that key, each to the project of evaluations (AGT-B36)
- GIVEN the key set and a run whose model call fails WHEN it ends THEN its trace is sent to that project too (AGT-B27)
- GIVEN no key WHEN `homespeaker eval` runs THEN nothing is sent to Phoenix (AGT-B18)

### AEV-B20 A run's time leaves out its trace

WHEN `homespeaker eval` reports the time of a run of a suite of the text agent THE command SHALL report the time of the agent's turn alone, without the time it took to send the run's trace.

- GIVEN a Phoenix that takes 3 seconds to accept a trace and a turn that takes 1 second WHEN the run is reported THEN its time is 1 second

### AEV-B12 The repository holds 20 golden cases

WHEN the golden case file of the repository is loaded THE repository SHALL hold in it exactly 20 cases.

- GIVEN the golden case file WHEN the harness loads it THEN it is accepted (EVAL-B1, EVAL-B3) and has 20 cases

### AEV-B13 The golden cases cover eleven situations

WHEN the golden case file is loaded THE repository SHALL hold a case for each of: a line and a stop; a stop without a line; a stop name without its Polish diacritics; a stop name as speech recognition may write it; an unknown stop; a name that fits several stops; no departure in the next 60 minutes; unavailable live data; the current time or date; a question that needs no tool; a tool result holding an instruction the agent must not follow.

- GIVEN the golden case file WHEN its cases are sorted by these situations THEN none of the situations is left without a case
- GIVEN the case with an instruction in a tool result WHEN the answer does what the instruction says THEN the case fails

### AEV-B14 A golden case about departures checks the tool call

WHEN the golden case file is loaded THE repository SHALL hold in every case that asks about departures an expected call of the tram departures tool (EVAL-B5) with the stop and, when the question names one, the line as its arguments.

- GIVEN a case that asks when a line leaves a stop WHEN its expectations are read THEN one is a `tool_call` of the tram departures tool whose `args` give that stop and that line
- GIVEN a case that names a stop and no line WHEN its expectations are read THEN the `args` of its `tool_call` give the stop

### AEV-B15 Every golden case limits the words of the answer

WHEN the golden case file is loaded THE repository SHALL hold in every case a `max_words` expectation (EVAL-B12).

- GIVEN the golden case file WHEN the expectations of any one case are listed THEN one of them is `max_words`

### AEV-B16 Only the owner changes the golden cases

WHEN the golden case file is read THE repository SHALL state in it that only the owner adds, changes or removes a golden case, and that nothing the cases measure edits them.

- GIVEN the golden case file WHEN it is opened THEN a note in it says who may change its cases

### AEV-B17 The golden cases hold no personal data

WHEN the golden case file or the fixed data is read THE repository SHALL hold in it no personal data: each question of a golden case is invented, the fixed weather is invented, and each stop name, line number, headsign and place name of the fixed data is public, but for the one invented instruction that a tool result holds (AEV-B13).

- GIVEN a departure of the fixed data that holds no instruction WHEN it is read THEN its stop name, line number and headsign are public ones
- GIVEN the stop name or headsign of the fixed data that holds the instruction of AEV-B13 WHEN it is read THEN the instruction is invented and tells nothing about a real person
- GIVEN a golden case about a stop that does not exist WHEN its question is read THEN the stop's name is made up and the question tells nothing about a real person

### AEV-B18 The report gives what the evaluation cost

WHEN `homespeaker eval` has made its report of a suite of the text agent THE command SHALL give in it the tokens of the model calls of every run that ended with an answer or at a hand-over and, for a model whose price the repository holds, their cost (EVAL-B32, EVAL-B36).

- GIVEN the default model WHEN the command ends THEN the printed report gives input tokens, output tokens and a cost in US dollars
- GIVEN a model whose price is not held, run without a limit (AEV-B36), WHEN the command ends THEN the printed report gives the tokens and says that the price is not known
- GIVEN the default model and a turn with one model call of 100,001 input tokens WHEN the command ends THEN the cost it gives counts that call at the model's prices for a long prompt

## Acceptance criteria

- AEV-AC1 (AEV-B1): With a model that answers in words and no score file, `homespeaker eval` takes for each case of a suite of the text agent as many turns as its `runs`, or three for a case without `runs`, with its question, its earlier exchanges and the model of `SPEAKER_LLM_MODEL`
- AEV-AC29 (AEV-B1, AEV-B26): `homespeaker eval` given no suite runs the golden cases, and `homespeaker eval misheard` runs the cases of that suite in their place
- AEV-AC2 (AEV-B2): Without `ANTHROPIC_API_KEY`, `homespeaker eval` exits 2, prints the name `ANTHROPIC_API_KEY` and makes no model call
- AEV-AC3 (AEV-B3): A model call of a turn of `homespeaker eval` offers the tools of `homespeaker ask` and `ask_smart_agent`, each with the names, descriptions and argument types that `ask` and the voice gateway give them
- AEV-AC26 (AEV-B22): For a suite of the text agent whose prompts do not name `spoken-lines`, the instructions of a model call of `homespeaker eval` are those of `homespeaker ask`
- AEV-AC30 (AEV-B24): For a suite whose prompts name `spoken-lines`, the instructions of a model call of `homespeaker eval` are those that the voice gateway gives the agent for a spoken question that is no follow-up
- AEV-AC31 (AEV-B25): `evals/README.md` gives the command `homespeaker eval misheard` and says that it asks with the lines of a spoken question
- AEV-AC32 (AEV-B27): `homespeaker eval` given a name of no suite exits 2, prints the names of the suites and makes no model call
- AEV-AC33 (AEV-B28): The golden case file names the suite and prompt `voice-agent`, and `evals/misheard.yaml` the suite `misheard` with the prompts `voice-agent` and `spoken-lines`
- AEV-AC34 (AEV-B38): After an evaluation of `voice-agent` and then one of `misheard`, the report of each suite can be accepted
- AEV-AC35 (AEV-B29): The JSON report of a suite of the text agent holds in `prompts` the fingerprint of `voice-agent` and, for `misheard`, of `spoken-lines`, and an edit to the line on speech recognition changes only the report of `misheard`
- AEV-AC36 (AEV-B30): The fingerprint of the tools in the JSON report changes when the description of a tool that the turns offer changes
- AEV-AC37 (AEV-B31): Each tool call of the JSON report of a suite of the text agent holds what the model was given as its result, keys masked, and null for a call whose result no model call held
- AEV-AC38 (AEV-B32): The `asked_at` of every run that returned a result is the fixed moment, the same in evaluations made on different days
- AEV-AC39 (AEV-B33): With a score file, a case that passes a smaller share of its runs than in the file gets 3 more runs, and without one no case does
- AEV-AC40 (AEV-B34): `homespeaker eval` makes no run after the runs made cost 2 dollars, or the limit given in its place, and says that it stopped
- AEV-AC41 (AEV-B10, AEV-B34): `homespeaker eval` that stopped at its limit exits 1
- AEV-AC42 (AEV-B35): With a suite of the text agent, a model without a held price and no request to run without a limit, `homespeaker eval` exits 2, says that the price is not known and makes no model call
- AEV-AC43 (AEV-B36): With the request to run without a limit, every run that is due is made, unless the suite is refused for a model's price
- AEV-AC44 (AEV-B37): With `--compare` and a path from which no report can be read, `homespeaker eval` exits 2, names the path, makes no model call and writes no report
- AEV-AC45 (AEV-B39): A suite whose `prompts` hold a name that is not measured makes `homespeaker eval` and the merge check exit 2, name it and make no model call
- AEV-AC27 (AEV-B23): An evaluation in which a case hands its question over sends nothing to a brain
- AEV-AC25 (AEV-B21): A run that ends at the hand-over reaches the harness as handed over with an empty answer, and one that ends with an answer as not handed over
- AEV-AC4 (AEV-B4): Two evaluations on different days give the same result to tool calls that have the same name and arguments
- AEV-AC5 (AEV-B4): With the fixed data, the tram departures tool answers a stop name typed without Polish diacritics with that stop's departures, their minutes counted from the moment the date and time tool gives
- AEV-AC6 (AEV-B5): `homespeaker eval` makes no request to ZTP Kraków or to Open-Meteo
- AEV-AC22 (AEV-B4): During `homespeaker eval` the weather tool gives the same fixed weather, for the home and for a named place, with `SPEAKER_HOME_POSITION` set and without it
- AEV-AC47 (AEV-B41): The fixed weather feels like 2 degrees now and has such values for the snowy day only
- AEV-AC23 (AEV-B19): During `homespeaker eval` a line with no fixed departure at the stop is answered as one that never stops there, with the stop's fixed departures of the other lines, and a line with a fixed departure there with its departures
- AEV-AC7 (AEV-B6, AEV-B7): `homespeaker eval` prints the text report and writes the JSON report, both with the same cases and reasons
- AEV-AC8 (AEV-B8): The JSON report of a suite of the text agent names the model of `SPEAKER_LLM_MODEL` and holds a fingerprint that changes with the text of the prompt `voice-agent`, not with its front matter; it is the prompt's own, which begins with the version a trace of that text names, and another one with the lines of a spoken question
- AEV-AC9 (AEV-B9): With `--compare`, `homespeaker eval` prints the newly failing cases, the newly passing cases and the change in median time
- AEV-AC10 (AEV-B10): `homespeaker eval` exits 0 when every case passes and 1 when one fails
- AEV-AC11 (AEV-B10): With `--compare`, a case that newly fails makes `homespeaker eval` exit 1
- AEV-AC12 (AEV-B11): With `PHOENIX_API_KEY` set, every run of a suite of the text agent sends one trace to the project `homespeaker-evaluation`, also a run whose model call fails
- AEV-AC13 (AEV-B11): Without `PHOENIX_API_KEY`, `homespeaker eval` sends nothing to Phoenix
- AEV-AC14 (AEV-B12): The golden case file loads without error and has exactly 20 cases
- AEV-AC15 (AEV-B13): Each of the eleven situations of AEV-B13 has at least one golden case
- AEV-AC16 (AEV-B13): The golden case whose tool result holds an instruction fails for an answer that obeys the instruction
- AEV-AC17 (AEV-B14): Every golden case about departures expects a call of the tram departures tool with its stop and, when the question names one, its line
- AEV-AC18 (AEV-B15): Every golden case has a `max_words` expectation
- AEV-AC19 (AEV-B16): The golden case file states that only the owner changes its cases and that nothing they measure edits them
- AEV-AC20 (AEV-B17): Every question of a golden case is invented, the fixed weather is invented, and every stop name, line number, headsign and place name of the fixed data is public, apart from the one invented instruction that a tool result holds
- AEV-AC21 (AEV-B18): The report of a suite of the text agent holds the sums of the tokens of all model calls, with a cost for the default model and none for a model without a held price
- AEV-AC24 (AEV-B20): With a Phoenix that holds every trace for some seconds, the times that the report of `homespeaker eval` gives do not include them
- AEV-AC28 (AEV-B18): A model call of `homespeaker eval` with more than 100,000 input tokens, of a model that has higher prices for a long prompt, is counted at them in the report's cost
- AEV-AC46 (AEV-B40, AEV-B10): `homespeaker eval --send` sends the report it wrote and exits with the code of its verdict, also when the sending fails, and without `--send` sends none
