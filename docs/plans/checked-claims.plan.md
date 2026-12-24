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
- What is left to build: rows 1.1 to 1.3, which follow BRES-B2 and BRES-B5 as they stand after the review (`docs/tasks/checked-claims.review.md`, findings 1 to 3 and 5). The other rows are built and keep their marks.
- Opened beyond the reading list: `docs/tasks/checked-claims.task.md` for the wording of the task; `tempergraph.commands.json` for the allowed commands; `docs/tasks/checked-claims.report.md` for what is built and where the code differs from the rows.
- Tests outside the rows: `tests/test_brain_limits.py` and `tests/test_brain_records.py` are fitted to the longer chat instructions already (the code report, Deviations), so no row names them; `uv run pytest` runs them.
- Verification: `make check` and `uv run pytest` run the whole suite, so no test that pins an edited file or carries an id of an edited spec is left out.
- After the run, by hand, as the task says: the real-model measurements and the new scores. `homespeaker eval-check` fails for the changed suites until they are committed; `make check` does not run it.

The `Left to the plan` lines of the discovery hand-off:

| Line | Settled by |
|---|---|
| The earlier R1, rows 1.1 to 1.3 and the new cases of BRES-AC2, AC3 and AC6 | R1 and R11, rows 1.1 to 1.3: several sentence blocks in a row move the sign (row 1.1), and the line break is kept (row 1.1) |
| U2: which characters count | R1: a sentence end is `.`, `!`, `?` or `…`; a percent sign is `%`, a degree sign `°`, `℃` or `℉`, and a currency sign a character of the Unicode category `Sc`. A sign moves only behind a letter, a digit or one of these, so brackets, quotation marks and dashes need no list. A block that ends with a closing quotation mark or bracket does not end with a sentence end, so it stays joined |
| U3: several sentence blocks before the sign | R1: they count together |
| U4: several trams within 25 words | No requirement: the limit of BRAIN-B20 stays, no behaviour says how many trams the spoken part names, and the full answer holds the rest |
| U5: a result with no directions | R9: the line speaks of the directions the result holds; where it holds none, its own message is what the model has (TTOOL-B17). No further sentence |
| Punctuation around a word before BRES-B5 looks at it | R11, row 1.3: brackets, quotation marks, formatting signs, dashes and `,;:!?…` are set aside, and the full stops are kept for the abbreviation. For a word that ends in a digit, only brackets, quotation marks and formatting signs behind it are set aside, so `2024,` is no number before a unit |
| An empty or white-space-only block | R1: an empty block holds no character and is passed over. A block of white space is read as written: it is no whole sentence and begins with no sign, so between the sentences and the sign nothing moves (row 1.2) |
| Lower case after a moved sign | R1: no other character changes, so no capital is made |
| Formatting signs at a block's start or end | R2: blocks are read as written, so a block that begins with a sign is no whole sentence, and no sign moves behind words that end with one |
| A next block that begins with white space or `...` | R1: the first character as written counts. White space is no sign. `...` begins with a full stop: one dot moves, and the sentence's own stop and the two left read as `...` |
| Words before and after a search run together | No row: there is no mark, and BRES-B1 puts nothing between blocks |
| The terminal has no reminder or task tool | R4: the line speaks of what a tool of the model's own can show |
| A claim the tools cannot show | R4: the same words |
| A check whose tool fails or has nothing to say | R5: the correction is made only where the result shows that the claim is wrong |
| A wrong claim about a reminder or a task | No line: the instructions set or cancel only on a wish for it, and no behaviour adds to that |
| What can change: earlier answers, a failed lookup, several facts | R7: not from memory. A failed lookup is under the line "Never say that you did something that no tool result shows", and the limits of BLIM-B2 stay |
| CI's `eval-check` | No row: see "After the run" above |
| Line 14 of the researcher's instructions | R3: a new line is added and line 14 stays as it is |
| `a capital` as a thing that cannot change | R8: the line stays. It is the task's own example, and BRAIN-AC34 names a sum, which the line names too |
| The size of the chat instructions | No row: the added lines are counted as the others are; see "Tests outside the rows" |

The open question of the hand-off (a closing request answered without words) stays as its default a: no row. The leads under `Reach` need no change: `prompts.py`, `assistant.py` (the spoken answer keeps its joining and the stand-in researcher has no blocks), the closing check in `limits.py` (it asks only whether there are words), `formatting_signs.py`, `agent_evaluation.py` and `chat_tasks_instructions.md`.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 4 | Where one or more blocks of whole sentences in a row follow words that end with a letter, a digit or a percent, degree or currency sign, and the block after them begins with `.`, `,`, `;` or `:`, that sign is taken from that block and stands as a full stop at the end of those words. One space parts it from the sentences, or the white space there as written where it holds a line break. Every other character stays | BRES-B2, BRES-AC2 |
| R2 | AC 4 | Every other report is the text blocks of the turn's replies joined as written, before the formatting signs are taken out; a task without words has `No report was made for this task.` | BRES-B1, BRES-B2, BRES-B3, BRES-AC1, BRES-AC3, BRES-AC4 |
| R3 | AC 5 | The researcher's instructions ask to put the words of a page in quotation marks as a part of a sentence of its own | BRES-B4, BRES-AC5 |
| R4 | AC 1 | The chat instructions ask to check with the model's own tool what a message takes as true about trams, the weather, a reminder or a background task before a reason is looked for | BANS-B18, BANS-AC8 |
| R5 | AC 1 | The chat instructions ask, where the check shows it wrong, to say so kindly and give what is true | BANS-B19, BANS-AC9 |
| R6 | AC 1 | The chat instructions ask to look on the web for the reason only where the claim holds and the person wants the reason | BANS-B20, BANS-AC10 |
| R7 | AC 2 | The chat instructions ask to look up what can change and not to answer it from memory | BRAIN-B46, BRAIN-AC33 |
| R8 | AC 2 | The chat instructions ask to answer what cannot change directly | BRAIN-B47, BRAIN-AC34 |
| R9 | AC 3 | The instructions of the chat, the background task and a spoken question ask to name the direction or destination in every answer about trams, one that says that no tram runs included | BRAIN-B50, BRAIN-AC37 |
| R10 | AC 2, AC 3 | The instructions of the chat, the background task and a spoken question keep asking to use a tool and never guess, and to speak of missing live times only when a result says so | BRAIN-B48, BRAIN-B49, BRAIN-AC35, BRAIN-AC36 |
| R11 | AC 4 | A block that holds no word of a sentence, such as a name, a time or an amount, is no whole sentence: it and the sign behind it stay as written | BRES-B5, BRES-AC6 |

## 2. Phases

### Phase 1: Reports read as whole sentences

Goal: a sentence set inside another one is kept apart in a report, and the researcher is told to quote within its own sentences.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_brain_research.py` | BRES-AC2 | In `test_a_sentence_set_inside_another_is_kept_apart` (comment `# BRES-AC2, AC 4`) keep its six cases and add these cases of blocks and report: (a) `two-sentences-before-the-sign`, which leaves the test of row 1.2: `Visitors may take photos`, ` Flash is not allowed.`, ` Tripods are allowed.`, `. Bring a permit.` give `Visitors may take photos. Flash is not allowed. Tripods are allowed. Bring a permit.`; (b) `The shop has rules\n\n`, `Bags stay outside.`, `. Ask inside.` give `The shop has rules.\n\nBags stay outside. Ask inside.`; (c) `The hall is in room 4`, ` Shoes are not worn.`, `. Ask inside.` give `The hall is in room 4. Shoes are not worn. Ask inside.`; (d) `Members save 10%`, ` Guests pay in full.`, `, they say.` give `Members save 10%. Guests pay in full. they say.`; (e) `The water is 30°`, ` Caps are required.`, `. Ask inside.` give `The water is 30°. Caps are required. Ask inside.`; (f) `A ticket costs 5 €`, ` Children go free.`, `. Ask inside.` give `A ticket costs 5 €. Children go free. Ask inside.`; (g) `The rule is short`, ` Keep dry.`, an empty block, `. Ask inside.` give `The rule is short. Keep dry. Ask inside.` | ✓ 2026-12-24 | |
| 1.2 | test | R2, R11 | `tests/test_brain_research.py` | BRES-AC1, BRES-AC3, BRES-AC4, BRES-AC6 | In `test_blocks_of_one_sentence_are_joined_as_written` make the comment `# BRES-AC1, BRES-AC3, BRES-AC6, AC 4`, take out the case `two-sentences-before-the-sign`, and in `after-a-bracket` make the inner block `Closed all week.`, so that only the bracket keeps it joined. Add these cases: after a comma, `The sign says, `, `Towels are not lent.`, `.`; after a semicolon, `The pool is open;`, ` Caps are required.`, `, so they say.`; after a dash, `The rule is simple —`, ` Shoes are not worn.`, `. Ask inside.`; a block of white space before the sign, `Prices are low`, ` Children pay nothing.`, `\n`, `. Ask inside.`; an abbreviation in a name, `We bought it from `, `Acme Inc.`, `, a map shop.`; a word that a name keeps small, `The hall is called `, `Museum of Clouds.`, `. It is free.`; letters with full stops, `Boats leave `, `Daily a.m.`, `: not later.`; a unit after a number, `The walk is `, `12 km.`, `; bring water.`; a time, `The doors open at `, `5 p.m.`, `, not before.` The test of `# BRES-AC4` stays | ✓ 2026-12-24 | Blocks with no mark, and those of a name, a time or an amount, stay joined as written, and a task without words has the fixed line |
| 1.3 | code | R1, R2, R11 | `src/homespeaker/brain/report_sentences.py` | | Rewrite to BRES-B2 and BRES-B5, both named in the module docstring; `joined_blocks(blocks: Sequence[str]) -> str` keeps its signature, and there is no import of LangChain. It passes over blocks that are `""` and reads the others once, as written, keeping `words` (the report so far) and `run` (the blocks of whole sentences in a row not yet added). A block of whole sentences is added to `run`. At any other block: when `run` is not empty, `words` can take a full stop and the block starts with `.`, `,`, `;` or `:`, then `words` becomes `_with_full_stop(words, run)` and the block is added without its first character; else `run` and then the block are added as they are; `run` is emptied either way. It returns `words + run`. Helpers: `_can_take_a_full_stop(words)` is true when `words.rstrip()[-1:]` is not empty and is `isalnum()`, one of `%°℃℉`, or of the Unicode category `Sc`. `_with_full_stop(words, run)` takes `before = words.rstrip()` and as `gap` the white space behind `before` in `words` followed by the white space in front of `run`, makes `gap` one space when it holds no `\n`, and returns `f"{before}.{gap}{run.lstrip()}"`. `_is_whole_sentences(block)`: `block.strip()` is not empty, begins with a capital (`str.isupper`) or a digit (`str.isdigit`), ends with one of `.!?…` and holds a word of a sentence. `_holds_a_word_of_a_sentence(sentences)` goes through `sentences.split()`: `bare` is the word stripped of brackets `()[]{}`, quotation marks `"'\u2018\u2019\u201a“”„«»\u2039\u203a`, the formatting signs (asterisk, underscore, backtick), the dashes `-\u2013—` and `,;:!?…`; `name` is `bare.strip(".")`. It is a word of a sentence when `name[:1].islower()`, `name` is none of `a an and as at but by da de etc for from in la le nor of on or the to upon van von vs with`, `bare` does not match all of `(?:[^\W\d_]\.)+`, and the word before it, with brackets, quotation marks and formatting signs stripped from its end, does not end with a digit. The characters and the list are named constants, all functions are annotated, and `_is_set_inside` and `_LEADING_ON` go | ✓ 2026-12-24 | |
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
