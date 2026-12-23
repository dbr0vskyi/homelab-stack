# The judge asks the model with calls of our own

## Context

A second model is to score each answer of a saved evaluation report on qualities that code cannot check (`docs/specs/model-judge.spec.md`). Where its rubrics are kept and who builds the request must be settled first, because a measured agreement with the owner belongs to one rubric text and one model (`docs/specs/judge-check.spec.md`).

## Current state

The home has one model call of this kind, the check for unanswered questions: one request for JSON of a fixed shape, validated by pydantic, with no retry (`src/homespeaker/unanswered/check.py`). Prompts are files in Git whose version is made from their text (PRM-B6, `docs/adr/prompts-stay-in-git-without-a-registry.adr.md`). A report holds scores with `name`, `annotator_kind`, `score`, `label`, `explanation` and `metadata` (`src/homespeaker/evaluation/report.py`), the names of Phoenix's annotations (https://arize.com/docs/phoenix/tracing/concepts-tracing/annotations-concepts). Phoenix's own evaluators keep their prompt on Phoenix's Prompts page and need a model key saved in Phoenix or on its server (`docs/research/checking-a-model-judge.rsrch.md`, F10). Phoenix runs only under the Compose profile `tracing` (TRC-B1). The library `arize-phoenix-evals` 5.1.2 needs Python 3.11 to 3.15, is under the Elastic-2.0 licence and depends on `pandas`, `pystache`, `tqdm`, `jsonpath-ng` and OpenInference packages beside pydantic (https://pypi.org/pypi/arize-phoenix-evals/json), of which `uv.lock` has no `pandas`, `pystache`, `jsonpath-ng` or OpenInference package. Its `ClassificationEvaluator` takes a prompt template from the program's code, labels that map to scores and a wrapper that names a provider and a model (https://arize.com/docs/phoenix/evaluation/how-to-evals/custom-llm-evaluators), and each of its evaluations is wrapped in an OpenTelemetry span (https://raw.githubusercontent.com/Arize-ai/phoenix/main/packages/phoenix-evals/src/phoenix/evals/evaluators.py) made with the program's global tracer provider (https://raw.githubusercontent.com/Arize-ai/phoenix/main/packages/phoenix-evals/src/phoenix/evals/_tracing.py). The program's own traces use a provider of their own and set no global one (`src/homespeaker/tracing.py`).

## Forces

- C1 (constraint): each score names the judge's model and the version of the rubric text that was sent. Source: `docs/tasks/answer-judge.task.md` (criterion 3), PRM-B6
- C2 (constraint): judge calls are not traced. Source: `docs/tasks/answer-judge.task.md` (facts)
- C3 (constraint): tests make no network call. Source: DEV-B7
- C4 (constraint): judging does not depend on the trace store, which is optional. Source: TRC-B1
- F1: a rubric is reviewed, versioned and undone together with the code and tests that use it
- F2: the model's key stays where it is now
- F3: little to add and to learn for an owner who is learning Python and evals: no new dependency, service or account
- F4: what the model gets, the shape of its reply, how often it is asked and how a failure is told apart are ours to state
- F5: scores can go to Phoenix later without translation
- F6: little code of our own to write and keep

## Options considered

### Calls of our own with the Claude SDK

How it works: one module sends a quality's prompt as the system text and the run as JSON, asks for a reply of a fixed shape and validates it with pydantic.
For: the rubric is a prompt file beside the code (F1), the key stays (F2), nothing is installed (F3), the request and the handling of each stop reason are written by us (F4), the score fields are Phoenix's names (F5). Against: the request, the schema and the error handling are code of our own (F6).

### The library `arize-phoenix-evals`

How it works: a `ClassificationEvaluator` for each quality takes the rubric from our files as its template, asks through the library's model wrapper, and its result is copied into the report's score.
For: templates, labels mapped to scores and batch runs come ready (F6), the rubric can stay in Git (F1) and no Phoenix server is called (C4). Against: it brings `pandas` and more onto the home server (F3), its wrapper builds the request, so what is asked and retried is its choice (F4), and its spans stay unsent only while nothing sets a global tracer provider (C2).

### Phoenix's server evaluators

How it works: each rubric is a prompt in Phoenix, which asks the model with a key saved there, and the runs are uploaded to it.
Against: breaks C4.

## Decision

We will ask the model with calls of our own, and use neither Phoenix's evaluators nor `arize-phoenix-evals`.

## Decision rationale

C1 is met: the prompt module gives the text that is sent and its version together. C2 is met: nothing traces these calls. C3 is met: a test puts a fake client in the place of the SDK's. C4 is met. F1 is met, and F2: the present key is used. F3 is met, nothing is installed. F4 is met and is the main reason: that a failed call is neither a fail nor an `unknown` depends on how each way a reply can end is read. F5 is met by the field names. F6 is given up: the code follows the pattern of the check the home already keeps, and the two are not merged where that would complicate both.

## Consequences

The rubrics are three prompt files (PRM-B2). The request, the reply and the failures are stated in `docs/specs/model-judge.spec.md`. A change in how the SDK asks for a fixed shape is made in two places, the check's and the judge's. None of the library's ready-made evaluators is at hand.

## Risks

- A later upload to Phoenix needs a field or a form that the report does not have. Limited by: the report uses Phoenix's names. Noticed by: the first upload being refused or showing empty columns.
- The check's call and the judge's drift apart, and one is mended and not the other. Limited by: each has tests of the request it sends. Noticed by: a test or a run that fails after an SDK update.

## Assumptions

- A1: the facts read from the library's main branch and its package page hold for the released 5.1.2. Check: install it in a scratch environment and read its requirements. If wrong: F3 and F6 are weighed again, C4 and the choice against Phoenix's server evaluators stand.
- A2: Phoenix takes a score as the report holds it. Check: upload one score to the running Phoenix. If wrong: the upload maps the fields, and nothing in the report changes.

## Revisit when

- An issue asks for judge scores on traces in Phoenix and not only in report files.
- A judge is to use a model of a provider other than Anthropic.
