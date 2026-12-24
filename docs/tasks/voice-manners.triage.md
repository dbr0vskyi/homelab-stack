# Triage: voice-manners

## Task

Source: `docs/tasks/voice-manners.task.md`. The voice agent's prompt gets five new paragraphs for a more natural tone, and the weather tool gives the feels-like temperature.

## Acceptance criteria

1. Every model call of the voice agent carries the five paragraphs above, word for word and at the places named, and the rest of the prompt is unchanged.
2. Each forecast request asks Open-Meteo for the feels-like temperature of the present moment and of each hour.
3. Asked for now, the tool's result holds the rounded feels-like value when it differs from the rounded temperature by 3 degrees or more, above or below it, and holds no feels-like value when it differs by 2 or less.
4. For each stretch of hours reported as one, the result holds the lowest feels-like value only when it differs from the stretch's lowest temperature by 3 degrees or more, and the highest only when it differs from the stretch's highest temperature by 3 degrees or more, each rounded as the temperatures are.
5. When the service gives no feels-like value for the present moment, the result for now has none; when it gives none for an hour of a stretch, that stretch has none. In both cases the rest of the result is what it is today.
6. The tool's description tells the model what the feels-like values are and when they are given.
7. In an evaluation the fixed weather gives a feels-like value of 2 degrees for now and feels-like values for the snowy day, and none for a stretch of ordinary hours.

## Intent

- Goal: spoken and typed answers of the voice agent sound natural: a temperature comes with what it is like for a person, a wish that depends on taste gets one short question back, and no feels-like value is ever invented
- In scope: the five prompt paragraphs of section 1 of the task, word for word; the feels-like value in the forecast request, the forecast's answer, the weather tool's result and description, and the fixed weather of an evaluation (section 2 of the task)
- Out of scope: any change under `evals/` (cases and accepted scores); any change to `src/homespeaker/brain/`, `src/homespeaker/telegram/`, `src/homespeaker/tracing.py`, `tests/test_trams_speed.py` or the firmware; the smart agent's prompts; the handling of a follow-up and of `SILENT`; the length rules of 25 and 50 words; other lines of the prompt and the lines a program adds for a turn; measuring what the model makes of the instructions; a new dependency
- Assumptions:
  - A1: a "paragraph" of the prompt is one line, and the new ones are added as single lines in the order the task gives them, with no blank lines between, as the existing lines stand. If wrong: the prompt's layout and the test of criterion 1 change
  - A2: the sentence about the tool's description in section 2 of the task is added word for word after "name it in the answer.", and that text is what criterion 6 is measured by. If wrong: the description and its test are reworded, and the operator's measurement no longer fits
  - A3: `homespeaker eval-check` failing on the branch is expected, as the task's Limits say, and the accepted scores are renewed by the operator after the run. If wrong: the branch cannot be merged until the scores are dealt with
  - A4: a feels-like value that is present and not null but cannot be read is treated like any unreadable value of the forecast today (FCST-B7). If wrong: such an answer must still give the weather, and the reading and its spec change

## Existing documents

- `docs/specs/text-agent-instructions.spec.md`: what the voice agent's prompt asks of the model (AGT-B5, B6, B41 to B44, B56 to B60). Says nothing about tone, taste wishes, unknown stops, or how a temperature is worded
- `docs/specs/weather-forecast-tool.spec.md`: what the weather tool takes and gives (WTOOL-B7, B14). Says nothing about feels-like values, rounding or what the description says of the result
- `docs/specs/weather-forecast.spec.md`: the requests to Open-Meteo, their reading and when the weather is not available (FCST-B7). Does not list the values asked for
- `docs/specs/agent-evaluation.spec.md`: AEV-B4, tools answer from fixed data during an evaluation; states no weather values
- `docs/specs/text-agent.spec.md`: AGT-B8, a tool's description is its function's docstring
- `docs/specs/tram-departures-tool.spec.md`: what the tram tool answers for a name that is no stop's (TTOOL-B3, TTOOL-B9)
- `docs/specs/prompts.spec.md`: a model is sent the text of the prompt's file
- `docs/specs/evaluation-scores.spec.md` and `docs/specs/dev-checks.spec.md`: the merge check of scores that the Limits of the task speak of; unchanged

## Uncertainties

- U1 side effects: does the change get a line in `CHANGELOG.md`? Detail of the delivery. Route: plan

## Gaps

- G1 spec gap: tone of an answer (friendly, no familiar form of address, light humour in a chat, nothing made up about the person, no joke about bad news, health, safety, trams or facts). Owner: `docs/specs/text-agent-instructions.spec.md`. Searched `docs/specs/` and `.tempergraph/capabilities.md` for "friendly", "humour", "manners": nothing. Findable
- G2 spec gap: a wish that depends on the person's unknown taste gets one short question naming two or three choices, asked only once. Owner: `docs/specs/text-agent-instructions.spec.md`; AGT-B59 covers only the question back in a talk, and AGT-B41 what earlier exchanges are for. Searched for "taste", "one short question": only AGT-B59. Findable
- G3 spec update: the tram tool is called with a stop name as heard, also one that sounds invented, before saying that no stop has it. Owner: `docs/specs/text-agent-instructions.spec.md`; AGT-B42 asks for the tool on every tram question and does not state this. Findable
- G4 spec gap: how a weather answer words a temperature (everyday words for what it is like; the feels-like number only when the result holds one). Owner: `docs/specs/text-agent-instructions.spec.md`. Searched for "feels", "temperature": only AGT-B57 and AGT-B58, on minus and zero. Findable
- G5 spec gap: a question only about rain, wind or an umbrella is answered without the temperature and how it feels. Owner: `docs/specs/text-agent-instructions.spec.md`. Searched `docs/specs/` for "umbrella": only AGT-B43's prompt sentence about calling the tool, no behaviour on what the answer leaves out. Findable
- G6 spec update: the forecast asks Open-Meteo for the feels-like temperature of the present moment and of each hour. Owner: `docs/specs/weather-forecast.spec.md`. Searched `docs/specs/` for "feels", "apparent": nothing. Findable
- G7 spec update: a feels-like value left out or null leaves the rest of the weather available. Owner: `docs/specs/weather-forecast.spec.md`; FCST-B7 speaks of an unreadable answer and not of an optional value. Findable
- G8 spec update: the weather tool's result holds the feels-like value, for now and for the lowest and highest of a stretch, only when it differs by 3 degrees or more after rounding, and none when a value is missing. Owner: `docs/specs/weather-forecast-tool.spec.md` (WTOOL-B7, WTOOL-B14). Searched for "feels": nothing. Findable
- G9 existing behaviour: the weather tool gives temperatures rounded to whole degrees (`src/homespeaker/weather/tool.py`, `_sum_up` and the result for now), which the new comparison rests on. Owner: `docs/specs/weather-forecast-tool.spec.md`. Searched `docs/specs/` for "round": rounding is stated only for positions, not for temperatures. Findable
- G10 spec gap: what the weather tool's description tells the model about values of its result, here the feels-like values. Owner: `docs/specs/weather-forecast-tool.spec.md`; AGT-B8 states only that the docstring is sent. Searched `docs/specs/` for "description": no behaviour on the weather tool's. Findable
- G11 spec update: the fixed weather of an evaluation holds feels-like values (2 degrees for now; 6 below the temperature on the snowy day; 2 below in every other hour). Owner: `docs/specs/agent-evaluation.spec.md` (AEV-B4), which states no weather values. Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
