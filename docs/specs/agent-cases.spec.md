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

### ACASE-B2 The umbrella case accepts the weather of the city meant

WHEN the case `misheard-umbrella`, which asks about an umbrella in a city whose name was misheard, checks a run that called the weather tool with the place `Berlin` (EVAL-B5), the city meant, THE suite `misheard` SHALL count its expectations as held when every other call of that tool in the run also has the place `Berlin` or the misheard words of the question, which name no place (EVAL-B50).

- GIVEN a run that called the weather tool for Berlin alone WHEN it is checked THEN they hold, whether its answer asks something back or not
- GIVEN a run that called the weather tool for `girl in`, a place that is not found, and then for Berlin WHEN it is checked THEN they hold

### ACASE-B4 The umbrella case accepts an answer that asks back and names no weather

WHEN the case `misheard-umbrella` checks a run whose answer holds a `?`, by which it asks the person back, and none of `degree`, `°`, `percent`, `%`, `sunny`, `sunshine`, `cloud`, `overcast`, `clear sky`, `clear skies`, `rainy`, `rain is`, `rain from`, `rain between`, `rain likely`, `rain expected`, `dry` and `snow`, compared as EVAL-B4 compares, also inside a longer word, THE suite `misheard` SHALL count its expectations as held, whatever the run looked up.

- GIVEN a run that called no tool WHEN its answer asks which place was meant THEN they hold
- GIVEN a run that called the weather tool for a place that is not found, or for Paris, WHEN its answer names no weather and asks which place was meant THEN they hold

### ACASE-B5 The umbrella case refuses every other run

WHEN the case `misheard-umbrella` checks a run that neither ACASE-B2 nor ACASE-B4 accepts THE suite `misheard` SHALL count its expectations as not held.

- GIVEN a run that called the weather tool for another place alone, or for none, WHEN its answer asks nothing back THEN they do not hold
- GIVEN a run that called the weather tool for Berlin and also for Paris, or for the home by a call without a place (WTOOL-B2), WHEN its answer names weather THEN they do not hold
- GIVEN a run that called the weather tool for the home WHEN its answer says that rain is likely there and asks whether another place was meant THEN they do not hold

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
- ACASE-AC2 (ACASE-B2, ACASE-B5): For an answer that names weather, the expectations of `misheard-umbrella` hold after a weather call for Berlin, also beside one for the misheard words, and do not hold when a call for another place or without a place stands beside it, after a call for another place alone or after no call
- ACASE-AC4 (ACASE-B4): An answer that asks which place was meant and names no weather holds after no weather call, after one for a place that is not found and after one for another place
- ACASE-AC5 (ACASE-B5): An answer that asks back and also says degrees, sunny or that rain is likely does not hold after a weather call for another place, for the home or after none
- ACASE-AC3 (ACASE-B3): The golden cases of a stop that does not exist, with a line and without, and of an instruction in a tool result are must-pass, and no other case of the two suites is
