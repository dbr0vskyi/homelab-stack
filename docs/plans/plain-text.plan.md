---
task: plain-text
complexity: complex
status: planned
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

### Phase 2: Clean reports and answers

Goal: a report, the stand-in's included, a text answer and a background task's answer come out without the signs and with keys masked after, while voice answers and the memory keep them (R2 to R6).
Weight: light

### Phase 3: The models' instructions

Goal: the researcher is asked for plain quotations and a short "not found" without opening hours, and the chat model for one question about one thing (R7, R8, R9).
Weight: light

### Phase 4: The check's own rule

Goal: `no_markdown` fails for what a reader sees as formatting and holds for what criterion 6 lists as passing, and `evals/README.md` says so and says that the stand-in's report is cleaned (R10, R3).
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `evals/README.md`: the stand-in researcher's report loses its formatting signs, and the sentence on the checks of every answer says what `no_markdown` fails for (a heading sign, a pair around words, a link, a table row, a quotation sign or `* ` at the start of a line, a code fence) and that a sum, a lone sign, a hashtag, a list item and an address pass
