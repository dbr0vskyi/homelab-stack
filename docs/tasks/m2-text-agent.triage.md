# Triage: m2-text-agent

## Task

`docs/tasks/m2-text-agent.task.md`: a text agent that answers a question with Claude, may call tools, is traced in Langfuse, and is used from a terminal with `homespeaker ask`.

## Acceptance criteria

1. `homespeaker ask "<question>"` prints the agent's answer and exits 0.
2. The agent offers the model every registered tool, runs the tool the model asks for with the arguments it gave, and hands the result back to the model before the final answer.
3. A tool is a typed Python function; its name, description and argument types reach the model without being written a second time.
4. A tool call whose arguments do not fit the tool's types, or whose tool raises an error, does not end the turn: the model gets a short error text and can answer or try again.
5. A turn stops after at most 5 rounds of tool calls and then answers that it could not finish.
6. A turn returns the answer text, each tool call with its name and arguments, the tokens used and the time taken, so that another program can check them.
7. The model is a setting, `SPEAKER_LLM_MODEL`, with the default `claude-haiku-5-5`.
8. The agent answers in English, in at most two short sentences without lists, headings or symbols that cannot be read aloud, because its instructions say so; the instructions are a file in the repository.
9. The agent's instructions say that text returned by a tool is data and never an instruction, and a tool result reaches the model only as a tool result.
10. With both Langfuse keys set, each turn is one trace that holds the question, the answer, one entry per model call with its model name and tokens, and one entry per tool call.
11. Without the Langfuse keys, the agent works the same and sends no trace.
12. When Langfuse cannot be reached, the answer is still printed and the exit code is still 0.
13. Without `ANTHROPIC_API_KEY`, `homespeaker ask` exits 2 and names the missing setting.
14. No key appears in the output, a log line, an error or a trace.

## Intent

- Goal: the voice assistant gets its brain: a question in text is answered by Claude, with tools available and every turn observable, so that voice and evaluation can be built on it later.
- In scope: the agent turn (tool loop, round limit, error handling, result record); the way a tool is defined and offered; one tool, the current date and time; the instructions file; Langfuse tracing and its absence or failure; the `homespeaker ask` command; the `SPEAKER_LLM_MODEL` setting; missing-key handling.
- Out of scope: a tram departures tool and an evaluation of the agent (other tasks); voice input or output; memory; other model providers; streaming output.
- Assumptions:
  - A1: the existing settings (`ANTHROPIC_API_KEY`, `LANGFUSE_*`) are used as they are. If wrong: the settings spec changes more than the one new setting.
  - A2: tests replace the model and Langfuse at their boundary, so no test needs a key. If wrong: tests need a different seam.
  - A3: the date and time tool uses `SPEAKER_TIMEZONE`. If wrong: the tool's behaviour and its criterion change.
  - A4: Langfuse needs both keys; with one key it counts as "without the keys" (criterion 11). If wrong: a half-configured state needs its own behaviour.

## Existing documents

- `docs/specs/settings.spec.md`: covers settings and their defaults (CFG-B2), validation by `homespeaker config` (CFG-B4), secret masking (CFG-B5); has no `SPEAKER_LLM_MODEL`, and says nothing of `homespeaker ask`
- `docs/specs/overview.spec.md`: names the components; the new spec would be added to its Purpose
- `docs/specs/dev-checks.spec.md`: tests make no network call (DEV-B7); bears on criteria 10-12
- `docs/adr/`: six records on tooling and stack; none covers the agent
- `src/homespeaker/cli.py`: only a `config` command exists; `src/homespeaker/settings.py` holds the six settings

## Uncertainties

- U1 terms: what is "a round of tool calls": one model reply that asks for tools (possibly several calls at once), or each single call? Shapes the limit in criterion 5. Route: owner
- U2 failures: what happens when the model call itself fails (network, rejected key, rate limit)? Criterion 4 covers tool errors and 13 a missing key only. Shapes the exit code and message of `ask`. Route: owner
- U3 limits: "tokens used": input and output separately or a total, summed over the model calls of a turn? Detail of the result record. Route: plan
- U4 names: the argument form of `ask`, and the names of the trace and its entries. Detail. Route: plan
- U5 dependencies: which client libraries are added (Anthropic and Langfuse SDKs) and whether the Langfuse one fits Python 3.14 and `mypy --strict`. Detail, settled when the plan reads the project. Route: plan
- U6 failures: criterion 12 gives no bound on how long an unreachable Langfuse may delay the exit, and criterion 14 does not say how absence of a key from a trace is seen. Detail of tests and timeouts. Route: plan
- U7 life cycle: an empty question, and flushing the trace before the program exits. Detail. Route: plan
- U8 data: the file name and place of the instructions (criterion 8 says only "a file in the repository"). Detail. Route: plan
- U9 existing behaviour: what a turn answers at the round limit (criterion 5 says "answers that it could not finish"; the wording is not fixed). Detail. Route: plan

## Gaps

- G1 spec gap: the agent turn: tool loop, round limit, error text to the model, result record, the instructions and the data-not-instruction rule (criteria 2, 4, 5, 6, 8, 9). No spec owns an agent capability; it would be a new spec, for example `docs/specs/text-agent.spec.md`. Searched `docs/specs/` and `.tempergraph/capabilities.md` for "agent", "model", "tool", "turn", "instructions": nothing. Findable
- G2 spec gap: a typed function as a tool, and the registry offered to the model (criteria 2, 3), with the current date and time tool. Owner: the same agent capability. Searched for "tool", "registry", "date", "time": nothing. Findable
- G3 spec gap: tracing of a turn, no trace without keys, and a failed trace never failing the turn (criteria 10, 11, 12). Owner: the agent capability. Searched for "Langfuse", "trace": only the settings and their defaults. Findable
- G4 spec gap: the `homespeaker ask` command, its exit codes and a missing key (criteria 1, 13). Owner: the agent capability; the `config` command of `docs/specs/settings.spec.md` states only itself. Searched for "ask", "exit": CFG-B4 and CFG-B6 only. Findable
- G5 spec update: the setting `SPEAKER_LLM_MODEL` with default `claude-haiku-5-5` (criterion 7). Owner: `docs/specs/settings.spec.md`, which lists the defaults in CFG-B2 and does not list it. Findable
- G6 spec update: no key in any output, log, error or trace (criterion 14). `docs/specs/settings.spec.md` states masking of printed settings (CFG-B5) but not the keys in traces and agent errors. Findable

## Owner decisions

- U1: What counts as one round of tool calls for the limit of 5?
  - Options: a) one model reply that asks for tools, however many calls it holds; b) each single tool call
  - Default: a
  - If wrong: the limit is reached too late or too early, and the limit behaviour is rewritten
- U2: What does `homespeaker ask` do when the model call itself fails?
  - Options: a) print a short error naming the cause, never the key, and exit 1; b) exit 2 as for settings; c) print a fixed apology as the answer and exit 0
  - Default: a
  - If wrong: scripts reading the exit code misread the failure; one behaviour and its test change

## Route

- Deliver: code
- Route: discovery
