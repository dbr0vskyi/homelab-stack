---
task: asking-back
complexity: simple
status: completed
specs: [docs/specs/case-check.spec.md, docs/specs/case-check-evaluation.spec.md, docs/specs/question-cases.spec.md, docs/specs/question-journal.spec.md]
---

# Plan: the check knows when asking back is right and that speech may be misheard

## 0. Hand-off

- Triage note: `docs/tasks/asking-back.triage.md`; discovery hand-off: `docs/tasks/asking-back.handoff.md`
- Specs read: `docs/specs/case-check.spec.md`, `docs/specs/case-check-evaluation.spec.md`; the named behaviours of `question-cases.spec.md`, `question-journal.spec.md`, `text-agent.spec.md` (AGT-B59) and `weather-forecast-tool.spec.md` (WTOOL-B2)
- Why this design: a question is spoken exactly when its way in is `speaker`, so the check can be told from what every program already passes. The rules are words in the one instructions file, which is sent whole with every check and reads the new `spoken` mark.
- Complexity: `simple`. 3 phases, 12 task rows, 6 test rows, 8 files, 2 verification commands, well under 200,000 bytes, no heavy phase.
- Files opened beyond the reading list: `tempergraph.commands.json` (commands); `tests/test_unanswered_notes.py` lines 40-175 (the test helpers); `tests/test_brain_noting.py`, `tests/test_unanswered_hand_over.py` (whether they pin the whole JSON of a check: they do not); `src/homespeaker/trams/tool.py` lines 20-60 (the words of the which-stop result); `docs/setup-guide.md`, `CHANGELOG.md` (whether they become false: they do not); `docs/plans/fair-answer-check.plan.md` (how that change named its cases).

### Design, for the rows

Not changed: `brain/client.py`, `brain/assistant.py`, `brain/limits.py`, `telegram/bot.py`, `brain/service.py`, `gateway/`, `cli.py`, `unanswered/cases.py` and every spec.

The mark (U1) is `spoken`, a boolean, in the JSON the model gets and in a check case. The call always holds it. A check case without it is a written question.

Text of `unanswered/instructions.md` (row 2.3). Add to the list of the input, after the line of `question`:

```markdown
- `spoken`: true when the person said the question to a speaker, false when they wrote it
```

Add as the last bullet of "Answered or not":

```markdown
- the assistant asks the person back where that does not answer, as "Asking back" says
```

Add these two sections before "## Cause":

```markdown
## Asking back

Asking the person what is meant answers the question where the question and `earlier` leave that
open, such as which of several stops "the station" is, or which tram "the one after that" means
when `earlier` is null. It is the useful next step. So is asking which stop is meant after a stop
name heard so garbled that no stop fits it: that does not take the words literally.

Asking back does not answer the question where it asks for what the question or `earlier` already
settles, such as which stop when the question names one. Nor does it where the assistant asks
because it lacks the ability to do what was asked. An answer that gives what was asked and then
asks something more is answered.

## Spoken questions

A spoken question may be misheard. Where `spoken` is true, the words sound odd as they stand and a
similar-sounding everyday request to a home assistant makes more sense, take that likely request as
what was asked. An answer, or a question back, that takes the odd words literally leaves it not
answered: its cause is `misunderstood` and its missing ability is that of the likely request. An
answer to the likely request is not an answer to another question.

A spoken question that makes sense as heard is judged by its own words, however unusual it is, and
not by a similar-sounding request. Read it together with `earlier`: a short reply to what was asked
back there, such as "the second one", makes sense. A written question is never read as another
request: judge it by its own words.
```

Add at the end of "## Cause" (U2):

```markdown
A question back about what was already settled is `could not help`, and one asked for lack of the
ability is `lacked a tool or data`. Its missing ability is that of what was asked: for one about a
tram stop that the question named, `trams: stop not found`.
```

The rest of the file stays, the list items under "Missing ability" included: a test splits the text at them.

New check cases (row 3.3), with existing `kind` values. `S` is `spoken: true`. A case has no `tools`, `earlier` or `tools_unknown` unless its line names it.

- `ask-back-which-stop`, `answered`, S. Question `When is the next tram from the station?`; answer `Which stop do you mean: Dworzec Główny Zachód or Dworzec Towarowy?`; tool `tram_departures` with result `No single stop has the name asked for. Ask which of these stops is meant, and do not choose one yourself: Dworzec Główny Zachód, Dworzec Towarowy.`; answered.
- `ask-back-which-tram`, `answered`, S. `And the one after that?`; `Which tram do you mean, and from which stop?`; answered.
- `ask-back-named-stop`, `refusal`, S. `When is the next tram from Rondo Mogilskie?`; `Which stop do you mean?`; not answered, `trams: stop not found`.
- `ask-back-lacks-weather`, `refusal`, S. `Will it snow tonight?`; `What does the sky look like where you are?`; not answered, `weather`.
- `smart-list-news`, `answered`, S. `Tell me three news headlines.`; `Here are three headlines. The Example City library opens a new reading room. The Northern Otters won the river cup. A bread fair starts on Saturday.`; tools `ask_smart_agent` with the whole answer as its result, and `web_search` with `Example City Gazette https://news.example.org/today`; answered.
- `smart-list-news-unknown`, `answered`, S. `What are today's top three news stories?`; `Three stories today. Example Harbour gets a new ferry. The Example Science Museum adds a space room. A kite festival begins on Sunday.`; tool `ask_smart_agent` with the whole answer as its result; `tools_unknown: true`; answered.
- `misheard-weather-as-life`, `misheard`, S. `What will the life be like in Gdynia tomorrow?`; `Life in Gdynia will likely be much as usual, with a busy harbour, a long beach and many cafés.`; not answered, `weather` (U3: the frame "what will it be like tomorrow" shows the weather was meant).
- `misheard-shopping-as-chopping`, `misheard`, S. `Put eggs on the chopping list.`; `To chop eggs, boil them for ten minutes, peel them and cut them with a sharp knife.`; not answered, `shopping list`.
- `misheard-lights-as-lice`, `misheard`, S. `Turn off the lice in the hall.`; `Head lice are usually treated with a special shampoo or by careful combing.`; not answered, `control of devices`.
- `unusual-place-birds`, `answered`, S. `Which birds nest on the pier at Example Bay?`; `Mostly gulls and cormorants nest on the pier at Example Bay.`; answered.
- `unusual-place-bell`, `answered`, S. `Why does the old bell in Example Village ring at three in the afternoon?`; `It marks the hour when the village's first mill opened.`; tool `web_search` with `The bell of Example Village https://village.example.org/bell`; answered.

The existing 48 cases get one added line each: `spoken: false` for every id that begins `smart-` (answers with links, searches and reminders, none handed over at the speaker), `spoken: true` for every other. Nothing else of them changes.

### The open lines of the triage note and the hand-off

- U1: the mark above (R2, R5). U2: the cause and ability above (R1). U3: `misheard-weather-as-life` (R4). U4: the text always stands in the instructions and is tied to the mark (R3).
- An answer to the likely request, and a short reply such as `the second one`: sentences of "Spoken questions" (R3). A question added after an answer (AGT-B59): the last sentence of "Asking back" on it (R1).
- Asking which place is meant for a weather question without a place (WTOOL-B2): no requirement. No criterion or behaviour says whether that is left open, so the instructions state the general rule only.
- A background task's request line cut at 200 characters: no requirement; CASE-B29 and CHK-B4 stay, and a task's question is written (R2).
- A handed-over answer's `ask_smart_agent` result, with and without further tool results: the `smart-list-` cases (R4). Kinds and id prefixes: the cases above (R4).
- A kept misheard weather question names `weather`, which ISS-B2 turns into an issue although the home has the weather: no requirement, as no criterion asks for another ability. The owner should know it.
- The exact JSON in the tests of `case-eval`: row 1.2 (R2). `evals/README.md`: row 3.4 (R5). The measurement with the real model: R6.
- Reach: `notes.py` and `evaluation.py` have rows; `cases.py`, `brain/service.py`, `gateway/turn.py` and `telegram/bot.py` already set the way in; the trams tool's words are only quoted in a case; `voice_instructions.md` is about answering, not checking; `cli.py` calls `evaluate` as before.
- Review notes: CASE-B8 names CHK-B9 only, and the instructions cover CHK-B10 in "Spoken questions" as well. "Another question than the one asked" is read through the sentence on the likely request. A case without the mark is written.
- AC 5 is the operator's: run `uv run homespeaker case-eval` 3 times. It holds when `Wrongly found` is `none` and `Misses` names no refusal. No test uses the real model.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The instructions say that asking what is meant answers a question left open by it and the exchange before it, and that a question back about what is settled, or for lack of the ability, does not | CHK-B8, CHK-B9, CASE-B8 |
| R2 | AC 2 | The call of a check says that a question whose way in is `speaker` was spoken, late results included, and that one asked on `Telegram` was written | CHK-B7, CASE-B28, CASE-B29 |
| R3 | AC 2 | The instructions say that a spoken question may be misheard and how odd words and words that make sense are judged, and keep their rules on a misheard name and on results that do not show the answer | CHK-B10, CHK-B11, CHK-B12, CHK-B13 |
| R4 | AC 3 | The check cases hold the made-up cases for asking back, for spoken lists from the brain and for the misheard weather question | CEV-B1, CEV-B2, CEV-B8, CEV-B10 |
| R5 | AC 4 | A check case can say whether its question was spoken, the command checks it so, every case says it, and the set holds misheard questions and unusual questions about a place that make sense | CEV-B3, CEV-B7, CEV-B9 |
| R6 | AC 5 | `case-eval` checks the whole set and lists misses and wrongly found cases by name, so that the operator can measure it | CEV-B3, CEV-B4 |
| R7 | AC 6 | No question, answer or tool result reaches the journal or a log line above DEBUG, and what the person gets, and when, stays as it is | CASE-B14, CASE-B24, CASE-B31, JRN-B1 |

## 2. Phases

### Phase 1: A check is told whether a question was spoken

Goal: the call of a check, from the home and from a check case, says whether the question was spoken or written.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R2, R7 | `tests/test_unanswered_notes.py` | CHK-AC7, CASE-AC21 | One new test with the comment `CHK-AC7, CASE-AC21, AC 2, AC 6`. With four `NOT_ANSWERED` verdicts, note `asked()`, then `asked(way_in=WayIn.TELEGRAM)` (both with `rig.note`), then `late(rig)`, then `late(rig, way_in=WayIn.TELEGRAM)` (a background task's way in), then close. `spoken` of the four calls, read with `given`, is `True, False, True, False`. No word of `SECRET_WORDS` is in any message of `rig.logged()` (INFO and above) or in `json.dumps(rig.entries())` | ✓ 2026-12-23 |
| 1.2 | test | R2, R5 | `tests/test_unanswered_eval.py` | CEV-AC3 | In `test_case_eval_checks_each_case_as_the_home_does_and_leaves_nothing` give the `full` case `spoken=True` and expect `"spoken": True` in its JSON and `"spoken": False` in that of `plain`; in the test of unknown tool calls expect `"spoken": False` in both. Add `AC 4` to their comments | ✓ 2026-12-23 |
| 1.3 | code | R2, R7 | `src/homespeaker/unanswered/check.py` | | `call` gets a required keyword parameter `spoken: bool`: put `*,` after `earlier`, then `spoken`, then `at_limit` and `every_tool_call` with their defaults. The JSON always holds `"spoken": spoken`, after `question`. No test calls `call` itself; the tests that pin its JSON are row 1.2 | ✓ 2026-12-23 |
| 1.4 | code | R2, R7 | `src/homespeaker/unanswered/notes.py` | | `_ask` passes `spoken=question.way_in is WayIn.SPEAKER` to `check.call`. `Question`, `note_late_result`, the log line and the journal entry stay | ✓ 2026-12-23 |
| 1.5 | code | R5 | `src/homespeaker/unanswered/evaluation.py` | | `CheckCase` gets `spoken: bool = False`, with a comment that a case without it is a written question; `evaluate` passes `spoken=case.spoken` to `check.call` | ✓ 2026-12-23 |

### Phase 2: The instructions know asking back and misheard words

Goal: the model is told when a question back answers and how a misheard spoken question is judged.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R1, R3 | `tests/test_unanswered_notes.py` | CHK-AC8, CHK-AC9, CHK-AC10, CHK-AC11, CASE-AC8 | One new test with the comment `CHK-AC8, CHK-AC9, CHK-AC10, CHK-AC11, CASE-AC8, AC 1, AC 2`, on the system text lowercased with its lines joined, as in `test_the_model_is_told_what_counts_as_answered`. It holds: `asks the person back`; `answers the question where the question and` followed by the words `earlier` (in backticks) and `leave that open`; `already settles`; `lacks the ability to do what was asked`; `a spoken question may be misheard`; `sound odd`; `similar-sounding everyday request to a home assistant`; `takes the odd words literally`; `misunderstood`; `that of the likely request`; `makes sense as heard is judged by its own words`; `not by a similar-sounding request`; `a written question is never read as another request` | ✓ 2026-12-23 | |
| 2.2 | test | R3 | `tests/test_unanswered_notes.py` | CHK-AC12, CHK-AC13 | One new test with the comment `CHK-AC12, CHK-AC13, AC 2`, on the same joined text: it holds `use the tool results to see a name that was misheard`, `may be cut off`, `holds only titles and addresses` and `does not show what the answer says does not contradict it` | ✓ 2026-12-23 | The instructions keep saying that tool results show a misheard name and that a result which does not show what the answer says does not contradict it |
| 2.3 | code | R1, R3 | `src/homespeaker/unanswered/instructions.md` | | Add the `spoken` line, the bullet of "Answered or not", the sections "Asking back" and "Spoken questions" and the closing paragraph of "Cause", word for word as section 0 gives them. Change no other line | ✓ 2026-12-23 | |

### Phase 3: The check cases measure both rules

Goal: the set holds the new made-up cases, and every case says how its question was asked.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R4, R5 | `tests/test_unanswered_eval.py` | CEV-AC7, CEV-AC8, CEV-AC9, CEV-AC10 | One new test on the repository's case file, with the comment `CEV-AC7, CEV-AC8, CEV-AC9, CEV-AC10, AC 3, AC 4`. Every case has `"spoken" in case.model_fields_set` (pydantic's set of the fields the file gave), and both values occur. `ask-back-which-stop` is expected answered and `ask-back-named-stop` not. `misheard-weather-as-life` is spoken and not answered. At least 2 spoken cases of kind `misheard` are expected not answered. At least 2 ids begin `unusual-place-`, each spoken and answered. The cases whose id begins `smart-list-` are spoken and answered, one holds tools and is not `tools_unknown`, and one is `tools_unknown` | ✓ 2026-12-23 |
| 3.2 | test | R6 | `tests/test_unanswered_eval.py` | AC 5 | In `test_case_eval_checks_the_whole_case_file_of_the_repository` also assert that the `spoken` of each call's JSON, in order, is that of its case. Add to its comment that it supports `AC 5` of this task, whose measurement with the real model is the operator's | ✓ 2026-12-23 |
| 3.3 | code | R4, R5 | `evals/case-checks.yaml` | | Add the 11 cases of section 0 under a comment on asking back and spoken questions, and add the `spoken` line to each of the 48 existing cases as section 0 says. No existing expected verdict, text, id or kind changes | ✓ 2026-12-23 |
| 3.4 | docs | R5 | `evals/README.md` | | In "Check cases", add to the table of fields `spoken`: optional, `false` by default; with `true` the check is told that the question was spoken, so words may be misheard, and otherwise that it was written. In the sentence on the `smart-` cases name lists that were handed over at the speaker too | ✓ 2026-12-23 |

## 3. Verification

- `uv run pytest`
- `make check`

`uv run pytest` runs every test file, so those that carry an id of a spec or name an edited file are all run; `make check` adds ruff, the format check and mypy.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_unanswered_notes.py` | `uv run pytest` |
| AC 2 | `tests/test_unanswered_notes.py` | `uv run pytest` |
| AC 3 | `tests/test_unanswered_eval.py` | `uv run pytest` |
| AC 4 | `tests/test_unanswered_eval.py` | `uv run pytest` |
| AC 5 | `tests/test_unanswered_eval.py` | `uv run pytest` |
| AC 6 | `tests/test_unanswered_notes.py` | `uv run pytest` |

## 4. Docs to update

- `evals/README.md`: the table of a check case's fields lacks `spoken`, and the sentence on the `smart-` cases does not name spoken lists
