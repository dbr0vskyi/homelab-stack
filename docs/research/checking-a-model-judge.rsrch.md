# How is a model that scores answers built and checked?

## Problem statement

Plain code cannot decide whether an answer is helpful or has the right tone. A second model (a "judge") can, but its scores mean nothing until it is known how often it is right. This note collects what is recommended for building and checking one. It blocks the design in `docs/tasks/answer-judge.task.md`.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Anthropic, Demystifying evals for AI agents | maintainer | https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents |
| Anthropic, test and evaluate (read in part) | docs | https://platform.claude.com/docs/en/test-and-evaluate/develop-tests |
| Phoenix, LLM evaluators and annotations | docs | https://arize.com/docs/phoenix/evaluation/server-evals/llm-evaluators, https://arize.com/docs/phoenix/tracing/concepts-tracing/annotations-concepts |
| H. Husain, guide to a model judge, questions and answers on evals, and the skill `validate-evaluator` | other | https://hamel.dev/blog/posts/llm-judge/, https://hamel.dev/blog/posts/evals-faq/, https://github.com/hamelsmu/evals-skills |
| Preprint on the agreeableness of judges (abstract only) | other | https://arxiv.org/abs/2510.11822 |
| Preprint on 21 judges (search summary only) | other | https://arxiv.org/html/2606.19544 |
| The check for unanswered questions | code | `src/homespeaker/unanswered/check.py`, `src/homespeaker/unanswered/evaluation.py` |

## Key findings

### F1 One call judges one quality `supported`

Anthropic advises a clear rubric for each dimension and a separate judge for each, instead of one judge for all.

### F2 The judge may say that it cannot tell `supported`

Anthropic advises a way out such as "Unknown" where the information is missing, so that the judge does not make a verdict up.

### F3 Pass or fail is better than 1 to 5 `supported`

Husain advises yes-or-no verdicts: neighbouring points of a scale mean different things on different days, and people drift to the middle.

### F4 General labels mislead unless they are tied to one's own failures `supported`

Husain warns that ready-made scores such as "helpfulness" give false confidence. A quality has to be described by what this home's assistant gets wrong, and by the person it serves.

### F5 A judge is checked against a person's ratings, on both kinds of answer separately `confirmed`

Anthropic and Husain both ask for a check against people. Husain measures two shares: of the answers the person accepts, how many the judge accepts, and of those the person rejects, how many it rejects. One overall share hides a judge that accepts everything, because most answers are good. The preprint reports exactly that: judges accepted 96% of valid answers and rejected fewer than 25% of invalid ones.

### F6 Ratings used for tuning are not used for the check `supported`

Husain: 10 to 20% as examples in the prompt, 40 to 45% for tuning, 40 to 45% kept aside and used once on the finished prompt.

### F7 Thirty ratings are a first look, not proof `supported`

Husain advises about 100 ratings, 30 to 50 of each kind, and calls fewer than 60 too few for a narrow interval. His aim is above 90% on both shares, and at least 80%.

### F8 The same model family can be the judge if the check is passed `supported`

Anthropic's page advises a different model from the one that wrote the answer. Husain finds the same model usually fine, as agreement with a person is what counts. Judges are known to like answers in their own style.

### F9 A judge does not replace code checks in the check before a merge `supported`

Husain advises code checks there first, for cost and steadiness.

### F10 Phoenix can run judges itself, and stores scores by who gave them `supported`

An evaluator in Phoenix keeps its prompt on Phoenix's Prompts page and needs a model key saved in Phoenix or on its server. A score has a label, a number and an explanation, and says whether a person, a model or code gave it.

### F11 The repository already has one model call of this kind `supported`

`unanswered/check.py` asks for JSON of a fixed shape and validates it with pydantic. It decides whether a question was answered and which ability was missing. It does not say whether an answer is good.

## Conclusions

1. Three separate pass-or-fail verdicts with "unknown" as a third outcome (F1, F2, F3).
2. The rubric describes this home's failures, and the owner's reasons are the material for it (F4).
3. Agreement is two shares with their uncertainty, never one number (F5).
4. The split between tuning and check is fixed before the first rating (F6). Thirty ratings can unmask a bad judge; they cannot justify blocking a merge (F7).

With 20 ratings kept aside, 8 of them "not helpful" and all 8 caught, the true share may still be as low as 68% (95% Wilson interval). With 30 of 30 it is at least 89%.

## Open questions

- How often the owner would rate the same answer the same way twice. It bounds what a judge can reach.
