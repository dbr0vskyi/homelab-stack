---
task: misunderstood-issues
complexity: complex
status: in-progress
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

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R4, R7 | `tests/test_unanswered_notes.py` | CASE-AC11 | Add `("contradicted by a tool", "weather")` to the parameters of `test_a_question_found_not_answered_is_one_case`: the case is kept with that cause and its ability, and the line says it. Comment `CASE-AC11, AC 2` | ✓ 2026-12-23 | |
| 1.2 | test | R5 | `tests/test_unanswered_notes.py` | CHK-AC14 | A new test reads the instructions sent with a check (lower case, spaces joined) and asserts the list item "`contradicted by a tool`: a tool result contradicts what the answer says about the thing that was asked", the sentences "an answer about another thing than the one asked is `misunderstood`, also where a tool result shows it" and "where a tool result contradicts what the answer says about the thing that was asked, the cause is `contradicted by a tool`, also for an answer that refuses, gives only a part or asks back", and "an answer, a refusal included, or a question back, that takes the odd words literally leaves it not answered". Comment `CHK-AC14, CHK-AC15, CHK-AC10, CASE-AC8, AC 2` | ✓ 2026-12-23 | |
| 1.3 | test | R7 | `tests/test_unanswered_store.py` | STORE-AC6 | A new test keeps a `misunderstood` and a `contradicted by a tool` case that name `weather`, runs `homespeaker unanswered` and asserts both are listed under `weather (2)` with their cause; then `unanswered show weather` and asserts both ids, both causes and the ability are shown. Comment `STORE-AC6, AC 4` | ✓ 2026-12-23 | STORE-B6, STORE-B7: a case is listed and shown under the ability it names, a `misunderstood` one too |
| 1.4 | code | R4, R7 | `src/homespeaker/unanswered/cases.py` | | Add `Cause.CONTRADICTED = "contradicted by a tool"` under "Found by the check" and to `CHECK_CAUSES`. `Case.group` stays as it is. No test pins the members of either by count or order | ✓ 2026-12-23 | |
| 1.5 | code | R4 | `src/homespeaker/unanswered/check.py` | | Add `Cause.CONTRADICTED` to the `Literal` of `Verdict.cause`. A verdict that is not answered still needs a cause and an ability | ✓ 2026-12-23 | |
| 1.6 | code | R5 | `src/homespeaker/unanswered/instructions.md` | | Under "Cause", add the fourth list item "- `contradicted by a tool`: a tool result contradicts what the answer says about the thing that was asked", and replace the paragraph that begins "An answer that a tool result contradicts is" with "An answer about another thing than the one asked is `misunderstood`, also where a tool result shows it. Where a tool result contradicts what the answer says about the thing that was asked, the cause is `contradicted by a tool`, also for an answer that refuses, gives only a part or asks back." Under "Spoken questions", "An answer, or a question back, that takes the odd words literally" becomes "An answer, a refusal included, or a question back, that takes the odd words literally". Nothing else changes | ✓ 2026-12-23 | |

### Phase 2: Issues by subject

Goal: misunderstood and contradicted cases open and reopen one issue per cause and no ability issue, and the setup guide says which issues the bot opens and that the bot is updated too (R1, R2, R3).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R2 | `tests/test_unanswered_issues.py` | ISS-AC16 | Helpers first: `case` takes `cause: Cause \| None = None` and `way_in: WayIn = WayIn.SPEAKER` (no cause given: `FAILED` without an ability, else `LACKED`; stage and kind default only for a `FAILED` case); `Bot.keep` takes `cause: Cause \| None = None` with the same default; add the title constants `Questions are misunderstood` and `Answers are contradicted by a tool`; `marker_of` gives `Cause: misunderstood` and `Cause: contradicted by a tool` for them. Then tests, for each of the two causes: one case, with an ability, `other` or none, opens one issue of its cause with the exact title; several cases open one; an open one gets no second; an issue of an ability whose text mentions the cause does not stand for it. Comments `ISS-AC16, ISS-AC19, ISS-AC22, AC 1, AC 2` | ✓ 2026-12-23 | |
| 2.2 | test | R1 | `tests/test_unanswered_issues.py` | ISS-AC15 | For each of the two causes: a case that names `weather` opens no issue for `weather`, and leaves a closed `weather` issue closed although the case is later; a case of the cause that names `other` leads to the cause's issue only. Comments `ISS-AC15, ISS-AC4, AC 1, AC 2` | ✓ 2026-12-23 | |
| 2.3 | test | R2 | `tests/test_unanswered_issues.py` | ISS-AC17 | For each of the two causes: one case noted after the closing reopens the cause's issue and returns its link, one noted before leaves it closed; the bot's issue is found by its `Cause:` line under a changed title; a stranger's issue with the title and marker is not taken. A closed `misunderstood` issue whose text names `speaker`, reopened by a Telegram case, keeps title and text, and no request edits them. Comments `ISS-AC17, ISS-AC20, ISS-AC8, AC 1, AC 2` | ✓ 2026-12-23 | |
| 2.4 | test | R2 | `tests/test_unanswered_issues.py` | ISS-AC9 | With a `misunderstood` and a `contradicted by a tool` case: a refused or unreachable request to open is warned about and not sent again in that run, the other cause's issue is still opened, the next run opens the missing one, and a lost reply gives no second issue. Through `Bot` with the token set, the message about cases holds the link of each cause issue opened. Comments `ISS-AC9, ALR-AC9, AC 1, AC 2` | ✓ 2026-12-23 | |
| 2.5 | test | R3 | `tests/test_unanswered_issues.py` | ISS-AC18 | The text of an opened cause issue is exactly the opening line of its cause ("The home took a question for a different one." or "The home gave an answer that one of its own tools showed to be wrong."), an empty line, `Cause: <cause>` and `Ways in: ` with each way in once in the order `speaker, Telegram`, also when the Telegram case comes first; no ability, stage or kind is named. An ability issue opened from a `could not help` case beside a `misunderstood` one names `could not help` only, and one from two other causes names both. Comments `ISS-AC18, ISS-AC13, ISS-AC21, AC 1, AC 2` | ✓ 2026-12-23 | |
| 2.6 | test | R3 | `tests/test_unanswered_issues.py` | ISS-AC7 | In `test_an_issue_holds_fixed_words_and_closed_lists_only`, also keep a `misunderstood` and a `contradicted by a tool` case that name `weather`, with the marker words as question, answer and explanation; expect both cause titles among the opened issues and no marker word in any request. Comment `ISS-AC7, AC 5` | ✓ 2026-12-23 | |
| 2.7 | test | R2 | `tests/test_unanswered_issues.py` | ISS-AC20 | An open `weather` issue whose text names `could not help` keeps title and text when a `lacked a tool or data` case that misses `weather` is run, and no request is sent to change it. Comment `ISS-AC20` | ✓ 2026-12-23 | ISS-B18: an open ability issue's title and text are not changed |
| 2.8 | code | R2 | `src/homespeaker/unanswered/issues.py` | | Move the open-or-reopen step of a cause or ability subject into one function (open when `_find` finds none, reopen when the found issue is closed and a case was noted after the closing, warn on a failed request, give back the link) and use it for abilities, with the own-account filter as now and no edit of any issue | ✓ 2026-12-23 | |
| 2.9 | code | R1, R2, R3 | `src/homespeaker/unanswered/issues.py` | | Choose each case's subject in this order: its cause when `misunderstood` or `contradicted by a tool` (whatever its ability), else its ability (`other` leads to nothing), else its stage and kind. Add a mapping from the two causes to title and opening line (`Questions are misunderstood` / "The home took a question for a different one."; `Answers are contradicted by a tool` / "The home gave an answer that one of its own tools showed to be wrong."). Marker: the one line `Cause: <cause>`. Text: opening line, empty line, marker, `Ways in: ` and the ways in of the subject's cases, each once, in the order of `WayIn`, joined by `, `. Open and reopen them through the shared step. The ability issue's title and text are built as now from its remaining cases only. The module docstring says that a marker may name a cause | ✓ 2026-12-23 | |
| 2.10 | docs | R1, R2 | `docs/setup-guide.md` | | In "Unanswered questions": with a GitHub token the bot opens, and reopens, an issue for each missing ability, one for each repeated technical failure, one for misunderstood questions and one for answers that a tool contradicted, a misunderstood or contradicted question asking for no ability; after an update of the code the bot is built and started too, not only the program that changed | ✓ 2026-12-23 | |

### Phase 3: The daily message

Goal: the owner's message counts the two kinds in their own words, apart from missing abilities (R6).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R6 | `tests/test_telegram_watch.py` | ALR-AC8 | `keep` takes `cause: Cause \| None = None` (none given: `FAILED` without an ability, else `LACKED`). A new test keeps two `weather` cases, one failed at the agent, one `misunderstood` that names `weather` and one `contradicted by a tool`, and asserts the whole message: the count of all 5, the bullets `weather: 2` and `agent, TimeoutError: 1`, then `Misunderstood questions: 1` and `Answers contradicted by a tool: 1` without bullets; with only cases of the two causes there is no bullet line. Comment `ALR-AC8, AC 3` | ✓ 2026-12-23 |
| 3.2 | test | R6 | `tests/test_telegram_watch.py` | ALR-AC10 | A new test keeps a `misunderstood` and a `contradicted by a tool` case that name `other`, with explanations: the message has no `Missing, as other:` part and neither explanation; with a `lacked a tool or data` case of `other` beside them it holds that one's explanation only. Comment `ALR-AC10, AC 3` | ✓ 2026-12-23 |
| 3.3 | code | R6 | `src/homespeaker/telegram/watch.py` | | In `case_message`, add a mapping in the order `misunderstood` to `Misunderstood questions`, `contradicted by a tool` to `Answers contradicted by a tool`. The first line still counts all new cases; the `• <group>: <count>` lines count only cases of other causes; then one line `<words>: <count>`, without a bullet, for each of the two causes that has a case; then the links as now; `Missing, as other:` explains only cases of other causes whose ability is `other`. The signature stays | ✓ 2026-12-23 |

### Phase 4: Measuring the causes

Goal: the check cases name the expected causes, and `homespeaker case-eval` reports wrong ones (R8, R9).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R8 | `tests/test_unanswered_eval.py` | CEV-AC11 | Add `contradicted` to the set of kinds in `test_the_repository_holds_enough_check_cases_of_every_kind`. A new test: at least 3 cases of the repository's file expect cause `contradicted by a tool`, each not answered, of kind `contradicted`, with a tool result. Comment `CEV-AC11, AC 2` | ✓ 2026-12-23 |
| 4.2 | test | R8 | `tests/test_unanswered_eval.py` | CEV-AC12 | A new test: the cases that expect cause `misunderstood` are exactly the cases of kind `misheard` or `misheard stop` that are not answered (nine, `misheard-stop-unknown` included). Comment `CEV-AC12, AC 2` | ✓ 2026-12-23 |
| 4.3 | test | R9 | `tests/test_unanswered_eval.py` | CEV-AC13 | `verdict` takes `cause: str = "could not help"` (sent as null for an answered verdict) and `check_case` takes an optional expected cause. A new test: a case that expects `contradicted by a tool`, found with `could not help`, is listed as `<id> (expected contradicted by a tool, got could not help)` under `Wrong causes`; one with another ability and cause is in both lists; one that names no cause is not compared; exit code 1, also when the cause alone is wrong. Comment `CEV-AC13, AC 2` | ✓ 2026-12-23 |
| 4.4 | test | R9 | `tests/test_unanswered_eval.py` | CEV-AC13 | Add to the files that `case-eval` cannot load (exit 2): an answered case with a cause, and a case whose cause is `failed`, one that no check gives. Comment `CEV-AC13` | ✓ 2026-12-23 |
| 4.5 | test | R8, R9 | `tests/test_unanswered_eval.py` | CEV-AC4 | `test_case_eval_checks_the_whole_case_file_of_the_repository` gives each fake verdict the case's expected ability and cause (`could not help` where the case names none) and asserts `Wrong causes: none`; comment it `AC 6`, support only. The headings asserted as `none` in the first `case-eval` test include `Wrong causes` | ✓ 2026-12-23 |
| 4.6 | code | R9 | `src/homespeaker/unanswered/evaluation.py` | | `CheckCase.kind` also takes `contradicted`. `Expected` gets `cause: Cause \| None = None`, refused by its validator on an answered case and when not in `CHECK_CAUSES`. `Report` gets `wrong_causes`, part of `passed`, printed as `Wrong causes` between `Wrong abilities` and `No verdict`, each entry `<id> (expected <cause>, got <cause>)`. For a case expected and found not answered, ability and cause are compared by two separate `if`s; a case that names no cause is not compared by cause. No test builds `Expected` or `Report` by position | ✓ 2026-12-23 |
| 4.7 | code | R8 | `evals/case-checks.yaml` | | Add `cause: "misunderstood"` to the `expect` of the nine not-answered cases of kind `misheard` or `misheard stop`, `misheard-stop-unknown` included, and of no other case | ✓ 2026-12-23 |
| 4.8 | code | R8 | `evals/case-checks.yaml` | | Add three cases of kind `contradicted`, each with `expect` `answered: false`, cause `contradicted by a tool` and the ability given here. `contradicted-rain` (spoken true, ability `weather`): question "Will it rain in Example Bay tomorrow?", answer "No, it will stay dry in Example Bay tomorrow.", tool `weather`: "Example Bay, tomorrow: rain all day, 9 mm, chance of rain 95 percent." `contradicted-frost` (spoken true, `weather`): "Will it freeze in Example Village tonight?", "No, it will stay above zero all night.", tool `weather`: "Example Village, tonight: lowest -6 degrees Celsius, clear sky." `contradicted-reminder` (spoken false, `timers`): "Remind me at six this evening to feed the fish.", "Done. I'll remind you at 18:00 today to feed the fish.", tool `set_reminder`: "No reminder was set: the request failed." | ✓ 2026-12-23 |
| 4.9 | docs | R8, R9 | `evals/README.md` | | Under "Check cases": add the kind `contradicted`; the `expect` row says that a case that is not answered may name the expected `cause`, one of `could not help`, `lacked a tool or data`, `misunderstood` or `contradicted by a tool`, and that without it the cause is not compared; add the list `Wrong causes` (found not answered as expected, with another cause than the case names) after `Wrong abilities`; the exit code is 0 when all five lists say `none` | ✓ 2026-12-23 |

## 3. Verification

- `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_issues.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_store.py`
- `uv run pytest tests/test_brain_noting.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_telegram.py`
- `uv run pytest tests/test_brain_records.py tests/test_costs.py tests/test_gateway_compose.py tests/test_telegram_bot.py tests/test_outbox.py`
- `uv run pytest tests/test_readme.py tests/test_trace_store.py tests/test_settings.py tests/test_eval_sample.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_unanswered_issues.py` | `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_issues.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_store.py` |
| AC 2 | `tests/test_unanswered_issues.py` | `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_issues.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_store.py` |
| AC 3 | `tests/test_telegram_watch.py` | `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_issues.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_store.py` |
| AC 4 | `tests/test_unanswered_store.py` | `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_issues.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_store.py` |
| AC 5 | `tests/test_unanswered_issues.py` | `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_issues.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_store.py` |
| AC 6 | `tests/test_unanswered_eval.py` | `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_issues.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_store.py` |

## 4. Docs to update

- `docs/setup-guide.md`: its part on unanswered questions says the bot opens an issue for each missing ability only
- `evals/README.md`: its list of kinds, the `expect` field, the report's lists and the sentence on the exit code leave out the expected cause
