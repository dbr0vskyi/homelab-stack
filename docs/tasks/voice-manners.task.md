# The speaker's manners: how it feels outside, light humour, one question back

The voice agent answers correctly but stiffly. A temperature comes as a bare number, and a wish that depends on the person's taste, such as a gift or a film, gets a long guess with a question at its end. This task gives the answers a more natural tone and gives the weather tool the feels-like temperature, so that nothing about it has to be invented.

Everything below was measured by the operator with the real model before this task, with made-up questions, invented weather and the instructions of a spoken turn. No sound was played.

## 1. The prompt

`src/homespeaker/instructions.md` gets five new paragraphs. This wording was tried against ten others: keep it word for word, each paragraph on one line. No other line of the prompt changes, and the lines that a program adds for a turn stay as they are.

Right after the paragraph that ends with "ask one short question back.":

> Be friendly, but use no familiar form of address such as "my friend", "buddy" or "dear". In a chat, a little light humour may go with the answer, but make nothing up about the person. Do not joke about bad news, health or safety, nor in answers about trams or facts.

> When the person asks you to choose something that depends on their taste, such as a gift, a film, a book or a dish to cook, and you do not know that taste, ask one short question that names two or three choices, and nothing else. Ask that only once: when an earlier answer of yours was such a question, name one or two things that fit the reply, in one short sentence without a question, even if the reply is short or leaves the choice to you.

Right after the paragraph that ends with "and never repeat a time from an earlier answer.":

> You do not know which stops there are. Call the tram departures tool with the name as you heard it, even when it sounds invented, and only then say that no stop has it.

Right after the paragraph that ends with "and "zero degrees" for 0.":

> When only rain, wind or an umbrella was asked about, leave out the temperature and how it feels.

> Every answer that gives a temperature also says in a few everyday words what that is like for a person, such as "cold enough for gloves", "cool, so take a jacket" or "warm enough for short sleeves". Only when the result holds a feels-like value, say that number as well, such as "two degrees, but it feels like minus three, so take gloves".

The paragraph about the stops is there because the others need it: without it the model said more often that a stop does not exist without asking the tool.

Results, as answers of answers asked for:

| | before | with it |
|---|---|---|
| a temperature comes with a few everyday words | 8 of 39 | 78 of 78 |
| the feels-like value is said when the tool gives it | no such value | 48 of 48 |
| a feels-like value is said when the tool gives none | 0 of 39 | 0 of 30 |
| words in a weather answer with a temperature, mean | 15.4 | 19.5 |
| words in an answer about rain, wind or an umbrella only, mean | 17.2 | 14.8 |
| a wish that depends on taste gets one question back and no guess | 3 of 15 | 30 of 30 |
| words in the answer to such a wish, mean | 28.7 | 16.0 |
| a second question after the reply | not measured | 0 of 24 |
| the tool is asked about a stop that does not exist | 98 of 120 | 120 of 120 |

## 2. The weather tool

Open-Meteo's forecast API gives `apparent_temperature` in degrees Celsius both under `current` and under `hourly`; one request for Berlin on 23 December 2026 showed both. The request asks for it beside the values it asks for today.

- The result for now holds `feels_like`, rounded as the temperature is, only when it differs from the rounded temperature by 3 degrees or more.
- Each stretch of hours that the result reports as one holds `feels_lowest`, the lowest feels-like value of its hours, only when that differs from the stretch's lowest temperature by 3 degrees or more, and `feels_highest` in the same way for the highest. Both are rounded as the temperatures are, and the rounded values are compared. When an hour of the stretch has no feels-like value, the stretch holds neither.
- A feels-like value that the service leaves out or sends as null, now or for an hour, is simply not in the result. Everything else is answered as today; the weather does not become unavailable because of it.

The tool decides about the 3 degrees, not the model: a small model does not compare numbers reliably, and what is not in the result cannot be said. The words of the tool's description about it, as measured, after "name it in the answer.":

> feels_like, or feels_lowest and feels_highest, says how warm it feels, and is given only when that differs from the temperature by 3 degrees or more.

The fixed weather of an evaluation (AEV-B4) gets feels-like values too: 2 degrees for now, beside its 6; 6 degrees below the temperature in the hours of the snowy day; 2 degrees below it in every other hour, which the result therefore leaves out.

## Limits

- Do not change any file under `evals/`, neither the cases nor the accepted scores. The prompt and the tool's description change, so `homespeaker eval-check` fails on the branch of this run until the operator has evaluated both suites with the real model after the run. That is expected and is no defect of the run; the run has no API key and its tests use none.
- Do not change `src/homespeaker/brain/`, `src/homespeaker/telegram/`, `src/homespeaker/tracing.py`, `tests/test_trams_speed.py` or the firmware. The smart agent uses the same weather tool and gets the new values with it; its prompts stay as they are.
- What a turn does with a follow-up and with `SILENT`, and the length rules of 25 and 50 words, stay as they are.
- The position of the home stays out of every log line, error text and trace (FCST-B2).
- What the model makes of the instructions is measured by the operator, not by the tests: the tests prove what the instructions and the results hold.
- No new dependency. Tests never touch the network.
- This repository is public: no names of hosts, users or people, and no hint at where the home is.
- `tests/test_trams_speed.py` can fail when the machine is busy.

## Acceptance criteria

1. Every model call of the voice agent carries the five paragraphs above, word for word and at the places named, and the rest of the prompt is unchanged.
2. Each forecast request asks Open-Meteo for the feels-like temperature of the present moment and of each hour.
3. Asked for now, the tool's result holds the rounded feels-like value when it differs from the rounded temperature by 3 degrees or more, above or below it, and holds no feels-like value when it differs by 2 or less.
4. For each stretch of hours reported as one, the result holds the lowest feels-like value only when it differs from the stretch's lowest temperature by 3 degrees or more, and the highest only when it differs from the stretch's highest temperature by 3 degrees or more, each rounded as the temperatures are.
5. When the service gives no feels-like value for the present moment, the result for now has none; when it gives none for an hour of a stretch, that stretch has none. In both cases the rest of the result is what it is today.
6. The tool's description tells the model what the feels-like values are and when they are given.
7. In an evaluation the fixed weather gives a feels-like value of 2 degrees for now and feels-like values for the snowy day, and none for a stretch of ordinary hours.
