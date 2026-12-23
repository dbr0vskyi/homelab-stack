# Triage: prompt-versions

## Task

`docs/tasks/prompt-versions.task.md`: give each of the home's seven prompts a name, a version made from its text and YAML front matter, and put name and version in every trace.

## Acceptance criteria

1. Each of the seven prompts has the metadata above in its own file, and `load` gives its text, version, fingerprint and metadata. A file without a needed field, with an unknown one, or with a name that another prompt has, is found by `make check`.
2. The text that each model is sent is, character for character, what it was before this task. A lasting test compares, for all seven, the system text of each request with the body of the prompt's file, so that no request holds a word of the front matter, which would also spoil the prompt cache. It pins neither today's wording nor a hash of it, because prompts are edited often. That this task changed no word is shown once, by comparing with the base commit, and noted in the report.
3. A prompt's version changes when its text changes, and does not when only its metadata changes. The same text gives the same version on every machine.
4. Each model call in a trace names the prompt it was asked with and its version, by the standard attributes above. Where a request carries more than one prompt, or a line added by code, the entry says all of them, and two different sets never look the same.
5. The own entry of every traced turn and run holds, in `metadata`, the name and version of each prompt that it used, the researcher's included, so that Phoenix can filter traces by the version of a prompt.
6. The version in a trace is that of the text which was sent, also when the file is edited while the run goes on.
7. The report of `homespeaker eval` still holds the fingerprint of the voice agent's prompt. A report and a trace of the same text name the same version.
8. `homespeaker prompts` lists each prompt with its name, version, purpose, who uses it and the model that is set now. It needs no key and prints no secret.
9. A prompt that cannot be read fails as today; a missing version or metadata never fails an answer or a trace.
10. A short guide in `docs/` for the owner, who is learning, explains in plain words: why prompts are treated like code, why the version is made from the text, what a trace shows of it, how to compare two versions in Phoenix, how to change a prompt step by step, and what a prompt registry is and why there is none. It links the standards it follows.
11. `make check` passes.

The "metadata above" of criterion 1, as the task states it under Decided: YAML front matter at the top of the prompt's file with `name`, `purpose`, `used_by` and `model_setting`. The version is the first 12 hex digits of the SHA-256 of the text the model is sent from the file, in UTF-8. The names are `voice-agent`, `chat-agent`, `chat-tasks`, `background-task`, `researcher`, `voice-research`, `answer-check`. `homespeaker.prompts` is the only code that reads a prompt file, with `load(name)` giving `text`, `version`, `fingerprint` and metadata.

## Intent

- Goal: the owner can tell which text of which prompt produced an answer seen in Phoenix, so that two versions of a prompt can be compared in use
- In scope: front matter for the seven prompts; the module `homespeaker.prompts`, which finds a prompt in any package of `homespeaker` without a test that counts or lists prompts having to change; name and version in the entries of traces; `homespeaker prompts`; a decision record on keeping prompts in Git and when that would change; the owner's guide; the specs, changed first
- Out of scope: a prompt registry or a new dependency; changing any prompt's wording; versioning Deep Agents' own prompt or tool descriptions; a score in a prompt's file, the evaluation report's other content and the merge check; the judges' prompts in `evaluation/`; `llm.prompt_template.template`; joining traces and sessions (`joined-traces.task.md`); tracing the check of unanswered questions, which is not traced today
- Assumptions:
  - A1: `model_setting` holds the environment variable's name (as `SPEAKER_LLM_MODEL`), the form the specs use for a setting. If wrong: the values in seven files and the check of them change
  - A2: criteria 4 and 5 ask nothing of a call that is not traced, so `answer-check` shows in no trace (CASE-B25). If wrong: checks must be traced, a new behaviour
  - A3: a request that carries only a library's prompt (the summary of a long chat) names no prompt of ours. If wrong: its entry needs a mark of its own
  - A4: the report of `homespeaker eval` gets no new field: its whole fingerprint begins with the version a trace names, which meets criterion 7. If wrong: a field is added to the report, which another task owns
  - A5: the wording changes that are to come to `main` are taken in by merging and are not made here. If wrong: the comparison of criterion 2 is made against another base
  - A6: `joined-traces` is built apart, and this task keeps its change in `tracing.py` and `gateway/turn.py` small. If wrong: the two branches conflict when merged

## Existing documents

- `docs/specs/text-agent.spec.md`: the voice agent's instructions are a file of the repository, followed by added lines and the follow-up instruction (AGT-B5, AGT-B60); the trace of a turn and its entries (AGT-B15, AGT-B16)
- `docs/specs/agent-traces.spec.md`: what holds for every trace of a turn and a run, including what the own entry's `metadata` and a model call's entry show; nothing on prompts
- `docs/specs/brain-records.spec.md`: one trace for each run, its entries and the run's own entry
- `docs/specs/brain.spec.md`: what the instructions of the brain's models ask for; an edit to instructions stops no conversation (BRAIN-B6)
- `docs/specs/brain-tasks.spec.md`: what the instructions for tasks ask for and what a task's model is sent
- `docs/specs/brain-limits.spec.md`: the closing request (BLIM-B9)
- `docs/specs/voice-hand-over.spec.md`: the gateway's line at the end of the instructions (HAND-B5)
- `docs/specs/agent-evaluation.spec.md`: an evaluated agent has the instructions of `ask` (AEV-B22); the report's fingerprint (AEV-B8)
- `docs/specs/evaluation.spec.md`: the harness records a fingerprint computed from the instructions' text alone (EVAL-B31)
- `docs/specs/question-cases.spec.md`: what the check's instructions say; a check is not traced (CASE-B25)
- `docs/adr/`: no record on where prompts are kept or how they are versioned

## Uncertainties

- U1 scope: which texts that code adds to a request count as "a line added by code": only the two added to the instructions (the hand-over line and the follow-up instruction), or also the closing lines that the brain appends as a message when a limit is reached? Shapes what an entry of a closing request says. Route: owner
- U2 data: a line added by code has no file, so what name and version does a trace give it? Shapes what an entry says and how two sets of prompts differ. Route: owner
- U3 failures: what happens at run time with front matter that is broken (no closing line, or YAML that cannot be read), where the text must be sent without it (criterion 2) and missing metadata must not fail an answer (criterion 9)? Shapes the behaviour of `load`. Route: owner
- U4 terms: is a prompt "used" by a run when it was only read for it, such as the researcher's in a run that asks no researcher, or only when a request carried it? Shapes what the own entry's `metadata` holds. Route: owner
- U5 names: which standard attribute holds the name and which the version, what form several take in them (`llm.prompt_template.version` and `prompt.id` each hold one value), and what form in `metadata` lets Phoenix filter by the version of one prompt? Shapes the trace behaviours. Route: source
- U6 existing behaviour: criterion 2 compares "the system text of each request with the body of the prompt's file", but what else do the system texts hold today (Deep Agents' own prompt, a second file for `chat-tasks`, added lines)? Shapes how the criterion is stated, as equality or as the body held unchanged within the system text. Route: code
- U7 data: where exactly does the body begin after the front matter (a blank line, a final newline, line endings), so that the text is what was sent before? Detail of the file format. Route: plan
- U8 failures: what do `load` and `homespeaker prompts` do with a missing or unknown field or a repeated name outside `make check`? Detail of the listing and the lookup. Route: plan
- U9 life cycle: a prompt edited while `homespeaker eval` runs gives a report fingerprint, read once at the start, that differs from later turns' versions. Detail of when the report reads the text. Route: plan

## Gaps

- G1 spec gap: a prompt and its name, version, fingerprint, metadata and the needed fields; no spec owns it yet (a new capability, "Prompts"). Searched `docs/specs/` for "prompt", "fingerprint", "metadata" and the capability list: only the prompt cache, the report's fingerprint and what single instructions say. Findable
- G2 spec gap: listing the prompts with `homespeaker prompts`; owned by the new prompts spec. Searched `docs/specs/` and the capability list for "prompt": no command lists them. Findable
- G3 spec gap: the entry of a model call says which prompts it was asked with and their versions, as sent; owner `docs/specs/agent-traces.spec.md`. Searched it for "prompt", "instructions", "version": only cached tokens. Findable
- G4 spec gap: the own entry of a turn or a run holds in `metadata` the prompts it used; owner `docs/specs/agent-traces.spec.md`. TRACE-B1 and TRACE-B4 state source and cost only. Findable
- G5 spec update: the instructions that the voice agent sends are the text of the file without its front matter; `docs/specs/text-agent.spec.md` states "the text of the instructions file" (AGT-B5). Findable
- G6 spec gap: a report and a trace of the same text name the same version; owned by the new prompts spec. `docs/specs/evaluation.spec.md` (EVAL-B31) and `docs/specs/agent-evaluation.spec.md` (AEV-B8) state a fingerprint of the text but no tie to a version. Findable
- G7 existing behaviour: every prompt is read for each use, so an edit takes effect without a restart; owned by the new prompts spec. The code does it for all seven (`src/homespeaker/agent.py:128`, `src/homespeaker/brain/assistant.py:439`, `src/homespeaker/unanswered/check.py:74`); specs state it only for the voice agent (AGT-B5) and, in part, for the brain (BRAIN-B6). Findable
- G8 existing behaviour: a prompt that cannot be read fails the turn, run or check that needs it; owned by the new prompts spec. Searched `docs/specs/` for "instructions": no behaviour states a missing file; `tests/test_stages.py:149-179` covers it for the voice agent. Findable
- G9 decision needed: prompts stay in Git with no registry, and when that would change; a new decision record, as the task decides. Searched `docs/adr/` for "prompt", "instructions": none. Findable
- G10 spec gap: the owner's guide to prompts in `docs/`; owned by the new prompts spec. Searched `docs/specs/` for "guide" on prompts: guides are stated for other capabilities only. Findable

## Owner decisions

- U1: Which texts added by code must a model call's entry name?
  - Options: a) every instruction that code adds: the hand-over line, the follow-up instruction and the closing lines of a limit; b) only those added to the instructions: the hand-over line and the follow-up instruction
  - Default: a
  - If wrong: the trace names a text the owner did not care about, or a closing request looks like an ordinary one by its prompts
- U2: How does a trace identify a line that code adds?
  - Options: a) a fixed name of its own and a version made from its text the same way, the line staying in code; b) a fixed name only, with no version; c) move each line into a prompt file with front matter, its words unchanged
  - Default: a
  - If wrong: an edit of a line cannot be told apart in traces, or the lines have to be moved into files later
- U3: What should an answer do when a prompt's front matter is broken?
  - Options: a) with no closing line, fail as a file that cannot be read; with a closed block whose YAML cannot be read, send the text after it and leave the metadata empty; b) fail as a file that cannot be read in both cases; c) never fail, and with no closing line send the whole file
  - Default: a
  - If wrong: a typing mistake either stops answers or sends front matter to the model, until it is mended
- U4: Which prompts does the own entry of a turn or a run list?
  - Options: a) those that at least one of its model requests carried; b) also those read for it that no request carried, such as the researcher's when no research ran
  - Default: a
  - If wrong: filtering by a prompt's version finds too few or too many traces

## Route

- Deliver: code
- Route: discovery
