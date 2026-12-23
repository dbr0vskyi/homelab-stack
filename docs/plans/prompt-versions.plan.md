---
task: prompt-versions
complexity: complex
status: completed
specs: [docs/specs/prompts.spec.md, docs/specs/agent-traces.spec.md, docs/specs/text-agent-instructions.spec.md, docs/specs/agent-evaluation.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: a name and a version for every prompt, named in every trace

## 0. Hand-off

- Triage note: `docs/tasks/prompt-versions.triage.md`
- Discovery hand-off: `docs/tasks/prompt-versions.handoff.md`
- Specs read: `prompts.spec.md`, `agent-traces.spec.md`, `text-agent-instructions.spec.md` in full; by behaviour, `agent-evaluation.spec.md`, `evaluation.spec.md`, `text-agent.spec.md`, `brain.spec.md`, `brain-tasks.spec.md`, `brain-limits.spec.md`, `brain-records.spec.md`, `voice-hand-over.spec.md`, `voice-turn.spec.md`, `question-cases.spec.md`, `settings.spec.md`, `dev-checks.spec.md`.
- Why this design: one module reads every prompt file and finds it in one registry, so a file with broken YAML is still found by its name. What a request carried travels on the call's record, so `tracing.py` reads it from there and the version is that of the text sent.
- Complexity signs: 4 phases, more than 12 rows, more than 6 test rows, more than 10 files, two heavy phases.
- Opened beyond the reading list: `Makefile`, `tempergraph.commands.json`, `pyproject.toml` (the commands); `unanswered/evaluation.py` (`case-eval` without its prompt); `unanswered/notes.py`, `brain/tasks.py`, `brain/messages.py`, `voice/stages.py` (Reach); `brain/service.py` lines 500-525 (whether kept calls are traced); `.pre-commit-config.yaml`, `.dockerignore` (the prompt files); searches of `tests/` and the documents for what pins the code.

### Design: the module (`src/homespeaker/prompts.py`, new)

- `ROOT = Path(__file__).parent`, and `FILES`, a dict from each name to its path below `ROOT`, is the one place to register a prompt: `voice-agent` `instructions.md`, `chat-agent` `brain/instructions.md`, `chat-tasks` `brain/chat_tasks_instructions.md`, `background-task` `brain/background_instructions.md`, `researcher` `brain/researcher_instructions.md`, `voice-research` `brain/voice_instructions.md`, `answer-check` `unanswered/instructions.md`. A test redirects one with `monkeypatch.setitem(prompts.FILES, name, str(path))`; an absolute path replaces `ROOT`.
- `load(name) -> Prompt` reads the file once on each call, with `read_text(encoding="utf-8-sig")`. As today, universal newlines turn CRLF into LF, so two machines give one version; a byte order mark is dropped.
- Front matter: split the data at `"\n"` (not `splitlines`). It starts only when the first line is exactly `---` and ends at the next line that is exactly `---`. The text is everything after that line's newline. No such closing line raises `UnreadablePromptError(OSError)`. Any other first line makes the whole file the text.
- `Prompt` (frozen dataclass): `name` (the name asked for), `text` (`repr=False`), `metadata`, and the properties `fingerprint` (SHA-256 of the UTF-8 text, hex), `version` (`fingerprint[:12]`) and `carried`. `Metadata` (frozen): `name`, `purpose`, `used_by`, `model_setting`, each `str | None`.
- `load` reads the block with `yaml.safe_load`. Any exception from it, or a result that is no mapping, leaves all four fields `None`. A field that is absent, no string or blank is `None`; further fields are ignored. An empty text is given as it is, as today.
- `HAND_OVER = "hand-over"`, `FOLLOW_UP = "follow-up"`, `CLOSING_ANSWER = "closing-answer"`, `CLOSING_REPORT = "closing-report"`, `ADDED_LINES` holds the four, and `added_line(name, words) -> Carried` versions the words as a text is versioned.
- `MODEL_SETTINGS`: the aliases of the `Settings` fields whose names end in `_model`.
- `problems() -> list[str]`, what `make check` finds, one line each, led by the file's path. It looks at every file in `FILES` and at every other `*.md` under `ROOT` whose first line is `---`: a registered file that is missing; an unregistered one with front matter; no block, an unclosed one or one that is no YAML mapping; a field missing, blank or no string; a further field; a `name` with a comma, in `ADDED_LINES`, held by another file or other than its key in `FILES`; a `model_setting` not in `MODEL_SETTINGS` (PRM-B1). A test asserts that `problems() == []` for the repository; the refusals are tested on files of a temporary `ROOT`.

### Design: the front matter

Each file gets exactly these six lines at its top, with no blank line after the closing `---`; nothing below changes. `chat_tasks_instructions.md` begins with an empty line, which stays the first line of its text. `used_by` is one line of text, not a list. Fields, in the order `name`, `purpose`, `used_by`, `model_setting`:

- `voice-agent`; `Answers a question in words that can be read aloud`; `the text agent, for the speaker and homespeaker ask, voice-check and eval`; `SPEAKER_LLM_MODEL`
- `chat-agent`; `Answers a text message, with memory, reminders and research`; `the brain, for a text message and homespeaker think`; `SPEAKER_BRAIN_MODEL`
- `chat-tasks`; `Says when a chat hands work to a background task`; `the brain, for a message of a Telegram chat`; `SPEAKER_BRAIN_MODEL`
- `background-task`; `Does one background task and reports the result`; `the brain, for a background task`; `SPEAKER_BRAIN_MODEL`
- `researcher`; `Searches the web for one task and reports what it found, with links`; `the researcher of the brain, for a text message or a background task`; `SPEAKER_RESEARCHER_MODEL`
- `voice-research`; `Answers a spoken question that was handed over`; `the brain, for a voice question`; `SPEAKER_BRAIN_MODEL`
- `answer-check`; `Judges whether a person got what they asked for`; `the check of unanswered questions and homespeaker case-eval`; `SPEAKER_LLM_MODEL`

### Design: the readers (phase 1)

- The files and every reader change in one phase: a file with front matter that is read the old way would send it to a model. `agent.INSTRUCTIONS_PATH`, `check.INSTRUCTIONS_PATH`, `assistant.INSTRUCTIONS` and `assistant._read` go away.
- `agent.py` loads `voice-agent` once per turn; `unanswered/check.py` loads `answer-check` in `call`; `cli.py` passes `load("voice-agent").text` to `run_cases`, still read once before the cases. `evaluation/report.py` does not change: its SHA-256 is the fingerprint (triage A4).
- `brain/assistant.py`: `run` loads `chat-agent`, and `chat-tasks` where it adds it today, and joins the texts with nothing between; `_text_graph` takes those `Prompt`s and loads `researcher`; `run_task` loads `background-task`; `_voice_graph` loads `voice-research`; `_memory_graph` loads `chat-agent`. Every load stays before the first request, the researcher's also where none is asked (PRM-B9); a voice question loads no researcher's prompt.
- A missing brain prompt still keeps sent notes out of a chat's memory, as today: no change and no test. `homespeaker case-eval` without the check's prompt is kept as it is: it asks no model, lists each case under `No verdict` and exits as failed, which is PRM-B9.

### Design: the records and the traces (phase 2)

- `records.py`: `Carried(name: str, version: str, added_line: bool = False)`, and `carried: tuple[Carried, ...] = ()` as the last field of `ModelCall` and `FailedModelCall`.
- `agent.py`: a list beside the instructions, in the order of the text: the prompt, each added line, the follow-up. `_LINE_NAMES = {INSTRUCTION_LINE: prompts.HAND_OVER}` names the gateway's line; a line not in it is named by nothing (only tests pass one). `_call_model` puts `carried` on the record of a reply and of a failure. The catch-all of `voice/stages.py` stays without any (TRACE-B17).
- `brain/recorder.py`: `CARRIED: ContextVar[tuple[Carried, ...]]`, default `()`; `on_chat_model_start` keeps its value for the request, and the record of a reply, of a failure and of an unanswered request gets it.
- `brain/limits.py`: `LimitMiddleware(run_limits, role, carried)`. Where `_send` appends a closing line it adds `closing-report` (a research task) or `closing-answer`, with that line's words; where it appends none, none. It sets `CARRIED` around `handler` only and resets it in a `finally`. A context variable, because research tasks run side by side and a summary, which is sent outside `handler`, then names none.
- `brain/tasks.py`: `add_call` leaves `carried` out of the stored JSON. Kept calls are only journalled after a restart, never traced, and older code can then still read them. `brain/messages.py` needs no change: pydantic carries the nested dataclass.
- `tracing.py`: an entry of a call with `carried`, answered or failed, gets `prompt.id` and `llm.prompt_template.version`, comma-joined in order. The own entry's `metadata` always holds `prompts`, an empty object where nothing was carried: from all calls, lines with `added_line` left out, each name's distinct versions in the order first sent, comma-joined.
- No change to `tracing.py`'s callers, `gateway/turn.py`, `gateway/hand_over.py` (each call of a second asking has its own `carried`), `voice/stages.py`, `unanswered/notes.py` or the Dockerfile.
- The code adds four lines, those of TRACE-B15. A further one that a merge of `main` brings has no name in any spec: report it as a defect of TRACE-B15, do not invent a name.

### Design: the command and the guide (phases 3 and 4)

- `cli.py`: subcommand `prompts`, no argument, `_load_settings()` (bad settings exit 2), no key check. In the order of `FILES` it prints the name and then, indented, `version:`, `purpose:`, `used_by:` and `model:`; the model is the value of the setting that `model_setting` names, only for one in `MODEL_SETTINGS`. A missing field shows `not set`. A file that cannot be read (`OSError`, `UnicodeDecodeError`) shows `cannot be read` under its name, the rest are still listed and it exits 1; else 0. It shows the settings of its own process, which the guide says.
- `docs/prompts-guide.md`, short and plain: why prompts are treated like code; why the version is made from the text; what a trace shows (`prompt.id`, `llm.prompt_template.version`, `metadata.prompts`); comparing two versions in Phoenix with the filter `metadata['prompts']['voice-agent'] == '<version>'`, and `in` where a turn holds two; what a registry is and why there is none (the decision record). Steps to change a prompt: edit the text, see the new version with `uv run homespeaker prompts`, `make check`, commit with the new version in the message, and on the server rebuild and recreate the gateway, bot and brain with the commands of `docs/setup-guide.md`. How to add a prompt: the file, its fields, its line in `FILES`. Links: the OpenInference conventions, the Phoenix filter page and prompt management, the YAML and SHA-256 (FIPS 180-4) standards.

### For the expand step: tests

- New files: `tests/test_prompts.py` (the module, the checks, the failures), `tests/test_prompts_sent.py` (PRM-AC7: a request for each of the seven, the brain's through `tests/fake_claude_brain.py`), `tests/test_prompt_traces.py` (TRACE-AC13 to AC13), `tests/test_prompts_guide.py` (PRM-AC21, AC22, in the manner of `tests/test_readme.py`); the command's tests go in `tests/test_prompts.py`.
- No test compares the set or the number of prompts with a fixed one: it may ask that each of the seven is there. None pins a prompt's wording or hash.
- Existing tests that pin what goes away, each needs a row: `tests/test_agent.py` (lines 161-191 and 314-345), `tests/test_stages.py` (110, 151, 179), `tests/test_agent_evaluation.py` (453-468), `tests/test_gateway_hand_over.py` (361, 402), `tests/test_gateway_follow_up.py` (471) use `agent.INSTRUCTIONS_PATH`; `tests/test_brain_agent.py` (271-298) copies `assistant.INSTRUCTIONS` (copy `prompts.ROOT` and patch it).
- `tests/test_tracing.py` (lines 184-198 and 262-266) compares all attributes of a call's entry, which gain the two new ones: a row in phase 2.
- AC 2, once, in no committed test: the code step runs `git diff` against the run's base commit on the seven files and writes in the code report that each differs only by the six added lines. After a merge of `main` it compares with `main`.

### Where each open line is settled

- Triage U7 (start of the body): R2, the module. U8 (outside `make check`): R2, R10, R11, the module and the command. U9 (`eval` reads once): R9, kept; the report names the text as at its start and each trace what it sent, so it needs no row of its own.
- Hand-off, how `load` finds a file, empty values, `used_by`, `model_setting`, the task's names: R2, R3, the module. One read per use: R8, `Prompt`. Tests and the comparison: R4, above. Reading before the first request and the memory note: R11, the readers. The default of a new field, the brain's record, the voice request with no reply, a further line: R6, the records. Empty `prompts`: R7. The command's settings and the guide: R10, R12. Small changes elsewhere: the records and the traces.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | Each of the seven prompts' files begins with its four fields, and the prompt is given by its fixed name | PRM-B1, PRM-B2, PRM-AC1, PRM-AC2, PRM-AC3 |
| R2 | AC 1 | A prompt asked for by name comes with its text, version, fingerprint and fields, from any folder of the package; the text is what follows the front matter | PRM-B3, PRM-B4, PRM-AC4, PRM-AC5, PRM-AC6 |
| R3 | AC 1 | `make check` fails for a missing or further field, a taken name and a name with a comma | PRM-B12, PRM-B13, PRM-B14, PRM-AC16, PRM-AC17, PRM-AC18 |
| R4 | AC 2 | Every request carries its prompts' whole text unchanged and no front matter; the voice agent's instructions are that text and the added lines; an edit takes effect without a restart | PRM-B5, PRM-B8, AGT-B5, PRM-AC7, PRM-AC10, AGT-AC5 |
| R5 | AC 3 | The version is the first 12 and the fingerprint all 64 hexadecimal digits of the SHA-256 of the text | PRM-B6, PRM-B7, PRM-AC8, PRM-AC9 |
| R6 | AC 4 | A model call's entry names the prompts and added lines that its request carried, with their versions, and names none when it carried none | TRACE-B14, TRACE-B15, TRACE-B16, TRACE-B17, TRACE-AC13, TRACE-AC14, TRACE-AC15, TRACE-AC16, TRACE-AC17 |
| R7 | AC 5 | The own entry of a traced turn and run holds under `metadata.prompts` each prompt that a request carried, with its version or versions | TRACE-B19, TRACE-AC19, TRACE-AC20 |
| R8 | AC 6 | A call's entry holds the version of the text that was sent, also after an edit of the file | TRACE-B18, TRACE-AC18 |
| R9 | AC 7 | The report of `homespeaker eval` holds the fingerprint of the prompt `voice-agent`, which begins with the version a trace names | AEV-B8, AEV-AC8, PRM-B7 |
| R10 | AC 8 | `homespeaker prompts` lists each prompt with its name, version, purpose, user and the model set now, needs no key and prints no secret | PRM-B15, PRM-B16, PRM-AC19, PRM-AC20 |
| R11 | AC 9 | A prompt that cannot be read fails what can carry it before a model is asked; missing facts fail no answer and no trace | PRM-B9, PRM-B10, PRM-B11, PRM-AC11, PRM-AC12, PRM-AC13, PRM-AC14, PRM-AC15, PRM-AC23, PRM-AC24 |
| R12 | AC 10 | The guide to prompts explains them, what a trace shows, how to compare two versions and how to change a prompt, with links to the standards | PRM-B17, PRM-B18, PRM-AC21, PRM-AC22 |
| R13 | AC 11 | `make check` passes | DEV-B1 |

## 2. Phases

### Phase 1: One reader for the prompts

Goal: every prompt has its front matter and is read through `homespeaker.prompts`, each model gets the words it got before, and `make check` sees a wrong file (R1 to R5, R9, R11, R13).
Weight: heavy (refactor)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1, R2, R5 | `tests/test_prompts.py` | PRM-AC1, PRM-AC2, PRM-AC3, PRM-AC4, PRM-AC5, PRM-AC6, PRM-AC8, PRM-AC9 | New file. For each of the seven names (asked to be there, the set and count not compared): the file starts with a closed block of the four fields, `model_setting` is as PRM-AC2 says, `load` gives text, version, fingerprint and the four fields. On a temporary `ROOT` and `FILES`: a prompt in another folder loads; the text is what follows the closing line, also with CRLF and a byte order mark, and the whole file without a first `---`; the version is 12 and the fingerprint 64 hexadecimal digits of the SHA-256, the version changes with one character of the text and not with a field. Comments carry the PRM ids, `AC 1` and `AC 3` | ✓ 2026-12-23 |
| 1.2 | test | R3, R13 | `tests/test_prompts.py` | PRM-AC16, PRM-AC17, PRM-AC18, AC 11 | `problems()` is `[]` for the repository (comment `AC 11`, DEV-B1); on a temporary `ROOT` it gives a line led by the file's path for each refusal of the design: a missing registered file, an unregistered file with front matter, no, unclosed or non-mapping block, a missing, blank or non-string field, a further field, a name with a comma, a name in `ADDED_LINES`, two files of one name, a name other than its key, an unknown `model_setting` | ✓ 2026-12-23 |
| 1.3 | test | R11 | `tests/test_prompts.py` | PRM-AC11, PRM-AC12, PRM-AC13, PRM-AC14, PRM-AC15, PRM-AC23, PRM-AC24 | Failures, prompts redirected with `monkeypatch.setitem(prompts.FILES, ...)`: voice prompt missing gives the apology for a spoken question and a non-zero `ask` with no answer; check prompt missing keeps no case and logs a warning; researcher prompt missing fails a text message and a background task that ask only for the time with no model asked, while a voice question of the brain is answered; an unclosed block fails a spoken question with no model asked; a block that is not YAML, and a missing field, leave the question answered and traced with the text after the block sent, `load` giving no fields for the former. Comments carry the PRM ids and `AC 9` | ✓ 2026-12-23 |
| 1.4 | test | R2, R4 | `tests/test_prompts_sent.py` | PRM-AC7, PRM-AC10 | New file. For each of the seven, the system text of a request that carries it holds the file's whole text after the front matter unchanged and none of the block (the brain's through `tests/fake_claude_brain.py`; `chat-tasks` follows `chat-agent` with nothing between); after an edit of the text, the next turn, run or check sends the new text with no restart. No wording and no hash is pinned. Comments carry the PRM ids and `AC 2` | ✓ 2026-12-23 |
| 1.5 | test | R4 | `tests/test_agent.py` | AGT-AC5, AGT-AC59 | In the two tests that use `agent.INSTRUCTIONS_PATH` (the instructions read each turn and with added lines, and the follow-up one): take the expected text from `prompts.load("voice-agent").text`, redirect the prompt with `monkeypatch.setitem(prompts.FILES, "voice-agent", str(edited))`, and assert that the file is the package's `instructions.md` through `prompts.ROOT` and `prompts.FILES` | ✓ 2026-12-23 |
| 1.6 | test | R4, R11 | `tests/test_stages.py` | AGT-AC5, PRM-AC11 | Take the expected system text from `prompts.load("voice-agent").text`; make the prompt missing with `monkeypatch.setitem(prompts.FILES, "voice-agent", ...)` in the two tests of a failed turn | ✓ 2026-12-23 |
| 1.7 | test | R9 | `tests/test_agent_evaluation.py` | AEV-AC8 | Redirect `voice-agent` with `prompts.FILES` to files with front matter: two texts give two fingerprints, one text with other front matter gives the same one, and the fingerprint begins with `prompts.load("voice-agent").version`. Comment carries `AC 7` | ✓ 2026-12-23 |
| 1.8 | test | R4 | `tests/test_gateway_hand_over.py` | AGT-AC5 | The two assertions on the second asking's system text use `prompts.load("voice-agent").text` | ✓ 2026-12-23 |
| 1.9 | test | R4 | `tests/test_gateway_follow_up.py` | AGT-AC59 | The expected system text of the follow-up test starts from `prompts.load("voice-agent").text` | ✓ 2026-12-23 |
| 1.10 | test | R4 | `tests/test_brain_agent.py` | PRM-AC10 | The changed-instructions test (BRAIN-AC5) copies `prompts.ROOT`, patches `prompts.ROOT` to the copy, and edits the text of the copied chat prompt below its front matter | ✓ 2026-12-23 |
| 1.23 | code | R6 | `src/homespeaker/records.py` | | Add the frozen dataclass `Carried(name: str, version: str, added_line: bool = False)`, which `prompts.py` imports; no existing record changes in this row, so no test pins it | ✓ 2026-12-23 |
| 1.11 | code | R2, R3, R5, R11 | `src/homespeaker/prompts.py` | | New module as the design says: `ROOT`, `FILES`, `UnreadablePromptError(OSError)`, `load(name)` reading with `utf-8-sig` on each call, the front-matter split, the frozen `Prompt` (`text` with `repr=False`, `metadata`, `fingerprint`, `version`, `carried`) and `Metadata`, `Carried` as `added_line(name, words)` and `Prompt.carried` give it, `HAND_OVER`, `FOLLOW_UP`, `CLOSING_ANSWER`, `CLOSING_REPORT`, `ADDED_LINES`, `MODEL_SETTINGS` and `problems()`, with `Carried` imported from `records.py` | ✓ 2026-12-23 |
| 1.12 | code | R1 | `src/homespeaker/instructions.md` | | Add the six front-matter lines of `voice-agent` at the top, no blank line after; nothing below changes | ✓ 2026-12-23 |
| 1.13 | code | R1 | `src/homespeaker/brain/instructions.md` | | The same for `chat-agent` | ✓ 2026-12-23 |
| 1.14 | code | R1 | `src/homespeaker/brain/chat_tasks_instructions.md` | | The same for `chat-tasks`; the file's empty first line stays the first line of its text | ✓ 2026-12-23 |
| 1.15 | code | R1 | `src/homespeaker/brain/background_instructions.md` | | The same for `background-task` | ✓ 2026-12-23 |
| 1.16 | code | R1 | `src/homespeaker/brain/researcher_instructions.md` | | The same for `researcher` | ✓ 2026-12-23 |
| 1.17 | code | R1 | `src/homespeaker/brain/voice_instructions.md` | | The same for `voice-research` | ✓ 2026-12-23 |
| 1.18 | code | R1 | `src/homespeaker/unanswered/instructions.md` | | The same for `answer-check` | ✓ 2026-12-23 |
| 1.19 | code | R4, R11 | `src/homespeaker/agent.py` | | Remove `INSTRUCTIONS_PATH`; `run_turn` loads `voice-agent` once per turn and appends the lines and the follow-up to its text | ✓ 2026-12-23 |
| 1.20 | code | R4, R11 | `src/homespeaker/unanswered/check.py` | | Remove `INSTRUCTIONS_PATH`; `call` sends `prompts.load("answer-check").text` | ✓ 2026-12-23 |
| 1.21 | code | R4, R11 | `src/homespeaker/brain/assistant.py` | | Remove `INSTRUCTIONS` and `_read`; `run` loads `chat-agent` and, where it adds it today, `chat-tasks`, joined with nothing between; `_text_graph` takes those `Prompt`s and loads `researcher`; `run_task` loads `background-task`; `_voice_graph` loads `voice-research`; `_memory_graph` loads `chat-agent`; every load stays before the first request | ✓ 2026-12-23 |
| 1.22 | code | R9 | `src/homespeaker/cli.py` | | `_eval` passes `prompts.load("voice-agent").text` to `run_cases`, read once before the cases, in place of `INSTRUCTIONS_PATH` | ✓ 2026-12-23 |

### Phase 2: Traces name the prompts

Goal: every traced model call and every traced turn and run names the prompts it carried and their versions (R6, R7, R8, R11).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R6 | `tests/test_prompt_traces.py` | TRACE-AC13, TRACE-AC14, TRACE-AC15, TRACE-AC16, TRACE-AC17 | New file. A traced call's entry holds `prompt.id` and `llm.prompt_template.version`, comma-joined in the request's order, for an answered and a failed call, of a turn and of a run (chat with tasks, researcher, background task, voice question); different sets differ; the four added lines are named `hand-over`, `follow-up`, `closing-answer`, `closing-report`, none where no closing line was appended; an added line's version is made from its words and changes with them; a summary's entry and a call with no prompt read hold neither; a task's call stored by `TaskStore.add_call` with `carried` is read back without it. Comments carry the TRACE ids and `AC 4` | ✓ 2026-12-23 |
| 2.2 | test | R7 | `tests/test_prompt_traces.py` | TRACE-AC19, TRACE-AC20 | The own entry of a traced turn and run holds `metadata.prompts` with each prompt a request carried, the researcher's included, no added line and no other prompt, an empty object where nothing was carried; a handed-over turn whose prompt was edited between its two askings holds both versions, comma-joined. Comments carry the TRACE ids and `AC 5` | ✓ 2026-12-23 |
| 2.3 | test | R8, R11 | `tests/test_prompt_traces.py` | TRACE-AC18, PRM-AC15 | A prompt file edited after a model call and before the trace is sent leaves the entry with the version of the text that was sent; a prompt with a block that is not YAML, or a field missing, is traced under its name with the version of the text after the block. Comments carry the ids and `AC 6` | ✓ 2026-12-23 |
| 2.4 | test | R6 | `tests/test_tracing.py` | TRACE-AC13 | The two assertions that compare all attributes of a model call's entry (the answered calls and the failed call) also expect `prompt.id` `voice-agent` and `llm.prompt_template.version` `prompts.load("voice-agent").version` | ✓ 2026-12-23 |
| 2.5 | code | R6 | `src/homespeaker/records.py` | | Add `carried: tuple[Carried, ...] = ()` as the last field of `ModelCall` and of `FailedModelCall`; appended with a default, so no test that builds them by position breaks | ✓ 2026-12-23 |
| 2.6 | code | R6, R8 | `src/homespeaker/agent.py` | | `run_turn` keeps a list of `Carried` beside the instructions, in the order of the text (the prompt, each added line named through `_LINE_NAMES`, a line not in it left unnamed, the follow-up); `_call_model` takes it and puts `carried` on the record of a reply and of a failure | ✓ 2026-12-23 |
| 2.7 | code | R6, R8 | `src/homespeaker/brain/recorder.py` | | Add `CARRIED: ContextVar[tuple[Carried, ...]]`, default `()`; `on_chat_model_start` keeps its value for the request, and the record of a reply, of a failure and of an unanswered request gets it | ✓ 2026-12-23 |
| 2.8 | code | R6, R8 | `src/homespeaker/brain/limits.py` | | `LimitMiddleware(run_limits, role, carried)`; where `_send` appends a closing line it adds `closing-report` (research task) or `closing-answer` with that line's words; `CARRIED` is set around `handler` only and reset in a `finally`; no test builds the class, so none breaks | ✓ 2026-12-23 |
| 2.9 | code | R6, R8 | `src/homespeaker/brain/assistant.py` | | Give each `LimitMiddleware` the `carried` of the prompts in its agent's system text: `chat-agent` and `chat-tasks` where added, or `background-task`, for the text role; `researcher` for research; `voice-research` for voice | ✓ 2026-12-23 |
| 2.10 | code | R6 | `src/homespeaker/brain/tasks.py` | | `add_call` leaves `carried` out of the stored JSON | ✓ 2026-12-23 |
| 2.11 | code | R6, R7, R8, R11 | `src/homespeaker/tracing.py` | | An entry of a call with `carried`, answered or failed, gets `prompt.id` and `llm.prompt_template.version`, comma-joined in order; the own entry's `metadata` always holds `prompts`: from all calls, lines with `added_line` left out, each name's distinct versions in the order first sent, comma-joined, an empty object where nothing was carried | ✓ 2026-12-23 |

### Phase 3: The prompts command

Goal: `homespeaker prompts` lists the prompts with no key (R10).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R10 | `tests/test_prompts.py` | PRM-AC19, PRM-AC20, PRM-AC5 | `homespeaker prompts` prints each of the seven with name, version, purpose, `used_by` and the model its setting holds now (a changed `SPEAKER_BRAIN_MODEL` shows for the four brain prompts) and exits 0, shows the new version after an edit, lists an added prompt of another folder; with no key it lists all and exits 0, with keys set it prints no part of one; a missing field shows `not set`; an unreadable file shows `cannot be read`, the rest are listed and it exits 1. Comments carry the PRM ids and `AC 8` | ✓ 2026-12-23 |
| 3.2 | code | R10 | `src/homespeaker/cli.py` | | Add the subcommand `prompts` with no argument, as the design says: `_load_settings()`, no key check, in the order of `FILES` the name and indented `version:`, `purpose:`, `used_by:`, `model:` (only for a setting in `MODEL_SETTINGS`), `not set` and `cannot be read`, exit 1 when a file cannot be read and 0 otherwise | ✓ 2026-12-23 |

### Phase 4: The guide

Goal: the owner can read how prompts are versioned, compared and changed (R12).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R12 | `tests/test_prompts_guide.py` | PRM-AC21, PRM-AC22 | New file, in the manner of `tests/test_readme.py`: `docs/prompts-guide.md` says why prompts are treated like code, why the version is made from the text, what a registry is and why there is none, and links the OpenInference conventions, the YAML and SHA-256 standards; it names `prompt.id`, `llm.prompt_template.version` and `metadata.prompts`, gives the Phoenix filter `metadata['prompts']` and the steps to change a prompt, with the rebuild and recreate of the services. Comments carry the PRM ids and `AC 10` | ✓ 2026-12-23 |
| 4.2 | docs | R12 | `docs/prompts-guide.md` | | New guide, short and plain, with the content and links that the design of phases 3 and 4 lists | ✓ 2026-12-23 |
| 4.3 | docs | R12 | `README.md` | | Add the guide to prompts to the list under Documentation | ✓ 2026-12-23 |

## 3. Verification

- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_prompts.py` | `uv run pytest` |
| AC 2 | `tests/test_prompts_sent.py` | `uv run pytest` |
| AC 3 | `tests/test_prompts.py` | `uv run pytest` |
| AC 4 | `tests/test_prompt_traces.py` | `uv run pytest` |
| AC 5 | `tests/test_prompt_traces.py` | `uv run pytest` |
| AC 6 | `tests/test_prompt_traces.py` | `uv run pytest` |
| AC 7 | `tests/test_agent_evaluation.py` | `uv run pytest` |
| AC 8 | `tests/test_prompts.py` | `uv run pytest` |
| AC 9 | `tests/test_prompts.py` | `uv run pytest` |
| AC 10 | `tests/test_prompts_guide.py` | `uv run pytest` |
| AC 11 | `tests/test_prompts.py` | `make check` |

## 4. Docs to update

- `docs/prompts-guide.md`: the new guide that PRM-B17 and PRM-B18 ask for
- `README.md`: its list of guides is kept by hand and has to name the new guide
