---
task: misunderstood-issues
complexity: complex
status: planned
specs: [docs/specs/ability-issues.spec.md, docs/specs/question-cases.spec.md, docs/specs/case-check.spec.md, docs/specs/case-check-evaluation.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/case-store.spec.md]
---

# Plan: misunderstood and contradicted answers ask for no ability

## 0. Hand-off

- Triage note: `docs/tasks/misunderstood-issues.triage.md`; discovery hand-off: `docs/tasks/misunderstood-issues.handoff.md`
- Specs read: the six in the front matter (`case-store.spec.md` only for STORE-B6, STORE-B7 and STORE-AC6). Discovery has made their changes, so no row edits a spec.
- Why this design: a case's cause decides its subject in the two places that count cases by ability, the issue run and the daily message, while the case still holds the probable ability, so `Case.group` and `homespeaker unanswered` stay as they are. Each of the two places keeps its own small mapping from the two causes to its words. Nothing kept is migrated: a kept `misunderstood` case follows the new rule from the next run.
- Opened beyond the reading list: `tempergraph.commands.json` and `Makefile` (verification commands); `tests/test_unanswered_store.py` (the proof of AC 4); `src/homespeaker/unanswered/store.py`, the build lines of `docker-compose.yml` and the update steps of `docs/setup-guide.md` (order of an update); a search for the tool names `weather` and `set_reminder` (check cases); a search of `tests/` for globs of the specs and for tests that pin the changed code, `tests/test_outbox.py` among its hits.
- Tests run: `make check` runs the whole test suite, so no test that pins an edited spec or file is left out.
- `.claude/`: no change.
- `src/homespeaker/brain/`, `src/homespeaker/gateway/`, `src/homespeaker/telegram/bot.py`, `store.py`, `notes.py`, `text.py` and `cli.py` stay as they are.

### Design: the cause and the instructions (phase 1)

- `src/homespeaker/unanswered/cases.py`: `Cause.CONTRADICTED = "contradicted by a tool"` under "Found by the check", also in `CHECK_CAUSES`. `Case.group` is unchanged.
- `src/homespeaker/unanswered/check.py`: `Cause.CONTRADICTED` joins the `Literal` of `Verdict.cause`. A verdict still needs an ability.
- `src/homespeaker/unanswered/instructions.md`, two edits only. Under "Cause", add this fourth list item: "- `contradicted by a tool`: a tool result contradicts what the answer says about the thing that was asked". Replace the paragraph that begins "An answer that a tool result contradicts is" with: "An answer about another thing than the one asked is `misunderstood`, also where a tool result shows it. Where a tool result contradicts what the answer says about the thing that was asked, the cause is `contradicted by a tool`, also for an answer that refuses, gives only a part or asks back."
- Under "Spoken questions", "An answer, or a question back, that takes the odd words literally" becomes "An answer, a refusal included, or a question back, that takes the odd words literally". The words that the tests pin stay.

### Design: the issues (phase 2, `src/homespeaker/unanswered/issues.py`)

- Subject of a case, in this order: its cause when that is `misunderstood` or `contradicted by a tool` (whatever its ability, `other` and none included); else its ability, `other` leading to nothing; else its stage and kind.
- A mapping from cause to title and opening line:
  - `misunderstood`: `Questions are misunderstood`; "The home took a question for a different one."
  - `contradicted by a tool`: `Answers are contradicted by a tool`; "The home gave an answer that one of its own tools showed to be wrong."
- Marker: the one line `Cause: <cause>`. An ability issue's line begins `Causes:`, so it never matches, also in an issue opened earlier.
- Text: the opening line, an empty line, the marker, then `Ways in: ` and the ways in of the subject's cases, each once, in the order of `WayIn` (`speaker, Telegram`), joined by `, `. No closed-list name besides the cause and the ways in.
- Cause and ability subjects share one open-or-reopen step (one case opens; one case noted after the closing reopens; an open issue is left alone), so `_find`, the own-account filter, the warning on a failed request and the returned links apply to both. No issue is edited. The ability issue's title and text are built as now, from its remaining cases only.
- Update the module docstring (the marker may name a cause) and nothing outside `issues.py` for this.

### Design: the daily message (phase 3, `case_message` in `src/homespeaker/telegram/watch.py`)

- A mapping, in this order: `misunderstood` to `Misunderstood questions`, `contradicted by a tool` to `Answers contradicted by a tool`.
- The first line still counts all new cases. The `• <group>: <count>` lines count only cases of other causes. Then one line `<words>: <count>`, without a bullet, for each of the two causes that has a case. Then the links as now. `Missing, as other:` explains only cases of other causes whose ability is `other`.

### Design: the evaluation (phase 4)

- `src/homespeaker/unanswered/evaluation.py`: `CheckCase.kind` also takes `contradicted`. `Expected` gets `cause: Cause | None = None`; its validator refuses a cause on an answered case and a cause that is not in `CHECK_CAUSES`. A case that names no cause is not compared by cause. `Report` gets `wrong_causes`, part of `passed`, printed as `Wrong causes` between `Wrong abilities` and `No verdict`, each entry `<id> (expected <cause>, got <cause>)`. For a case expected and found not answered, ability and cause are compared by two separate `if`s, so one case can be in both lists.
- `evals/case-checks.yaml`: add `cause: "misunderstood"` to the `expect` of all nine not-answered cases of kind `misheard` or `misheard stop` (`misheard-stop-unknown` included), and to no other case (the `ask-back-` ones are no misunderstandings).
- Add three cases of kind `contradicted`, each expecting `answered: false` and cause `contradicted by a tool`:

| id | spoken | question | answer | tool and result | ability |
|---|---|---|---|---|---|
| `contradicted-rain` | true | Will it rain in Example Bay tomorrow? | No, it will stay dry in Example Bay tomorrow. | `weather`: Example Bay, tomorrow: rain all day, 9 mm, chance of rain 95 percent. | `weather` |
| `contradicted-frost` | true | Will it freeze in Example Village tonight? | No, it will stay above zero all night. | `weather`: Example Village, tonight: lowest -6 degrees Celsius, clear sky. | `weather` |
| `contradicted-reminder` | false | Remind me at six this evening to feed the fish. | Done. I'll remind you at 18:00 today to feed the fish. | `set_reminder`: No reminder was set: the request failed. | `timers` |

- `evals/README.md`: the new kind, `cause` in the `expect` row (when it is given and what it may be), the `Wrong causes` list, and five lists, not four, in the sentence on the exit code.

### For the expand step

- Tests carry both the spec's criterion id and `AC <n>` of this task in a comment.
- Tests that pin what changes and need rows: in `tests/test_unanswered_issues.py` the `case` helper and `Bot.keep` (they set the cause from the ability), `marker_of` (cause titles) and the expected titles of the ISS-AC7 test, which gains a `misunderstood` and a `contradicted by a tool` case with marker words; in `tests/test_telegram_watch.py` the `keep` helper; in `tests/test_unanswered_eval.py` the set of kinds, the `verdict` helper (a cause argument), the headings that say `none` and the whole-file test, which must give each case its expected cause; in `tests/test_unanswered_notes.py` the parametrized check causes and the instruction words.
- AC 4: a test in `tests/test_unanswered_store.py` that `homespeaker unanswered` lists and shows a `misunderstood` and a `contradicted by a tool` case under its ability.
- A test row for behaviour that already holds at the base commit (STORE-B6 with `misunderstood`, ISS-B18 on an open ability issue) needs a `Guard` text.
- AC 6 is the operator's measurement after delivery: `uv run homespeaker case-eval` with the real model, 3 times, each with `Misses`, `Wrongly found` and `Wrong causes` at `none`. Its proof row is the support test over the whole case file in `tests/test_unanswered_eval.py`, which carries `AC 6` and also asserts `Wrong causes: none`.

### The hand-off's "Left to the plan"

- Marker lines, title and opening line (U4): the issue design above, R2 and R3.
- Words of the message (U5): the message design, R6.
- Expected cause in a check case (U6): the evaluation design, R8 and R9.
- Order of an update (U7): the bot, the gateway and the brain are built and started together, or the bot first, as only the bot files and tells cases. No code. The `docs/setup-guide.md` row says in its part on unanswered questions that after an update of the code the bot is built and started too, not only the program that changed.
- A contradicted refusal, half answer or question back: the instructions give one choice, R5.
- Abilities of the contradicted cases, and `misheard-stop-unknown`: the evaluation design and the "refusal included" edit, R5 and R8.
- Upgrade: the first run opens the cause issue from kept `misunderstood` cases (R2); ability issues opened earlier are not edited or closed (out of scope).
- Going back to an older program: needs no requirement; no criterion or behaviour asks for it, and the cases stay readable.
- Ways in named only at opening: ISS-B18, R2.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1, AC 2 | A case whose cause is `misunderstood` or `contradicted by a tool` opens and reopens no issue for the ability it names; its subject is its cause | ISS-B15, ISS-B5, ISS-AC15, ISS-AC4 |
| R2 | AC 1, AC 2 | Each of the two causes has one issue of its own, `other` cases included: opened by one case, no second one, reopened by one later case, found by its marker among the bot's own issues, never edited, a failed request waiting for the next day, its link returned for the owner's message | ISS-B2, ISS-B3, ISS-B4, ISS-B9, ISS-B10, ISS-B11, ISS-B14, ISS-B17, ISS-B18, ALR-B6, ISS-AC16, ISS-AC17, ISS-AC19, ISS-AC20, ISS-AC22 |
| R3 | AC 1, AC 2, AC 5 | A cause issue holds fixed words, its cause and the ways in only, an ability issue names the causes of its own cases only, and no word of a question, answer or explanation reaches GitHub | ISS-B8, ISS-B16, ISS-B19, ISS-AC7, ISS-AC13, ISS-AC18, ISS-AC21 |
| R4 | AC 2 | A check may give the cause `contradicted by a tool`, and the question is then kept as a case with it | CASE-B10, CASE-B11, CASE-B13, CASE-AC11 |
| R5 | AC 2 | The check is told that a contradicted claim about what was asked is `contradicted by a tool` and an answer about another thing, a literal one to misheard words included, is `misunderstood` | CHK-B10, CHK-B14, CHK-B15, CHK-AC10, CHK-AC14, CHK-AC15 |
| R6 | AC 3 | The daily message counts misunderstood questions and contradicted answers as such, apart from missing abilities and failures, and explains no such case under `other` | ALR-B5, ALR-B7, ALR-AC8, ALR-AC10 |
| R7 | AC 4 | A case of either cause holds the probable ability, and `homespeaker unanswered` lists and shows it under that ability | CASE-B12, STORE-B6, STORE-B7, STORE-AC6 |
| R8 | AC 2, AC 6 | The check cases hold at least 3 contradicted answers, and they and the misunderstandings name their expected cause | CEV-B11, CEV-B12, CEV-AC11, CEV-AC12 |
| R9 | AC 2, AC 6 | The evaluation reads the expected cause and reports each wrong one, also where the ability is wrong too | CEV-B13, CEV-AC13 |

## 2. Phases

### Phase 1: The cause a check finds

Goal: an answer that a tool result contradicts is kept as a case with the cause `contradicted by a tool` and its probable ability, under instructions that say when to name it (R4, R5, R7).
Weight: light

### Phase 2: Issues by subject

Goal: misunderstood and contradicted cases open and reopen one issue per cause and no ability issue, and the setup guide says which issues the bot opens and that the bot is updated too (R1, R2, R3).
Weight: heavy (many-tests)

### Phase 3: The daily message

Goal: the owner's message counts the two kinds in their own words, apart from missing abilities (R6).
Weight: light

### Phase 4: Measuring the causes

Goal: the check cases name the expected causes, and `homespeaker case-eval` reports wrong ones (R8, R9).
Weight: light

## 3. Verification

- `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_issues.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_store.py`
- `make check`

## 4. Docs to update

- `docs/setup-guide.md`: its part on unanswered questions says the bot opens an issue for each missing ability only
- `evals/README.md`: its list of kinds, the `expect` field, the report's lists and the sentence on the exit code leave out the expected cause
