---
task: checked-claims
complexity: simple
status: completed
specs: [docs/specs/brain-research.spec.md, docs/specs/brain.spec.md, docs/specs/brain-answers.spec.md]
---

# Plan: checked claims, tram directions and whole sentences

## 0. Hand-off

- Triage note: `docs/tasks/checked-claims.triage.md`
- Discovery hand-off: `docs/tasks/checked-claims.handoff.md`
- Specs read: `docs/specs/brain-research.spec.md`, `docs/specs/brain.spec.md`, `docs/specs/brain-answers.spec.md`
- Why this design: the rules for the models are lines of their instruction files. The joining of the report's blocks is a pure function in a module of its own, `brain/report_sentences.py`, so that `limits.py` only hands it the text blocks of the replies. The weather itself still comes from the weather tool (BRAIN-B25); the web is for the reason of something that holds (BANS-B20).
- Opened beyond the reading list: `docs/tasks/checked-claims.task.md` for the wording of the task; `tempergraph.commands.json` for the allowed commands; `src/homespeaker/brain/assistant.py` (lines 280-550) for the leads under Reach; `tests/test_brain_suites.py`, `tests/test_prompts_sent.py`, `tests/test_brain_limits.py` and `tests/test_brain_evaluation.py` (searches and parts) for tests that pin the edited files; `docs/specs/brain-limits.spec.md`, `docs/specs/brain-formatting-signs.spec.md` and `docs/adr/` (searches) for rules of the specs that own `limits.py`.
- Verification: `make check` and `uv run pytest` run the whole suite, so no test that pins an edited file or carries an id of an edited spec is left out.
- After the run, by hand, as the task says: the real-model measurements and the new scores. `homespeaker eval-check` fails for the changed suites until they are committed; `make check` does not run it.

The `Left to the plan` lines of the discovery hand-off:

| Line | Settled by |
|---|---|
| U2: which characters count | R1: a sentence end is `.`, `!`, `?` or `…`; a bracket is one of `()[]{}`; a quotation mark is one of those in `_QUOTES` of `brain/formatting_signs.py`. A block that ends with a closing quotation mark or bracket does not end with a sentence end, so it stays joined |
| U3: several sentence blocks before the sign | R2: only the block right before the sign is looked at; the words before it then end with a sentence end, so nothing moves (row 1.2) |
| U4: several trams within 25 words | No requirement: the limit of BRAIN-B20 stays, no behaviour says how many trams the spoken part names, and the full answer holds the rest |
| U5: a result with no directions | R9: the line speaks of the directions the result holds; where it holds none, its own message is what the model has (TTOOL-B17). No further sentence |
| Words that end in a comma, semicolon or dash | R1: as BRES-B2 lists them, such words count as not ended, so the full stop goes behind their comma, semicolon or dash |
| Lower case after a moved sign | R1: no other character changes, so no capital is made |
| Formatting signs at a block's start or end | R2: blocks are read as written, so such a block is no whole sentence |
| A next block that begins with white space or `...` | R1: the first character as written counts. White space is no sign. `...` begins with a full stop: one dot moves, and the sentence's own stop and the two left read as `...` |
| Words before and after a search run together | No row: there is no mark, and BRES-B1 puts nothing between blocks |
| The terminal has no reminder or task tool | R4: the line speaks of what a tool of the model's own can show |
| A claim the tools cannot show | R4: the same words |
| A check whose tool fails or has nothing to say | R5: the correction is made only where the result shows that the claim is wrong |
| A wrong claim about a reminder or a task | No line: the instructions set or cancel only on a wish for it, and no behaviour adds to that |
| What can change: earlier answers, a failed lookup, several facts | R7: not from memory. A failed lookup is under the line "Never say that you did something that no tool result shows", and the limits of BLIM-B2 stay |
| CI's `eval-check` | No row: see "After the run" above |
| Line 14 of the researcher's instructions | R3: a new line is added and line 14 stays as it is |
| The size of the chat instructions | No row: the added lines are counted as the others are, and the whole suite runs |

The open question of the hand-off (a closing request answered without words) stays as its default a: no row. The leads under `Reach` need no change: `prompts.py`, `assistant.py` (the spoken answer keeps its joining and the stand-in researcher has no blocks), the closing check in `limits.py` (it asks only whether there are words), `formatting_signs.py`, `agent_evaluation.py` and `chat_tasks_instructions.md`.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 4 | Where a block of whole sentences follows words that end with no sentence end, colon, bracket or quotation mark, and the next block begins with `.`, `,`, `;` or `:`, that sign is taken from the next block and a full stop stands against the last of the words before, with one space between it and the sentences, in place of any white space there. Every word is kept | BRES-B2, BRES-AC2 |
| R2 | AC 4 | Every other report is the text blocks of the turn's replies joined as written, before the formatting signs are taken out; a task without words has `No report was made for this task.` | BRES-B1, BRES-B2, BRES-B3, BRES-AC1, BRES-AC3, BRES-AC4 |
| R3 | AC 5 | The researcher's instructions ask to put the words of a page in quotation marks as a part of a sentence of its own | BRES-B4, BRES-AC5 |
| R4 | AC 1 | The chat instructions ask to check with the model's own tool what a message takes as true about trams, the weather, a reminder or a background task before a reason is looked for | BANS-B18, BANS-AC8 |
| R5 | AC 1 | The chat instructions ask, where the check shows it wrong, to say so kindly and give what is true | BANS-B19, BANS-AC9 |
| R6 | AC 1 | The chat instructions ask to look on the web for the reason only where the claim holds and the person wants the reason | BANS-B20, BANS-AC10 |
| R7 | AC 2 | The chat instructions ask to look up what can change and not to answer it from memory | BRAIN-B46, BRAIN-AC33 |
| R8 | AC 2 | The chat instructions ask to answer what cannot change directly | BRAIN-B47, BRAIN-AC34 |
| R9 | AC 3 | The instructions of the chat, the background task and a spoken question ask to name the direction or destination in every answer about trams, one that says that no tram runs included | BRAIN-B50, BRAIN-AC37 |
| R10 | AC 2, AC 3 | The instructions of the chat, the background task and a spoken question keep asking to use a tool and never guess, and to speak of missing live times only when a result says so | BRAIN-B48, BRAIN-B49, BRAIN-AC35, BRAIN-AC36 |

## 2. Phases

### Phase 1: Reports read as whole sentences

Goal: a sentence set inside another one is kept apart in a report, and the researcher is told to quote within its own sentences.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_brain_research.py` | BRES-AC2 | New module, its docstring naming `docs/specs/brain-research.spec.md`, with the `claude` fixture of `test_brain_manners.py` and a helper that answers the researcher's requests with given replies in order (`reply(*texts)` makes one text block for each) and returns `home.assistant.run_research(...)`, called as `researched` in `test_brain_formatting_signs.py` does. A parametrized test, comment `# BRES-AC2, AC 4`, of blocks and the report: (a) `Visitors may take photos`, ` Flash is not allowed.`, `. Tripods need a permit.` give `Visitors may take photos. Flash is not allowed. Tripods need a permit.`; (b) `The library lends tools ` (ends with a space), ` Members pay nothing.`, `; others pay a deposit.` give `The library lends tools. Members pay nothing. others pay a deposit.`; (c) `The rules are short`, ` 2 bags are allowed.`, `, no more.` give `The rules are short. 2 bags are allowed. no more.`; (d) `Entry is possible`, ` It is free!`, `: bring a card.` give `Entry is possible. It is free! bring a card.`; (e) `Prices are low`, ` Children pay **nothing**.`, `. Ask inside.` give `Prices are low. Children pay nothing. Ask inside.`; (f) a turn whose first reply holds `The garden opens early` and ` Dogs stay outside.` with `stop="pause_turn"` and whose second holds `. Bring a coat.` gives `The garden opens early. Dogs stay outside. Bring a coat.` | ✓ 2026-12-24 | |
| 1.2 | test | R2 | `tests/test_brain_research.py` | BRES-AC1, BRES-AC3, BRES-AC4 | A parametrized test, comment `# BRES-AC1, BRES-AC3, AC 4`, that each of these gives the blocks joined unchanged: `The shop is called `, `Blue Lantern Ltd.`, ` It sells maps.`; `The museum is called `, `Museum of Clouds.`, ` It opens at ten.`; `The page says `, `it is for use in examples`, `. It also says more.`; `The notice says:`, ` Keep out.`, `, it adds.`; `The notice says "`, `Keep out.`, `, and no more.`; `Opening times (`, `Closed on Mondays.`, `; see above).`; `It is open.`, ` Entry is free.`, `, they say.`; `They wrote`, ` He said "no."`, `, then left.`; `Visitors may take photos`, ` Flash is not allowed.`, ` Tripods are allowed.`, `. Bring a permit.`; `Flash is not allowed.`, `. Tripods need a permit.`; and a turn paused in the middle of a sentence (`The hall is ` with `stop="pause_turn"`, then `open daily.`). A second test, comment `# BRES-AC4`: a researcher that answers every request with `reply(search(), found(), stop="pause_turn")` has the report `limits.NO_REPORT` | ✓ 2026-12-24 | Blocks with no mark stay joined as written, and a task without words has the fixed line |
| 1.3 | code | R1, R2 | `src/homespeaker/brain/report_sentences.py` | | New module, its docstring naming BRES-B2, with `joined_blocks(blocks: Sequence[str]) -> str` and no import of LangChain. It copies the blocks into a list and builds `words` from them in order. A block is set inside another, and is added as `f"{words.rstrip()}. {block.lstrip()}"`, when all hold: `words.rstrip()` is not empty and its last character is none of `.!?…`, `:`, `()[]{}` and the quotation marks `"'\u2018\u2019\u201a“”„«»\u2039\u203a`; `block.strip()` is not empty, its first character is a capital letter (`str.isupper`) or a digit (`str.isdigit`) and its last is one of `.!?…`; there is a next block and it starts, as written, with `.`, `,`, `;` or `:`. Then the first character of that next block is cut off in the list. Every other block is added as it is. The characters are named constants and the test of the three conditions is a function of its own, all annotated | ✓ 2026-12-24 | |
| 1.4 | code | R1, R2 | `src/homespeaker/brain/limits.py` | | In `ReportWords.awrap_model_call` build `whole` as `joined_blocks` of the text blocks of all `replies`, one reply after the other, in place of `"".join(message.text for message in replies)`; the removal of formatting signs and `NO_REPORT` stay behind it. Add beside the class `_text_blocks(message: AIMessage) -> list[str]`: the content itself when it is a string, else in order each string item and the `text` of each item of type `text`, so that searches, pages and thinking are left out. Extend the comment at the join to say that a sentence set inside another is kept apart (BRES-B2). No signature of the class changes; no test names `ReportWords` | ✓ 2026-12-24 | |
| 1.5 | test | R3 | `tests/test_brain_research.py` | BRES-AC5 | A test, comment `# BRES-AC5, AC 5`, that the system text of the lone researcher's request (`claude.of("research")[0]`) matches `words that you take from a page in quotation marks, as a part of a sentence of your own` | ✓ 2026-12-24 | |
| 1.6 | code | R3 | `src/homespeaker/brain/researcher_instructions.md` | | Add, after the line that begins "Report in plain text without Markdown", the line `- Put words that you take from a page in quotation marks, as a part of a sentence of your own.` No other line changes | ✓ 2026-12-24 | |

### Phase 2: Claims, lookups and directions

Goal: the answering models are told to check claims, to look up what can change and to say where trams go.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R10 | `tests/test_brain_manners.py` | BRAIN-AC35, BRAIN-AC36 | Add `told_for_a_voice_question(claude, folder) -> str` (asks `home.voice(...)` and returns the system text of `claude.of("voice")[0]`) and name `brain.spec.md` in the module docstring. A test over the chat, the background task and the voice question, comment `# BRAIN-AC35, BRAIN-AC36`, that the text matches `Use a tool when you need information you do not have\. Never guess a fact that a tool can give you` and `only when live_data_unavailable is true[^.]*no live times, only the timetable` | ✓ 2026-12-24 | The lines on guessing and on missing live times stay in all three instructions |
| 2.2 | test | R4, R5, R6, R7, R8 | `tests/test_brain_manners.py` | BANS-AC8, BANS-AC9, BANS-AC10, BRAIN-AC33, BRAIN-AC34 | A test of the chat instructions, comment `# BANS-AC8, BANS-AC9, BANS-AC10, AC 1`, for a chat message and for a `think` question, with `takes as true something about trams, the weather, a reminder or a background task[^.]*check it with that tool before you look for a reason`, `If the result shows that it is wrong, say so kindly and give what is true` and `on the web for the reason only when it holds and the person wants the reason`. A second test, comment `# BRAIN-AC33, BRAIN-AC34, AC 2`, with `Look up what can change, such as who holds an office, a price, opening hours, a result or a version, and do not answer it from memory` and `what cannot change, such as a sum[^.]*directly from what you know` | ✓ 2026-12-24 | |
| 2.3 | test | R9 | `tests/test_brain_manners.py` | BRAIN-AC37 | A test over the chat, the background task and the voice question, comment `# BRAIN-AC37, AC 3`, that the text matches `Name the direction or destination in every answer about trams[^.]*each tram where it goes[^.]*when none leaves, that none does towards the directions the result holds` | ✓ 2026-12-24 | |
| 2.4 | code | R4, R5, R6, R7, R8, R9, R10 | `src/homespeaker/brain/instructions.md` | | Replace the line that begins "Answer simple questions directly" with three lines: `- Use a tool when you need information you do not have. Never guess a fact that a tool can give you.`; `- Look up what can change, such as who holds an office, a price, opening hours, a result or a version, and do not answer it from memory, however sure you are. Answer what cannot change, such as a sum or a capital, directly from what you know.`; `- When a message takes as true something about trams, the weather, a reminder or a background task that a tool of yours can show, check it with that tool before you look for a reason for it. If the result shows that it is wrong, say so kindly and give what is true. Look on the web for the reason only when it holds and the person wants the reason.` After the "Tram results" line, which stays, add the line `Name the direction or destination in every answer about trams: say with each tram where it goes, and when none leaves, that none does towards the directions the result holds.` The file still ends with a newline | ✓ 2026-12-24 | |
| 2.5 | code | R9, R10 | `src/homespeaker/brain/background_instructions.md` | | After the "Tram results" line, which stays, add the line `Name the direction or destination in every answer about trams: say with each tram where it goes, and when none leaves, that none does towards the directions the result holds.` The line on tools and guessing stays. The file still ends with a newline | ✓ 2026-12-24 | |
| 2.6 | code | R9, R10 | `src/homespeaker/brain/voice_instructions.md` | | After the "Tram results" line, which stays, add the line `Name the direction or destination in every answer about trams: say with each tram where it goes, and when none leaves, that none does towards the directions the result holds.` The limit of two short sentences and 25 words and the line on tools and guessing stay. The file still ends with a newline | ✓ 2026-12-24 | |

## 3. Verification

- `uv run pytest tests/test_brain_research.py tests/test_brain_manners.py`
- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_brain_manners.py` | `uv run pytest tests/test_brain_research.py tests/test_brain_manners.py` |
| AC 2 | `tests/test_brain_manners.py` | `uv run pytest tests/test_brain_research.py tests/test_brain_manners.py` |
| AC 3 | `tests/test_brain_manners.py` | `uv run pytest tests/test_brain_research.py tests/test_brain_manners.py` |
| AC 4 | `tests/test_brain_research.py` | `uv run pytest tests/test_brain_research.py tests/test_brain_manners.py` |
| AC 5 | `tests/test_brain_research.py` | `uv run pytest tests/test_brain_research.py tests/test_brain_manners.py` |

## 4. Docs to update

- None: the specs that this work changes are written already, and no other document describes these instructions or the joining of a report
