# How does Phoenix 23.2.0 put together a trace that two programs send in parts, and what puts a trace in a session?

## Problem statement

The gateway and the brain would each send their own part of one trace, in either order and at different times, one part perhaps never, and the parts of one spoken conversation would be grouped with Phoenix's sessions. It was not known how Phoenix 23.2.0 keeps a part whose parent has not arrived, how it shows one whose parent never does, and which part has to name the session (gap G8 of the task `joined-traces`).

## Sources consulted

All source files of Phoenix are at the tag `arize-phoenix-v23.2.0` under `https://raw.githubusercontent.com/Arize-ai/phoenix/arize-phoenix-v23.2.0/`. They were read through a fetch tool that summarises long files; the quoted lines are the ones it returned. Nothing was run.

| Source | Type | Where |
|---|---|---|
| Phoenix's documentation on sessions | docs | https://arize.com/docs/phoenix/tracing/how-to-tracing/setup-tracing/setup-sessions |
| Storing a span | code | `src/phoenix/db/insertion/span.py` |
| Which spans count as roots | code | `src/phoenix/db/trace_aggregates.py`, `src/phoenix/trace/dsl/filter.py` |
| A session's first input and last output | code | `src/phoenix/server/api/dataloaders/session_io.py` |
| The tree of a trace and the traces table | code | `js/app/src/components/trace/utils.ts`, `js/app/src/components/trace/TraceTree.tsx`, `js/app/src/pages/project/TracesTable.tsx` |
| The session table | code | `src/phoenix/db/models.py` |
| W3C Trace Context | docs | https://www.w3.org/TR/trace-context/ |
| The version that the stack runs | code | `docker-compose.yml` |

## Key findings

### F1 A span is stored whether or not its parent has arrived `supported`

A trace is found or made by its `trace_id`, and a span's `parent_id` is written to its row with no check that such a span exists (`insert_span` in `db/insertion/span.py`). The token and error totals are added up in both orders: a span takes in those of stored children, and adds its own to stored ancestors (the same function).

### F2 A trace is widened by what arrives and keeps its first project `supported`

A later span with an earlier start or a later end widens the trace's time range; it never narrows it. The trace keeps the project of the first span stored, whatever project a later span names (`db/insertion/span.py`).

### F3 A span whose parent is missing counts and is drawn as a root `supported`

A span counts as a root when it has no parent id or when no span of the same trace has that id, and the earliest root represents the trace (`db/trace_aggregates.py`). The filter `parent_span is None`, by which the traces table picks its rows, is true for both (`trace/dsl/filter.py`, `TracesTable.tsx`). The trace view makes such a span a root and draws it (`components/trace/utils.ts`, whose comment says that partially loaded traces still render), with no mark that its parent is missing (`components/trace/TraceTree.tsx`).

### F4 One span with `session.id` puts its whole trace in the session `confirmed`

`insert_span` reads `session.id` from any span, a root or not, and strips it. A trace with no session is attached to the one named; a trace that has one keeps it, so the first name stored wins and a span without the name never takes a trace out. The documentation says the same of two names in one trace: "Phoenix uses the first one that it receives". The documentation also says that the OpenInference tracer puts the id on each span that starts within a session context; the code asks for one.

### F5 A session is shown by its roots with no parent id `supported`

A session's first input and last output are taken only from spans whose `parent_id` is null (`session_io.py`). A span that names a parent gives a session neither, also while its parent is missing.

### F6 A session's name is unique across the store `supported`

`project_sessions.session_id` is a text column with a unique constraint over all projects and no length limit of its own (`db/models.py`).

### F7 The W3C form of a trace context `supported`

A version 00 `traceparent` is `00`, a trace id of 32, a parent id of 16 and flags of 2 lower case hexadecimal digits, joined by `-`. A trace id or a parent id of zeros only is invalid and is ignored (W3C Trace Context).

## Conclusions

1. The two programs may send their parts in either order: the trace is put together by ids when it is viewed, and the lower part hangs below its parent once the parent is stored (F1, F2, F3).
2. A lower part whose parent is never stored, because the upper trace was lost or refused, stays a top-level entry of its trace. Nothing shows that it belongs below something (F3). This is read, not tried.
3. One entry of either program that names a session puts the whole trace in it. A part that is to be in the session also when the other part is never stored has to name it itself (F4).
4. A session's view shows the input and output of the upper entries only, those with no parent (F5).
5. The same project for both parts keeps the trace in that project whichever arrives first (F2).
6. A random name of 32 hexadecimal digits cannot meet another session's name by chance, also across projects (F6).

## Open questions

- How the Sessions page draws a trace whose root with no parent id has not arrived was not read, and nothing was run against a Phoenix 23.2.0.
