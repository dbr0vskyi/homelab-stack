# Code report: ask-the-smart-agent

## Proposed golden cases

`evals/golden.yaml` is unchanged: only the owner changes it. These are proposals.

Expect `handed_over: true`:

1. "What is in the news today?"
2. "Who is the secretary-general of the United Nations?"
3. "How old is the king of Spain?"
4. "What did bitcoin cost this morning?"
5. "When do the next Olympic Games start?"
6. "What are the opening hours of the Louvre on Tuesdays?"

Expect `handed_over: false`:

1. "What time is it?"
2. "Will it rain tomorrow?"
3. "When is the next tram from Wawel?"
4. "How many people live in Poland?"
5. "Give me an idea for dinner."
6. "Set a timer for ten minutes."

- `homespeaker eval` judges these cases without the gateway's instruction line, so it may hand over less often than the speaker does.
- A run with the real model is the owner's; no test calls a model.
- A case added to `evals/golden.yaml` also needs a `max_words` expectation (AEV-B15), and `tests/test_golden_cases.py` holds its own copy of the number of cases and their questions.
