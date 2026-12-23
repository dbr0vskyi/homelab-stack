# Which attributes name a prompt and its version, and how does Phoenix filter by them?

## Problem statement

A trace has to say which prompts a model call was asked with and which prompts a turn or a run used, in the names that the standard gives and in a form that Phoenix 23.2.0, the version that `docker-compose.yml` pins, can filter by. Unknown: which attribute holds a name and which a version, whether either holds more than one value, and how a filter reads one key of `metadata`. It blocks the trace behaviours of `agent-traces.spec.md`.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| OpenInference semantic conventions | docs | https://openinf.dev/spec/attributes/semantic-conventions.html |
| Phoenix, filter expressions | docs | https://arize.com/docs/phoenix/tracing/how-to-tracing/filter-expressions |
| Phoenix 23.2.0, `src/phoenix/trace/dsl/filter.py` | code | https://github.com/Arize-ai/phoenix/blob/arize-phoenix-v23.2.0/src/phoenix/trace/dsl/filter.py |
| Phoenix 23.2.0, `src/phoenix/trace/attributes.py` | code | https://github.com/Arize-ai/phoenix/blob/arize-phoenix-v23.2.0/src/phoenix/trace/attributes.py |
| The home's trace builder | code | `src/homespeaker/tracing.py` |

## Key findings

### F1 `llm.prompt_template.version` holds one version as text `supported`

The conventions give it the type String and the description "Version of the prompt template". Its neighbours are `llm.prompt_template.template`, the template's text, and `llm.prompt_template.variables`.

### F2 `prompt.id` holds one identifier as text, and no attribute holds a prompt's name `supported`

The conventions give `prompt.id` the type String and the description "Vendor-specific ID identifying the prompt". Their other `prompt.` attributes are `prompt.text`, `prompt.url` and `prompt.vendor`. None is a name, and none of `prompt.id` or `llm.prompt_template.version` has a list form: only the types marked "List of objects", such as `llm.prompts`, are written with an index. `llm.prompts.<i>.prompt.text` holds the text sent to a completions API, not a version.

### F3 `metadata` is a JSON text that Phoenix reads as an object `supported`

The conventions give `metadata` as a JSON String. On arrival Phoenix decodes the string with `json.loads` (`attributes.py`). The home already writes the turn's or run's own entry so (`src/homespeaker/tracing.py`).

### F4 A filter reads a nested key of `metadata` `supported`

`filter.py` turns `metadata["a"]["b"]` into the path `["metadata", "a", "b"]`. It restricts the type of a key, to a non-empty string or an integer, and states no restriction on its characters, so a key with a hyphen should pass; no filter was run to show it.

### F5 A filter tests equality and containment, and a trace filter reads the root `supported`

The filter page shows `metadata['topic'] == 'programming'` and `'programming' in metadata['topic']`. It says that a span filter reads the span's `metadata` and a trace filter that of the trace's root span.

## Conclusions

1. The standard place for a version on a model call is `llm.prompt_template.version`, and `prompt.id` is the standard place for what identifies the prompt (F1, F2).
2. Neither holds two values, so a call with several prompts writes its names into one string and its versions into another; no source gives a separator (F2).
3. An object in the root entry's `metadata` that maps each name to its version can be filtered by one prompt's version, by equality or, where a value lists two versions, by containment (F3, F4, F5).

## Open questions

- No filter was run against the pinned image; F4 and F5 are read from the source and the documentation.
- Whether Phoenix 23.2.0 shows `prompt.id` and `llm.prompt_template.version` anywhere but among a span's attributes: not looked at.
