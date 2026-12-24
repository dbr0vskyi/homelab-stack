---
task: plain-text
complexity: complex
status: completed
specs: [docs/specs/brain-formatting-signs.spec.md, docs/specs/brain.spec.md, docs/specs/brain-answers.spec.md, docs/specs/evaluation.spec.md, docs/specs/brain-evaluation.spec.md, docs/specs/brain-privacy.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-tasks.spec.md, docs/specs/brain-web-addresses.spec.md]
---

# Plan: plain reports and answers, a short "not found", one question

## 0. Hand-off

- Triage note: `docs/tasks/plain-text.triage.md`
- Discovery hand-off: `docs/tasks/plain-text.handoff.md`
- Specs read: `brain-formatting-signs.spec.md`, `brain.spec.md`, `brain-answers.spec.md`, `evaluation.spec.md`, `brain-evaluation.spec.md`, `brain-privacy.spec.md`, `brain-web-addresses.spec.md` (Purpose), `brain-records.spec.md` (BREC-B29), all in `docs/specs/`.
- Why this design: the brain changes only the strings it hands on, so the graph's memory keeps the model's own words. The removal and the check are two separate pieces of code with no shared function or pattern, so the check can find what the removal misses.
- Why `complex`: more than 3 phases and more than 10 files.
- Extra files opened beyond the reading list: `brain/web_addresses.py` (how an address is matched today), `tests/test_brain_reply.py` (what pins masking), `tests/test_brain_suites.py`, `Makefile` and `.github/workflows/ci.yml` (whether `make check` reads the committed `chat` score: it checks only the case ids, and `eval-check` runs apart from it), `README.md` and `CHANGELOG.md` (whether the work makes them false: it does not), `tempergraph.commands.json`.

Design of the removal (`src/homespeaker/brain/formatting_signs.py`, one function `without_formatting_signs(text: str) -> str`, importing nothing of the brain):

- It works line by line (split at `\n`, joined again) and returns every character it does not take out, without stripping.
- Heading: all `#`-signs-and-a-space groups at the very start of a line go, so `## ## x` reads `x`. Leading spaces mean the line does not begin with a heading sign.
- Address: begins with `http://`, `https://` or `www.` in any case, or is a name with a dot and an ending of letters followed by `/`; such a name starts only where no letter, digit, dot or hyphen stands before it. It runs to white space, `<`, `>` or `"`.
- Sign: a whole run of one character, `*` or `_` one to three long, or one backtick. A longer run is no sign. Two signs are alike when character and length are the same, so `**word*` is no pair.
- A sign can open when a character other than white space follows it, no letter or digit precedes it and it is not within an address. It can close when a character other than white space precedes it, no letter or digit follows it and, within an address, no letter or digit of that address comes after it.
- One pass from left to right: a closing sign takes the nearest earlier open sign that is alike and has a letter or digit between the two; a sign that closes nothing may open. Both signs of a pair are taken out, save a pair of two underscores around one word of letters, digits and underscores (`__init__`), which is kept and used up.
- Both conditions are read on the text as written, so nested pairs (`**_x_**`) are all found in the one pass and nothing is applied a second time.
- The time grows in step with the length of the text: no pattern searches the rest of a line again for each sign.
- An answer cannot become empty: a pair keeps the letters between its signs, and `_answer` has stripped the words, so their last line holds no `# ` with nothing after it. The "no words" test stays where it is. A report that is nothing but heading signs has no words either way, and needs no test of its own.

Left to the plan, each line of the hand-off:

- U2, heading sign after spaces: the removal does not take it (BSIGN-B2), the check fails for it (EVAL-B45). R1, R10.
- U3, what an address is: as `brain-web-addresses.spec.md` defines it, see the design above. R1, R10.
- The check shares nothing with the removal: R10.
- A text of signs only: cannot become empty, see the design; no code.
- Nested pairs, `## ## x`, a pair that appears once another is out: see the design. R1.
- A long report of lone signs: one pass. R1.
- Three backticks around words on one line, and a `~~~` fence: no behaviour names them, so the removal leaves them (BSIGN-B6); the check fails only for a line that begins with three backticks. R1, R10.
- A late voice answer in the outbox keeps its signs, being a voice answer (BSIGN-B1). R4.
- The request line of a task's message, reminders and the lines on a run's changes are no answer and are not passed through the function: no requirement.
- A task's kept end from before the upgrade and messages already in the outbox are sent as they are: no migration.
- The previous exchange holds the signs: R6.
- The new check also judges the suite `voice-agent`: intended by EVAL-B45. A score holds no fingerprint of a check, so no score becomes stale by it.
- The check reads voice answers and reports with links, tables, quotations or fences, and fails for them: intended (EVAL-B45); no case file changes.
- The other thing that is named (BRAIN-B44 beside BRAIN-B12): it comes with the link of its source, which is no detail of it. R7.
- `evals/scores/chat.json` is stale after the prompt changes: accepted (triage A6). No file under `evals/scores/` is edited, and `homespeaker eval-check` is not a verification command.

Reach: `brain/service.py`, `brain/evaluation.py` and `brain/reply_parts.py` take what `Assistant` returns or what memory holds and need no change; neither does `evaluation/runner.py`.

Where the tests go (a test carries the criterion id of its spec):

- A new `tests/test_brain_formatting_signs.py`: the function (BSIGN-AC3, BSIGN-AC4, a long text of lone signs that stays as it is, `**word*`, nested pairs, `## ## x`), and runs with the fake model for BSIGN-AC1 (in service and the lone researcher), BSIGN-AC2, BRAIN-AC30 and BPRV-AC3.
- `tests/test_brain_evaluation.py`: BEV-AC6, the stand-in's report with a heading and a pair.
- `tests/test_brain_agent.py`: BRAIN-AC31 and BRAIN-AC32 on the researcher's instructions; the existing test matches `facts[^.]*link`.
- `tests/test_brain_manners.py`: BANS-AC7; the existing BANS-AC1 test matches `then ask one question`, which the prompt keeps.
- `tests/test_eval_run.py`: EVAL-AC47 and EVAL-AC53; the existing cases keep their results.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1, AC 2, AC 3 | `without_formatting_signs` takes out heading signs and paired signs of emphasis or code and nothing else, as designed in section 0: addresses, names of code, list items, sums, hashtags, lone signs, links, table rows, quotations and fences stay | BSIGN-B2, BSIGN-B3, BSIGN-B4, BSIGN-B5, BSIGN-B6, BSIGN-AC3, BSIGN-AC4 |
| R2 | AC 1 | `limits.ReportWords` passes the researcher's words through the function after joining the replies of the turn, so the report is clean for the answering model, in service, in an evaluation and for the lone researcher of the `researcher` suite | BSIGN-B1, BSIGN-AC1, BEV-B11 |
| R3 | AC 1 | The stand-in researcher (`assistant._stand_in`) passes the case's report through the function | BEV-B8, BEV-AC6 |
| R4 | AC 2 | `Assistant.run` passes the answer through the function for a text message, `think` included, and not for a voice question; `run_task` does so for a background task's answer. The service and the trace take the returned string as it is | BSIGN-B1, BSIGN-AC2, BREC-B29 |
| R5 | AC 2 | In `run` and `run_task` the signs are taken out first and `redact` masks keys after; the lone researcher's report is clean from R2 before `run_research` masks it | BPRV-B3, BPRV-AC3 |
| R6 | AC 2 | Only the returned string changes: the conversation's memory and so the reply's previous exchange keep the answer as the model wrote it | BRAIN-B37, BRAIN-AC30 |
| R7 | AC 4 | `researcher_instructions.md` gets a rule of its own for a thing that is not found: one or two sentences on what was looked for and not found; at most one other thing that may have been meant, said to be another one, with the link of its source and no details; no opening hours at all, neither of another place nor general ones. The rule holds only where the thing asked about is not found | BRAIN-B43, BRAIN-B44, BRAIN-B45, BRAIN-AC32, BRAIN-B12 |
| R8 | AC 1 | The researcher's rule on the report also says to leave out the formatting signs of a page that it quotes, and keeps plain text, 250 words, the answer first, each fact with its link, what could not be found and where sources disagree | BRAIN-B38, BRAIN-B39, BRAIN-B40, BRAIN-B41, BRAIN-B42, BRAIN-AC31 |
| R9 | AC 5 | `instructions.md` (the prompt `chat-agent`) gets one rule: whenever it asks back, about something personal, an unclear detail or which task to cancel, it asks exactly one question about one thing, the one that changes the answer most. The rules on when to ask stay, and `chat_tasks_instructions.md` is unchanged | BANS-B17, BANS-AC7 |
| R10 | AC 6 | `no_markdown` in `evaluation/checks.py` has code and patterns of its own and imports nothing of the brain. For the answer and the spoken part it fails for `](`; for a line that begins, after spaces or tabs, with `#` signs and a space, `> `, `* `, a vertical bar or three backticks; and for a pair around words on one line, by the same meaning of sign, pair, address and name of code as section 0 gives. A sign within an address opens nothing and closes only where no letter or digit of the address follows it | EVAL-B45, EVAL-B51, EVAL-B52, EVAL-AC47, EVAL-AC53 |

## 2. Phases

### Phase 1: The removal of formatting signs

Goal: a small module of its own takes heading signs and paired signs out of a text and leaves every other character in its place (R1).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_brain_formatting_signs.py` | BSIGN-AC3 | New file, testing `without_formatting_signs` directly with a comment `# BSIGN-AC3, AC 3`. Each of these is returned unchanged: `https://example.org/a_b/_c_`, `https://example.org/s?q=*new*`, `www.` and name-with-path addresses holding `_` and `*`, a line beginning `- ` that holds `5 * 6`, a line beginning `* `, `2*3*4`, `#home`, `#garden`, `room # four`, a lone `*`, `**word*`, a run of four asterisks around a word, a pair split over two lines, a link in Markdown, a table row, a line beginning `> `, a `~~~` fence, a line of three backticks, a heading sign after leading spaces, and a long text of many lone signs. The same test file also asserts that `**https://example.org/page**` reads `https://example.org/page`, that `#### Prices` reads `Prices`, `## ## x` reads `x`, `**open**`, `_today_` and a word between backticks lose their signs, nested `**_x_**` reads `x`, and leading and trailing white space and line breaks are kept | ✓ 2026-12-24 |
| 1.2 | test | R1 | `tests/test_brain_formatting_signs.py` | BSIGN-AC4 | A test with a comment `# BSIGN-AC4`: `max_words` and `__main__` are returned unchanged, `_soon_` reads `soon` and `__very soon__` reads `very soon` | ✓ 2026-12-24 |
| 1.3 | code | R1 | `src/homespeaker/brain/formatting_signs.py` | | New module with a docstring that names `brain-formatting-signs.spec.md`, importing nothing of the brain, with the one public, fully annotated function `without_formatting_signs(text: str) -> str`, as section 0 designs it: line by line (split at `\n` and joined again, no stripping); all `#`-signs-and-a-space groups at the very start of a line go; one left-to-right pass pairs whole runs of one to three `*` or `_` and single backticks by the open and close conditions read on the text as written (addresses as section 0 defines them), a closing sign taking the nearest earlier alike open sign with a letter or digit between; both signs of a pair go, save two underscores around one word of letters, digits and underscores; the time grows in step with the length of the text | ✓ 2026-12-24 |

### Phase 2: Clean reports and answers

Goal: a report, the stand-in's included, a text answer and a background task's answer come out without the signs and with keys masked after, while voice answers and the memory keep them (R2 to R6).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R2 | `tests/test_brain_formatting_signs.py` | BSIGN-AC1 | A run with the fake model (`FakeClaude`, `brain`), comment `# BSIGN-AC1, AC 1`: the researcher replies with a report holding `## Prices`, `*free*`, `**open**` and an address with underscores, also split over a paused turn. The answering model of a text message and of a background task is given the report without the signs, words and address unchanged; `run_research` (lone researcher) returns it the same way | ✓ 2026-12-24 |
| 2.2 | test | R4 | `tests/test_brain_formatting_signs.py` | BSIGN-AC2 | Comment `# BSIGN-AC2, AC 2`: a model answer holding `**Tuesday**` comes back as `Tuesday` from a text message, from a `think` question (`terminal=True`) and from `run_task`, and with its signs from a voice question | ✓ 2026-12-24 |
| 2.3 | test | R6 | `tests/test_brain_formatting_signs.py` | BRAIN-AC30 | Comment `# BRAIN-AC30`: after a text message whose returned answer lost its signs, the next message of the conversation, handled by `BrainService`, sends the model that answer with the signs, and the previous exchange of its reply holds them | ✓ 2026-12-24 |
| 2.4 | test | R5 | `tests/test_brain_formatting_signs.py` | BPRV-AC3 | Comment `# BPRV-AC3`: with the fake API key set, the model writes it so that it is whole only once a pair of signs is taken out (`sk-ant-**fake**`), and also writes it plain. The answer to a text message, the answer of `run_task` and the report of `run_research` hold `**********` and no part of the key; the answer to a voice question, with the key plain, holds `**********` | ✓ 2026-12-24 |
| 2.5 | test | R3 | `tests/test_brain_evaluation.py` | BEV-AC6 | In `test_the_stand_in_gives_the_cases_report_and_the_web_is_not_asked`, the case `told` has the report `## Hours` and, on the next line, `It opens at **ten**.`, and each research task of a `chat` and a `background` run is given `Hours` and `It opens at ten.` on their two lines; the other asserts stay | ✓ 2026-12-24 |
| 2.6 | code | R2 | `src/homespeaker/brain/limits.py` | | `ReportWords.awrap_model_call` passes the joined words of the turn's replies through `without_formatting_signs` (imported from `homespeaker.brain.formatting_signs`); the `NO_REPORT` line and replies with tool calls stay as they are. No signature changes | ✓ 2026-12-24 |
| 2.7 | code | R3 | `src/homespeaker/brain/assistant.py` | | `_stand_in`'s `report` passes what `research` returns through `without_formatting_signs` before it makes the `AIMessage`. No signature changes | ✓ 2026-12-24 |
| 2.8 | code | R4, R5, R6 | `src/homespeaker/brain/assistant.py` | | `Assistant.run` passes the words of `_answer` through `without_formatting_signs` unless the question is a voice question, and `run_task` always does; `redact` is applied to the result, after the removal. The graph's messages and so the memory are not changed, `run_research` and the "no words" test in `_answer` stay as they are, and no signature changes | ✓ 2026-12-24 |

### Phase 3: The models' instructions

Goal: the researcher is asked for plain quotations and a short "not found" without opening hours, and the chat model for one question about one thing (R7, R8, R9).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R8 | `tests/test_brain_agent.py` | BRAIN-AC31 | A new test with a comment `# BRAIN-AC31` reads the system text that the researcher is sent and matches by patterns: plain text without Markdown, a quoted page's formatting signs left out, at most 250 words, the answer first, each fact with its link, what could not be found and where sources disagree | ✓ 2026-12-24 |
| 3.2 | test | R7 | `tests/test_brain_agent.py` | BRAIN-AC32 | A new test with a comment `# BRAIN-AC32, AC 4` reads the researcher's system text and matches by patterns: the rule holds only where the thing asked about is not found; one or two sentences on what was looked for and not found; at most one other thing that may have been meant, said to be another one, with the link of its source and no details; no opening hours at all, neither of another place nor general ones | ✓ 2026-12-24 |
| 3.3 | test | R9 | `tests/test_brain_manners.py` | BANS-AC7 | A new test with a comment `# BANS-AC7, AC 5` reads the chat model's system text and matches the one rule: whenever it asks back, on a personal matter, an unclear detail or which task to cancel, it asks exactly one question about one thing, the one that changes the answer most. The existing BANS-AC1 test stays as it is | ✓ 2026-12-24 |
| 3.4 | code | R8 | `src/homespeaker/brain/researcher_instructions.md` | | The rule on the report also says to leave out the formatting signs of a page that it quotes, and keeps every part it has now, `each with its link` included; the rules on addresses and on quotations from this task stay word for word | ✓ 2026-12-24 |
| 3.5 | code | R7 | `src/homespeaker/brain/researcher_instructions.md` | | A rule of its own, for when the thing asked about is not found: say in one or two sentences what you looked for and did not find; name at most one other thing that may have been meant, say that it is another one, give the link of its source and none of its details; give no opening hours at all, neither of another place nor general ones | ✓ 2026-12-24 |
| 3.6 | code | R9 | `src/homespeaker/brain/instructions.md` | | Under "How you work", one rule: whenever you ask back, about something personal, an unclear detail or which task to cancel, ask exactly one question about one thing, the one that changes the answer most. The rules on when to ask stay word for word, `then ask one question` included; `chat_tasks_instructions.md` is unchanged | ✓ 2026-12-24 |

### Phase 4: The check's own rule

Goal: `no_markdown` fails for what a reader sees as formatting and holds for what criterion 6 lists as passing, and `evals/README.md` says so and says that the stand-in's report is cleaned (R10, R3).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R10 | `tests/test_eval_run.py` | EVAL-AC47 | Add failing cases to `test_every_answer_of_a_suite_is_checked`, keeping the existing ones with their results: `_noon_`, `__very noon__`, a line beginning `* `, a line of three backticks, a heading sign in the spoken part, each expected to fail `no_markdown` although `contains: noon` holds | ✓ 2026-12-24 |
| 4.2 | test | R10 | `tests/test_eval_run.py` | EVAL-AC53 | A new parametrized test with a comment `# EVAL-AC53, AC 6`. `no_markdown` holds for `5 * 6`, `2*3*4`, a lone `*`, a lone backtick, `**word*`, a hashtag, a list item beginning `- `, `https://example.org/a_b/_c_`, `https://example.org/s?q=*new*`, a `www.` and a name-with-path address with such signs, `max_words`, `__main__`, and a pair split over two lines. It fails for a pair of each kind around words, nested pairs, `__very soon__`, `_soon_` and `**https://example.org/page**` | ✓ 2026-12-24 |
| 4.3 | code | R10 | `src/homespeaker/evaluation/checks.py` | | Replace `_MARKDOWN` with code and patterns of this module's own, importing nothing of the brain. `_no_markdown` fails, for the answer and the spoken part, for `](`; for a line that begins, after spaces or tabs, with `#` signs and a space, `> `, `* `, a vertical bar or three backticks; and for a line holding a pair: two like whole runs of one to three `*` or `_`, or single backticks, the first able to open (followed by no white space, preceded by no letter or digit, not within an address), the second able to close (preceded by no white space, followed by no letter or digit, and within an address with no letter or digit of that address after it), with a letter or digit between, save two underscores around one word of letters, digits and underscores, which is used up. An address is as section 0 defines it. The `Failure` it returns and its signature stay as they are | ✓ 2026-12-24 |
| 4.4 | docs | R10, R3 | `evals/README.md` | | The sentence on the stand-in researcher says that the case's `report` loses its formatting signs; the sentence on the checks of every answer says that `no_markdown` fails for a heading sign, a pair of signs around words, a link, a table row, a quotation sign or `* ` at the start of a line and a code fence, and that a sum, a lone sign, a hashtag, a list item, an address and a name of code pass | ✓ 2026-12-24 |

## 3. Verification

- `make check`
- `uv run pytest tests/test_brain_formatting_signs.py tests/test_brain_agent.py tests/test_brain_evaluation.py tests/test_brain_feature_requests.py tests/test_brain_limits.py tests/test_brain_manners.py tests/test_brain_records.py tests/test_brain_reply.py tests/test_brain_service.py tests/test_brain_suites.py`
- `uv run pytest tests/test_eval_cases.py tests/test_eval_checks.py tests/test_eval_report.py tests/test_eval_run.py tests/test_eval_sample.py tests/test_eval_suites.py tests/test_judge_check.py`
- `uv run pytest tests/test_gateway_compose.py tests/test_journal.py tests/test_logs.py tests/test_readme.py tests/test_setup.py tests/test_stack.py tests/test_thermal_exporter.py tests/test_tracing.py`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_brain_formatting_signs.py` | `make check` |
| AC 2 | `tests/test_brain_formatting_signs.py` | `make check` |
| AC 3 | `tests/test_brain_formatting_signs.py` | `make check` |
| AC 4 | `tests/test_brain_agent.py` | `make check` |
| AC 5 | `tests/test_brain_manners.py` | `make check` |
| AC 6 | `tests/test_eval_run.py` | `make check` |

## 4. Docs to update

- `evals/README.md`: the stand-in researcher's report loses its formatting signs, and the sentence on the checks of every answer says what `no_markdown` fails for (a heading sign, a pair around words, a link, a table row, a quotation sign or `* ` at the start of a line, a code fence) and that a sum, a lone sign, a hashtag, a list item and an address pass
