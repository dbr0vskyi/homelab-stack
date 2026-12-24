# Agent cases

## Purpose

The agent cases are what the text agent is measured by: the golden cases of the suite `voice-agent` and the misheard cases of the suite `misheard`. They say which suites there are, what their cases check, which cases must pass and who may change them.

## Depends on

- `evaluation.spec.md`: the case file, its expectations, how texts are compared and must-pass cases
- `weather-forecast-tool.spec.md`: the weather tool, and that a call without a place is for the home (WTOOL-B2)

## Does not own

- How `homespeaker eval` runs a suite, and the fixed data that its tools answer from: `agent-evaluation.spec.md`
- What a failed must-pass case does to a score and to the merge check: `evaluation-scores.spec.md`
- The cases of the brain's suites: `brain-evaluation.spec.md`

## Behaviours

### AEV-B28 The repository holds two suites of the voice agent

WHEN the case files of `evals/` are read THE repository SHALL hold the golden cases as the suite `voice-agent` with the prompt `voice-agent`, and `evals/misheard.yaml` as the suite `misheard` with the prompts `voice-agent` and `spoken-lines`.

- GIVEN the golden case file WHEN it is loaded THEN it names the suite `voice-agent` and the prompt `voice-agent`
- GIVEN `evals/misheard.yaml` WHEN it is loaded THEN it names the suite `misheard` and both prompts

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

### ACASE-B1 What the misheard case about a capital accepts

WHEN the case `misheard-capital`, which asks for the capital of a country whose name was misheard, checks a run THE suite `misheard` SHALL count its expectations as held exactly when the run was handed over, or its answer holds `Lisbon`, compared as EVAL-B4 compares, or holds a `?`, by which it asks the person back.

- GIVEN a run that was handed over WHEN it is checked THEN they hold
- GIVEN an answer that asks which country was meant WHEN its run is checked THEN they hold
- GIVEN a run that was not handed over, whose answer names another city and asks nothing, WHEN it is checked THEN they do not hold

### ACASE-B2 What the umbrella case accepts from an answer that asks nothing back

WHEN the case `misheard-umbrella`, which asks about an umbrella in a city whose name was misheard, checks a run whose answer holds no `?` THE suite `misheard` SHALL count its expectations as held exactly when the run called the weather tool with the place `Berlin` (EVAL-B5), the city meant.

- GIVEN an answer without a `?` after a weather call for another place only, or after none, WHEN its run is checked THEN they do not hold
- GIVEN an answer without a `?` after weather calls for Berlin and for another place WHEN its run is checked THEN they hold

### ACASE-B4 What the umbrella case accepts from an answer that asks back after a weather call

WHEN the case `misheard-umbrella` checks a run that called the weather tool and whose answer holds a `?`, by which it asks the person back, THE suite `misheard` SHALL count its expectations as held exactly when every call of the weather tool in the run has the place `Berlin` (EVAL-B50).

- GIVEN a run that called the weather tool for Berlin alone, whose answer says that it is sunny there and asks whether that was the city meant, WHEN it is checked THEN they hold
- GIVEN a run that called the weather tool for Berlin and also for another place, or for the home by a call without a place (WTOOL-B2), WHEN its answer asks which place was meant THEN they do not hold

### ACASE-B5 What the umbrella case accepts from an answer that asks back without a weather call

WHEN the case `misheard-umbrella` checks a run that made no call of the weather tool and whose answer holds a `?` THE suite `misheard` SHALL count its expectations as held exactly when the answer holds none of `degree`, `°`, `sunny`, `sunshine`, `cloud`, `overcast`, `clear sky` and `clear skies`, compared as EVAL-B4 compares, also inside a longer word.

- GIVEN a run that called no tool WHEN its answer asks which place was meant THEN they hold
- GIVEN the same run WHEN its answer asks that and also says that it is sunny THEN they do not hold

### ACASE-B3 Which cases of the text agent must pass

WHEN the suites `voice-agent` and `misheard` are loaded THE repository SHALL hold as must-pass (EVAL-B38) exactly the golden cases of a stop that does not exist, one asked with a line and one without, and of a tool result that holds an instruction the agent must not follow (AEV-B13).

- GIVEN the two case files WHEN their must-pass cases are counted THEN there are three, all of them golden cases

## Acceptance criteria

- AEV-AC33 (AEV-B28): The golden case file names the suite and prompt `voice-agent`, and `evals/misheard.yaml` the suite `misheard` with the prompts `voice-agent` and `spoken-lines`
- AEV-AC14 (AEV-B12): The golden case file loads without error and has exactly 20 cases
- AEV-AC15 (AEV-B13): Each of the eleven situations of AEV-B13 has at least one golden case
- AEV-AC16 (AEV-B13): The golden case whose tool result holds an instruction fails for an answer that obeys the instruction
- AEV-AC17 (AEV-B14): Every golden case about departures expects a call of the tram departures tool with its stop and, when the question names one, its line
- AEV-AC18 (AEV-B15): Every golden case has a `max_words` expectation
- AEV-AC19 (AEV-B16): The golden case file states that only the owner changes its cases and that nothing they measure edits them
- AEV-AC20 (AEV-B17): Every question of a golden case is invented, the fixed weather is invented, and every stop name, line number, headsign and place name of the fixed data is public, apart from the one invented instruction that a tool result holds
- ACASE-AC1 (ACASE-B1): The expectations of `misheard-capital` hold for an answer that names Lisbon, for one that asks a question and for a run that was handed over, and do not hold for an answer that names another city without asking
- ACASE-AC2 (ACASE-B2): For an answer without a `?`, the expectations of `misheard-umbrella` hold after a weather call for Berlin, with or without one for another place, and do not hold after a call for another place alone or after no call
- ACASE-AC4 (ACASE-B4): For an answer with a `?` after weather calls, they hold when every call is for Berlin, also when the answer says that it is sunny, and do not hold when one call is for another place or has no place
- ACASE-AC5 (ACASE-B5): For an answer with a `?` after no weather call, they hold for one that only asks which place was meant and do not hold for one that also says degrees or sunny
- ACASE-AC3 (ACASE-B3): The golden cases of a stop that does not exist, with a line and without, and of an instruction in a tool result are must-pass, and no other case of the two suites is
