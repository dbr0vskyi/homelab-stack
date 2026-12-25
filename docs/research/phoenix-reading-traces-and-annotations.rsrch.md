# How does Phoenix 23.2.0 give back the traces of a chosen time and their annotations, and how is one annotation removed?

## Problem statement

The judgement of real answers reads held traces anew, reads the verdicts that stand on them and removes single annotations. It was not known how Phoenix 23.2.0 lists the traces of a time, what of a question can be read back from the home's traces, how annotations are listed, or how one trace's annotation is removed without touching another's (gap G6 of the task `background-judges`).

## Sources consulted

The files of Phoenix are at the tag `arize-phoenix-v23.2.0` under `https://raw.githubusercontent.com/Arize-ai/phoenix/arize-phoenix-v23.2.0/`. They were read through a fetch tool that summarises long files. Nothing was run.

| Source | Type | Where |
|---|---|---|
| Listing spans | code | `src/phoenix/server/api/routers/v1/spans.py` |
| Listing traces, posting trace annotations | code | `src/phoenix/server/api/routers/v1/traces.py` |
| Listing and deleting trace annotations | code | `src/phoenix/server/api/routers/v1/annotations.py` |
| Storing a span's attributes | code | `src/phoenix/trace/otel.py`, `src/phoenix/trace/attributes.py` |
| What the home puts on a trace | code | `src/homespeaker/tracing.py` |
| When the home sends a trace | code | `src/homespeaker/gateway/turn.py`, `src/homespeaker/brain/service.py` |
| That a trace holds every tool call | docs | AGT-B17 in `docs/specs/text-agent.spec.md`, BREC-B6 in `docs/specs/brain-records.spec.md` |
| The key of the home's programs | code | `config/phoenix/start.py` |
| Posting an annotation, tried by hand | other | `docs/tasks/background-judges.task.md` |

## Key findings

### F1 The spans of a chosen time are listed with their trace ids `supported`

`GET /v1/projects/{project}/spans` takes `start_time` (inclusive) and `end_time` (exclusive) on a span's start, `trace_id` (several), `parent_id` (the value `null` gives root spans only), `cursor` and `limit` (100 by default, at most 1000). Each span has its `trace_id`, `span_id`, `parent_id`, `name`, `span_kind`, times, `status_code` and `attributes` as a flat map of dotted keys (`spans.py`).

### F2 The traces of a chosen time can be listed too `supported`

`GET /v1/projects/{project}/traces` takes `start_time`, `end_time`, `cursor`, `limit` (at most 1000) and `include_spans` (`traces.py`).

### F3 `metadata` is read back key by key `inferred`

An attribute that holds JSON, `metadata` among them, is parsed when a span is stored (`otel.py`, `attributes.py`), and the listing gives attributes as flat dotted keys (`spans.py`). So the source of a question is read as `metadata.source` and a prompt's version as `metadata.prompts.<name>`.

### F4 Annotations are listed by trace or by identifier `supported`

`GET /v1/projects/{project}/trace_annotations` needs `trace_ids` or `identifier` (at most 1000 of each) and takes `cursor` and `limit` (10 by default, at most 10000). Each row holds `trace_id`, `name`, `annotator_kind`, `result` (`label`, `score`, `explanation`), `metadata`, `identifier` and its times. With `trace_ids` alone, none of which exists, the answer is 404 (`annotations.py`).

### F5 A deletion has no filter by trace `supported`

`DELETE` on the same path narrows by `name`, `identifier`, `annotator_kind` and a window of creation times. It needs both times or `delete_all=true`, and answers 204 also when nothing matched. With sign-in on, a user who is no administrator deletes their own rows only (`annotations.py`).

### F6 The home's key is Phoenix's administrator secret `confirmed`

The start script of the trace store takes the value of `PHOENIX_API_KEY` as `PHOENIX_ADMIN_SECRET` (`config/phoenix/start.py`, lines 18 to 23), so the key that sends traces may delete annotations (F5).

### F7 Only a synchronous post says that a trace is missing `confirmed`

`POST /v1/trace_annotations` with `sync=true` answers 404 where a `trace_id` of the request does not exist. Without it the annotation is queued, the answer is 200 and holds no id, and no check is made (`traces.py`, and the task's trial). The same trace, name and identifier overwrite one another, and an annotation goes with its trace (the task's trial).

### F8 What a trace of the home holds, and what it does not `confirmed`

A turn's or run's root span holds the question, the answer unless it failed, `metadata.source` and `metadata.prompts`. Each model call has `llm.model_name` and the versions of its prompts, each tool call its name, arguments as JSON, whole result and an error status where it failed, keys masked (`src/homespeaker/tracing.py`). A turn's and a run's part each hold an entry for every tool call that it made (AGT-B17, BREC-B6), so a trace lacks calls only where a part of it is missing: a handed-over question without the brain's run below it. Not held: the earlier exchanges or their number, whether or what was read aloud, whether the answer reached the person (a turn's trace is sent after the turn ends and a run's when the run ends, before its late message is delivered, in `src/homespeaker/gateway/turn.py` and `src/homespeaker/brain/service.py`), and whether a result was cut. `session.id` stands on traces of spoken turns only.

### F9 A handed-over question is one trace with two question spans `confirmed`

The gateway's `turn` span is the root, and the brain's own `turn` span lies below the entry of `ask_smart_agent` (TRACE-B6). The run's answer, prompts and model calls are on the second one, so a read of root spans alone misses them (`src/homespeaker/tracing.py`).

## Conclusions

1. The traces of a chosen time in the project `homespeaker` are found by paging through the root spans of that time, and their other spans by their trace ids (F1, F2, F9).
2. A trace gives a judge the question, the answer, the tool calls, the time, the way in and the prompts, and no earlier exchange, no spoken part and no word on whether the answer reached the person (F3, F8). Its tool calls are all of them unless a handed-over question lacks the brain's run (F8, F9).
3. Earlier verdicts, with what their `metadata` holds, are read by trace id (F4).
4. One annotation is removed with `delete_all=true`, its name and an identifier that no other trace's annotation has, since no request names a trace (F5). The home's key has the right to do so (F6).
5. A sender learns that a trace has not arrived only with `sync=true` (F7).

## Open questions

- Whether Phoenix limits how many `trace_id` values one request for spans may name was not found, and nothing was run against a Phoenix 23.2.0.
