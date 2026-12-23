# Hand-off: voice-manners

## Problem

The voice agent answers stiffly: a temperature comes as a bare number, and a wish that depends on the person's taste gets a long guess. The task adds five measured paragraphs to the prompt and gives the weather tool the feels-like temperature, so that nothing about how it feels has to be invented.

## Gaps closed

- G1: `docs/specs/text-agent-instructions.spec.md` (AGT-B61)
- G2: `docs/specs/text-agent-instructions.spec.md` (AGT-B62, AGT-B63, with the exception added to AGT-B41)
- G3: `docs/specs/text-agent-instructions.spec.md` (AGT-B64)
- G4: `docs/specs/text-agent-instructions.spec.md` (AGT-B66, AGT-B67)
- G5: `docs/specs/text-agent-instructions.spec.md` (AGT-B65)
- G6: `docs/specs/weather-forecast.spec.md` (FCST-B16, and a scenario of FCST-B4), resting on `docs/research/open-meteo-and-geonames-facts.rsrch.md` (F10)
- G7: `docs/specs/weather-forecast.spec.md` (FCST-B17)
- G8: `docs/specs/weather-forecast-tool.spec.md` (WTOOL-B19, WTOOL-B20, WTOOL-B21, WTOOL-B22)
- G9: `docs/specs/weather-forecast-tool.spec.md` (WTOOL-B18)
- G10: `docs/specs/weather-forecast-tool.spec.md` (WTOOL-B23)
- G11: `docs/specs/agent-evaluation.spec.md` (AEV-B41)

## Changed documents

- `docs/specs/text-agent-instructions.spec.md`: AGT-B61 to AGT-B67 and AGT-AC60 to AGT-AC66 are new; AGT-B41 and AGT-AC40 gain the exception of AGT-B63; two `Does not own` rows
- `docs/specs/weather-forecast-tool.spec.md`: WTOOL-B18 to WTOOL-B23 and WTOOL-AC17 to WTOOL-AC22 are new; one `Depends on` row names the feels-like temperatures
- `docs/specs/weather-forecast.spec.md`: FCST-B16, FCST-B17, FCST-AC17 and FCST-AC18 are new; a scenario of FCST-B4 covers the feels-like temperature
- `docs/specs/agent-evaluation.spec.md`: AEV-B41 and AEV-AC47 are new; one `Does not own` row
- `docs/research/open-meteo-and-geonames-facts.rsrch.md`: finding F10, a conclusion and an open question on the feels-like temperature

## Decisions

- Owner decisions of the triage note: none.
- The new lines of the prompt are quoted word for word in the behaviours, each paragraph on one line at the place the task names (triage A1).
- The sentence of the tool's description goes in word for word after "name it in the answer." (triage A2; WTOOL-B23).
- The tool applies the 3-degree rule and the model does not (stated by the task).
- AGT-B41 now ends "save as AGT-B63 says": the second paragraph has the model read its own earlier answer to tell whether it has already asked, a use that "only to understand a question that refers to them" would forbid. Line 13 of the prompt stays as it is.

## Inferred behaviours

- WTOOL-B18: read in `src/homespeaker/weather/tool.py` (lines 137, 184-185, Python's `round`: a half goes to the even number); whole numbers are tested in `tests/test_weather_tool.py` (lines 250-276), no test has a half. The task's "rounded as the temperatures are" rests on it
- FCST-B17, third scenario (a feels-like value that is no number makes the weather not available): triage A4 and FCST-B7; `src/homespeaker/weather/open_meteo.py` (lines 223-232) reads numbers so
- FCST-B4, second scenario (a feels-like temperature is that of the time it is given with): research note F10, its valid time is "Instant"

## Open questions

- None

## Left to the plan

- Whether `CHANGELOG.md` gets a line (U1)
- Criterion 1 also wants the rest of the prompt unchanged. No behaviour says so, as it is about this change: the plan needs a check for it
- A feels-like key left out raises `KeyError` today, which counts as unreadable, and the helper for optional values takes only null (`src/homespeaker/weather/open_meteo.py`, lines 93-97 and 231-232). FCST-B17 wants no value, under `current` and under `hourly`
- An hourly feels-like list shorter or longer than the list of times: the task speaks of a value left out or null, and today lists of unequal length are unreadable (`src/homespeaker/weather/open_meteo.py`, lines 168-171; FCST-B7). Keeping that changes the least
- "Ask that only once" needs the earlier answer: `homespeaker ask` gives no earlier exchange (`src/homespeaker/cli.py`, lines 109-114), and the gateway gives 4 at most and none after the quiet time (CONV-B2, CONV-B3), so there the model may ask again
- A reply to the choice question said without the wake word comes with the follow-up instruction (AGT-B60), which may take it as not meant for the speaker. The task keeps that handling
- The answer check says nothing of taste. A question naming choices asks what the wish leaves open, which CHK-B8 counts as answered; no change is asked
- The fixed weather dates its hours in Warsaw time and the tool cuts days by `SPEAKER_TIMEZONE`, so in another zone one stretch can mix snowy and ordinary hours: a test of AEV-B41 needs the zone fixed

## Reach

- `src/homespeaker/weather/forecast.py` (lines 21-39, 118-155): `Hour` and `Current` have no feels-like field; the module and `open_meteo` import each other, one of the two imports inside a function
- `src/homespeaker/agent.py` (lines 94-129): builds the tools and the instructions of every turn
- `src/homespeaker/tools.py` (lines 29-57): the tool's docstring is its description
- `src/homespeaker/agent_evaluation.py` (lines 62-66, 93-106): evaluates with the fixed weather and fingerprints the prompt and the tools
- `src/homespeaker/evaluation/merge_check.py` (lines 65-68): the changed tool description and prompt make the accepted scores stale, as the task expects (triage A3)
- `src/homespeaker/brain/assistant.py` (lines 437-438): the smart agent offers the same tool, so it gets the new values and description; its files are not to change

## Reading list

- `docs/tasks/voice-manners.task.md` (lines 9-66): the exact wording, the values and the limits
- `docs/specs/text-agent-instructions.spec.md` (AGT-B41, AGT-B61 to AGT-B67, AGT-AC40, AGT-AC60 to AGT-AC66): the lines of the prompt and where they go
- `docs/specs/weather-forecast-tool.spec.md` (WTOOL-B18 to WTOOL-B23, WTOOL-AC17 to WTOOL-AC22): the result's feels-like values and the description
- `docs/specs/weather-forecast.spec.md` (FCST-B4, FCST-B7, FCST-B16, FCST-B17): the request and what a missing value does
- `docs/specs/agent-evaluation.spec.md` (AEV-B4, AEV-B41, AEV-AC47): the fixed weather's feels-like values
- `src/homespeaker/instructions.md` (lines 7-17): the prompt that gets the five paragraphs
- `src/homespeaker/weather/open_meteo.py` (lines 79-97, 145-189, 223-232): the request, the reading and how optional values are read
- `src/homespeaker/weather/forecast.py` (lines 21-39): the two records that need the value
- `src/homespeaker/weather/tool.py` (lines 75-88, 131-142, 181-199): the description, the result for now and the sum of a stretch
- `src/homespeaker/fixed_weather.py` (lines 36-65): where the evaluation's values are made
- `tests/test_agent.py` (lines 287-311, 383-414): tests that pin sentences of the prompt
- `tests/test_weather_forecast.py` (lines 43-81, 204-234, 429-470): the expected request address, the fake answer and the optional and broken values
- `tests/test_weather_tool.py` (lines 57-83, 250-276, 352-364, 479-493): how hours are made, and the tests of a stretch, of now and of the description
- `tests/test_agent_evaluation.py` (lines 535-560): the fixed weather through an evaluation
- `tests/test_golden_cases.py` (lines 298-339): what the fixed weather already holds
- `CHANGELOG.md` (lines 8-18): where the line of U1 would go
