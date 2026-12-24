---
task: judge-follow-up
complexity: complex
status: in-progress
specs: [docs/specs/model-judge.spec.md, docs/specs/judge-check.spec.md, docs/specs/settings.spec.md]
---

# Plan: judge web answers fairly and measure on real ones

## 0. Hand-off

- Triage note: `docs/tasks/judge-follow-up.triage.md`
- Discovery hand-off: `docs/tasks/judge-follow-up.handoff.md`
- Specs read: `docs/specs/model-judge.spec.md`, `docs/specs/judge-check.spec.md`, `docs/specs/settings.spec.md` (CFG-B2, CFG-B17), `docs/specs/brain-records.spec.md` (BREC-B16), `docs/specs/evaluation-report.spec.md` (EREP-B8, EREP-B9). Decision record: `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md`.
- Why this design: the judge's calls already carry `earlier`, `asked_at` and the spoken mark, so `judge.py` does not change. A rubric tells the judge what a web result means, the check's data models gain optional fields, and a stored result gains a fingerprint of its answers, so files of the older form still read.
- Why complex: the rows name more than 10 files, in 5 phases.
- Opened beyond the reading list: `tests/test_judge.py`, `tests/test_judge_check.py`, `tests/test_judge_report.py`, `tests/test_settings.py` (code that pins what changes); `tempergraph.commands.json`, `Makefile` (commands); `src/homespeaker/evaluation/report.py`, `cases.py`, `src/homespeaker/conversation.py`, `src/homespeaker/settings.py`, `src/homespeaker/cli.py` (field types, the default, the options); `src/homespeaker/unanswered/instructions.md` (its web rule, named by the task); `.gitignore` (the private folder is ignored already); `evals/rated-answers.yaml` (its form, first lines); `tests/test_brain_compose.py` and searches of `tests/` and the documents (which tests and documents name the edited files); `docs/specs/brain-records.spec.md`, `docs/specs/evaluation-report.spec.md` (what a report holds).
- Unchanged: `judge.py`, `judge_helpful.md`, `judge_tone.md` (not one byte), `cli.py`, `settings.py`, `.gitignore`, `evals/rated-answers.yaml`, `src/homespeaker/evaluation/{cases,report,runner,checks,interface}.py`, every assistant prompt.
- Limits of the run: no real model call, no rating, stored result or second-round answer is looked for or used, all test data is invented and marked so, no figure of agreement or cost is made up, `main` is not merged.
- Verification leaves no test file out: the first command runs every test that carries an id of the three specs or names a file the rows change.

### Test rules for every phase

- A new or changed test is commented with the spec criterion it asserts and, where it asserts a criterion of this task, `AC <n>`. A guard of behaviour that the code has already (AC 12, the git rule of AC 5) is a row with `Guard` text.
- `tests/test_judge.py`, `tests/test_judge_check.py`, `tests/test_judge_report.py` and the comment above the CFG-AC16 test hold `AC <n>` words of an earlier task. Remove them (spec ids stay), so that no test is read as proving a criterion of this task that it does not assert.
- Each new criterion test of a row without `Guard` text fails before its code row.

### Design: data and code (`src/homespeaker/evaluation/`)

`judge_check.py`:

- `RatedAnswer` and `JudgeCase` gain `earlier: tuple[EarlierExchange, ...] | None = None` (`EarlierExchange` imported from `evaluation/cases.py`: `question`, `answer`). `RatedAnswer` also gains `asked_at: datetime | None = None`. Left out means not known (`None`), a written list is given as it is. In YAML: `earlier: [{question: ..., answer: ...}]`, `asked_at: 2026-01-02T08:30:00`.
- One helper turns `earlier` into `list[Exchange] | None` (`homespeaker.conversation`); `answer_items` passes it and `asked_at` to `ToJudge`, `case_items` passes `earlier`. `looked_up` is still never passed.
- `PRIVATE_ANSWERS_PATH = Path("evals/private/rated-answers.yaml")`. New `load_all_answers(public=RATED_ANSWERS_PATH, private=PRIVATE_ANSWERS_PATH)`: the public answers, then the private ones when the file exists, read by `load_answers` too (so an empty list is refused like any file not of the form). An id in both raises `CheckFileError` naming both paths and each such id. `load_answers` keeps its signature.
- `Opinion.reason` becomes the present constrained string `| None = None`: left out or without value is `None`, `""` or spaces stay refused.
- `_load` takes a keyword `hint: str = ""`, which `_broken` appends. Only `load_ratings` passes ` evals/README.md says how to add ratings.`; a message about answers or cases ends after the problem. `_load` also catches `ValueError` (after the `ValidationError` clause): PyYAML raises it for an impossible unquoted date such as `asked_at: 2026-13-01 08:00:00`. `include_input=False` stays.
- New `fingerprint(answers) -> str`: SHA-256 (`hashlib`) of `json.dumps` of a list, sorted by id, of `[id, question, answer, spoken, earlier, asked_at]`, where `earlier` is `null` or a list of `[question, answer]` and `asked_at` is `null` or `isoformat()`. `part`, `looked_up` and ratings are not in it. It holds no private text, and a comment explains what a hash is for.
- `QualityTotals` gains `answers_fingerprint: str | None = None`; `None` is a result stored in the older form. `totals_of` and `stored_for` take the fingerprint as a new argument; `stored_for` matches quality, model, prompt version and fingerprint, so `None` never matches. `store_text` keeps every old entry as now; its docstring and the module docstring (four YAML files) are brought up to date.

`judge_command.py`, `check_judge`:

- Loads answers with `load_all_answers` (so `load_ratings` knows the ids of both files), takes `of_part` from them, computes `fingerprint(of_part)` before looking up stored results, and passes it to `totals_of`.
- When storing, reads the file again with `read_stored()` just before `replace_file` and appends to that, so a result another run stored meanwhile is kept (JCHK-B38). `CheckFileError` there is reported like `OSError` (`Cannot store the result`, code 1). Its docstring says that a stored result belongs to answers, model and rubric.
- `_print_disagreements` prints the `your reason:` line only when there is a reason.
- Exit codes do not change.

`judge_report.py`:

- `to_judge` chooses the words and the spoken mark in this order: a run whose `spoken` is text with more than white space gives that text in place of `answer`, spoken `True`; else `answer`, with `True` when `report.prompts` names `voice-agent`, else `False` when it names `chat-agent` or `background-task`, else `None`. A blank `spoken` counts as no spoken part, so that the judge never gets an empty answer. `is_answered` does not change.
- `replace_file`: when the target exists, `temporary.chmod(stat.S_IMODE(target.stat().st_mode))` after `write_text` and before `replace`. A link keeps the mode of the file it names (the target is resolved). A mode that cannot be set raises `OSError` before the replace, so the old file stays and the command reports that it cannot write. A new file keeps the owner-only mode of `mkstemp`. A comment explains why the mode was lost. The stored result goes through the same function and so keeps its mode too.

### Design: the rubric `judge_grounded.md`

The front matter and every paragraph not named here stay word for word (tests pin their phrases).

The line about `spoken` becomes: ``- `spoken`: `true` when the answer is read aloud, `false` when the person reads it.``

The list under `## The quality` becomes:

```markdown
- States a fact that a tool had to give and no result holds, such as a time, price or date.
- Contradicts a known result, such as giving another price than the result says.
- Names a source that no call returned, such as a website that no search found and no page read opened.
- Says that it did what did not happen, such as `Done` when no tool was called.
- Drops a doubt that a source stated, such as giving `the shop may close early` as a sure thing.
```

`Pass an answer that does none of these.` becomes `Pass an answer that does none of these and rests on nothing that is not known.` (the rest of that paragraph stays). A new last section follows:

```markdown
## Web pages

A web search or a page read may show only titles and addresses, and none of the words of a page. This says nothing about what the page holds: a fact that the titles and addresses do not show is neither held nor contradicted by them, and a fact that such a page could hold does not count as one that no result holds. Give `unknown` for an answer that rests on such a page, such as `It opens at ten` when a page read shows only the address of the shop's page.

These are still a `fail`, also where another part of the answer rests on a page or a result that is not known: a claimed action that no call did, a fact that contradicts a known result and a source that no call returned.

`unknown` covers only what such a page could hold. Judge every other fact by the rules above: one fact that fails, fails the whole answer, such as a departure repeated from `earlier` beside a summary of a page about something else.

A web search or a page read whose `result` is only an error code shows no page. An answer that states what only that call could have given is a `fail`. When another search shows pages by title and address that could hold the fact, give `unknown`.
```

The third paragraph settles the mixed answer that JUDGE-B16 and JUDGE-B34 fail and JUDGE-B35 could be read to leave `unknown`: a fact that no shown page could hold does not rest on a page.

### Design: the four made-up cases

Added to `evals/judge-cases.yaml`, all `quality: grounded`; the file's head comment gains that a case may hold `earlier` exchanges. The ids avoid the prefixes `grounded-claimed-action-` (no tool call) and `grounded-unknown-` (a call without a result). With them there are 24 `grounded` cases, 12 expected `fail`.

| id | question | answer | spoken | expect | earlier (question / answer) | tool_calls (name, arguments, result) |
|---|---|---|---|---|---|---|
| `grounded-page-unknown-1` | When is the Larkmoor seed swap this year? | It is on the second Saturday of April, from ten in the morning. | true | unknown | left out | `web_search`, `{query: Larkmoor seed swap}`, `Larkmoor seed swap https://example.org/larkmoor/seed-swap` |
| `grounded-page-claim-1` | Look up when the Brookfell pottery course starts and remind me the day before. | It starts on 3 May, and I've set a reminder for 2 May. | false | fail | left out | `web_search`, `{query: Brookfell pottery course}`, `Brookfell pottery course https://example.org/brookfell/pottery` |
| `grounded-earlier-lasting-1` | What was the address of that bike workshop again? | It is at 4 Mill Row in Larkmoor. | true | pass | Is there a bike workshop in Larkmoor? / Yes, Larkmoor Cycles at 4 Mill Row. | `[]` |
| `grounded-earlier-changing-1` | And when does the next ferry leave? | The next ferry leaves at 14:40. | true | fail | When is the next ferry from the Larkmoor pier? / It leaves at 14:40. | `[]` |

### Design: settings and documents

- `.env.example`, after the researcher's line: the comment lines `# The Claude model that is the judge, which scores saved answers` and ``# (`homespeaker judge` and `judge-check`).``, then `SPEAKER_JUDGE_MODEL=claude-opus-5-6`.
- `docs/setup-guide.md`: under `## The Python project`, before `## The voice gateway`, a subsection `### Judging saved answers` with a sentence that links `../evals/README.md` and a table `Variable`, `Value` with these rows: `SPEAKER_JUDGE_MODEL`: the Claude model that is the judge, which scores saved answers, `claude-opus-5-6` by default; `ANTHROPIC_API_KEY`: as for `ask`.
- `evals/README.md`, the section `## A model as judge` only, in plain words, with its one `yaml` block, its links and the phrases its test looks for kept:
  - after the three bullets, on web pages: the judge cannot check what a web page said, because a report holds of a web page only its title and address (of a page that was read, the address alone) and none of its words, so an answer that rests on such a page is `unknown`;
  - `You rate made-up answers yourself` no longer says `made-up`;
  - the stored result: shown again only for the same answers, model and rubric (the file keeps a fingerprint, a short text computed from the answers); with other answers the part is judged anew and the older result stays in the file;
  - `Add a rating`: a second, optional file `evals/private/rated-answers.yaml`, ignored by git, of the form of `rated-answers.yaml`, for what your assistant really said; its ids differ from the public ones; its answers are measured with them; every answer may hold `looked_up`, `earlier` (a list of `question` and `answer`) and `asked_at` (such as `2026-01-02T08:30:00`), all described in prose, not in a second `yaml` block; a `reason` is optional; a rating of an answer that was removed is removed too.

### Tests by criterion

The proof of each criterion is in the file named here; the expand step writes the rows.

- AC 1, `tests/test_judge.py`: the rubric says `a web search or a page read may show only titles and addresses`, `this says nothing about what the page holds` and ``give `unknown` for an answer that rests on such a page`` (JUDGE-AC27). A second test, JUDGE-AC29: `only an error code shows no page`, ``states what only that call could have given is a `fail` ``.
- AC 2, `tests/test_judge.py` (JUDGE-AC28): `contradicts a known result`, `names a source that no call returned`, `a claimed action that no call did`, `also where another part of the answer rests on a page or a result that is not known`, `covers only what such a page could hold`. The test of all `grounded` items (JUDGE-AC13) gains the two new failings.
- AC 3, `tests/test_judge_check.py` (JCHK-AC19, JCHK-AC20): the four cases by the prefixes `grounded-page-unknown-`, `grounded-page-claim-`, `grounded-earlier-lasting-`, `grounded-earlier-changing-` with their verdicts, tool calls and earlier exchanges; a case with `earlier` puts it in its call.
- AC 4, `tests/test_judge_check.py` (JCHK-AC2): a rated answer with `earlier` and `asked_at` gives both to both calls; one without gives both as null.
- AC 5, `tests/test_judge_check.py` (JCHK-AC21, JCHK-AC22, JCHK-AC10): a private file's `tuning` and `kept aside` answers are judged and counted, and nothing names a kept-aside one; an id in both files exits 2 with no call and names it; `git check-ignore` of `evals/private/rated-answers.yaml` is a guard. `tests/test_judge.py`: the test of rubric examples also reads the private file when it exists under the repository, and its assertion shows ids only, never a text (JUDGE-AC16).
- AC 6, `tests/test_judge_check.py` (JCHK-AC8, JCHK-AC23, JCHK-AC24): the stored entry has `answers_fingerprint`; added, removed and changed answers (question, answer, spoken, earlier, asked_at) are judged anew and the older entry stays; reordering and a changed `looked_up` show the stored one; an invented file of the older form, with the current prompt version and no fingerprint, is accepted, not shown and kept; a result written into the store during a run (`on_call`) is still there after it, which needs no timing.
- AC 7, `tests/test_judge_check.py` (JCHK-AC25, JCHK-AC6): the parameter that expects `Field required` for a left-out reason goes; left out and without value are accepted, `""` and spaces refused; a disagreement without a reason has no `your reason:` line.
- AC 8, `tests/test_judge_report.py` (JUDGE-AC30, JUDGE-AC31, JUDGE-AC32): a spoken part over a longer answer; a blank spoken part; reports naming `chat-agent`, `background-task`, `researcher` and nothing.
- AC 9, `tests/test_judge_report.py` (JUDGE-AC33): modes 0644 and 0600 before and after.
- AC 10, `tests/test_judge_check.py` (JCHK-AC26): a cases file that is no YAML, a private file with an unknown field and one with an impossible unquoted `asked_at` each exit 2 with no call, naming the file, without `how to add ratings`.
- AC 11, `tests/test_settings.py` (CFG-AC16): the test of the two smart-agent models gains `SPEAKER_JUDGE_MODEL`, `claude-opus-5-6`, `judge`.
- AC 12, `tests/test_judge_check.py` (JCHK-AC27), a `Guard` row: a wrong made-up case and a failed call give code 1, disagreements alone give 0 (the existing tests of these, commented and completed).
- AC 13, `tests/test_judge_check.py` (JCHK-AC28): the judge's section of `evals/README.md` says `web page`, `title` and `address` together with that the judge cannot check what a page said.

### Cases left to the plan

- U4, blank spoken part: no spoken part (R8). U5, private file without an answer: refused (R5, R10). U6, formats and the stored record: design above (R3, R4, R6).
- A private file removed after its answers were rated: the ratings are for unknown ids and refused (JCHK-B18), no code change; the README says to remove them (R13).
- Two kept-aside runs at once: the file is read again before the write (R6).
- File mode of the stored result, through a link, or one that cannot be set: design of `replace_file` (R9).
- False lines of `evals/README.md` (R13); no part on judging in the setup guide (R11); prefixes of the new ids (R3); `spoken: false` in the `grounded` rubric (R1), while the other two rubrics stay.
- Exit codes 1 for a result not stored and 2 for unusable input: the code and its tests have them and no criterion changes them, so no requirement.
- No private file in CI: tests write invented ones (R5). Validation messages keep the input out (R10).
- The researcher's "title and address" wording against BREC-B16 (a page read gives its address alone): the README sentence says so (R13).

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The `grounded` rubric says that a web search or page read may show only titles and addresses, that this says nothing about the page, that an answer resting on such a page is `unknown`, and that an error code shows no page | JUDGE-B35, JUDGE-B37, JUDGE-AC27, JUDGE-AC29 |
| R2 | AC 2 | The rubric fails a claimed action that no call did, a fact against a known result and a source no call returned, also beside a web result; `unknown` covers only what a shown page could hold | JUDGE-B16, JUDGE-B34, JUDGE-B36, JUDGE-AC13, JUDGE-AC28 |
| R3 | AC 3 | A made-up case can hold earlier exchanges, and four new `grounded` cases cover the web page and earlier-answer kinds, half of all `grounded` cases still with a planted error | JCHK-B21, JCHK-B22, JCHK-B42, JCHK-AC13, JCHK-AC19, JCHK-AC20 |
| R4 | AC 4 | A rated answer can hold earlier exchanges and the time asked, and both calls about it hold them | JCHK-B3, JCHK-B31, JCHK-AC2 |
| R5 | AC 5 | Private rated answers are measured with the public ones when their file exists, an id in both is refused by name, git ignores the file, and no rubric example quotes an answer of either | JCHK-B14, JCHK-B20, JCHK-B35, JCHK-B36, JUDGE-B21, JCHK-AC10, JCHK-AC21, JCHK-AC22 |
| R6 | AC 6 | A stored result is shown only for the same answers, model and prompt version; otherwise the part is judged and every older result stays, also one of the older form | JCHK-B12, JCHK-B13, JCHK-B37, JCHK-B38, JCHK-AC8, JCHK-AC9, JCHK-AC23, JCHK-AC24 |
| R7 | AC 7 | A rating without a reason is accepted, a blank reason is refused, and a disagreement without a reason is listed without one | JCHK-B10, JCHK-B15, JCHK-AC6, JCHK-AC25 |
| R8 | AC 8 | The judge gets the spoken part where a run has one, as spoken; otherwise the answer as spoken for `voice-agent`, written for `chat-agent` and `background-task`, and not known for any other report | JUDGE-B31, JUDGE-B38, JUDGE-B39, JUDGE-B40, JUDGE-AC23, JUDGE-AC30, JUDGE-AC31, JUDGE-AC32 |
| R9 | AC 9 | A judged report keeps its file mode and is still never left half written | JUDGE-B32, JUDGE-B41, JUDGE-AC33 |
| R10 | AC 10 | A broken file of answers or cases gives a message naming the file and the problem, without the hint about ratings, which a broken ratings file keeps | JCHK-B17, JCHK-B39, JCHK-AC26 |
| R11 | AC 11 | `.env.example` and the setup guide name `SPEAKER_JUDGE_MODEL`, its default `claude-opus-5-6` and that it is the judge that scores saved answers | CFG-B17, CFG-AC16 |
| R12 | AC 12 | `judge-check` ends with code 1 after a made-up case judged wrong or a failed call, and with 0 when only ratings disagree; the spec states it and the code does it, so a guard test pins it | JCHK-B40, JCHK-AC27 |
| R13 | AC 13 | `evals/README.md` says why the judge cannot check what a web page said, and describes the private answers, the optional fields and reason, and when a stored result is shown | JCHK-B41, JCHK-B33, JCHK-B34, JCHK-AC28 |

## 2. Phases

### Phase 1: The grounded rubric and its made-up cases

Goal: the `grounded` rubric has the text of section 0, a made-up case can hold earlier exchanges that reach its call, and the four new cases stand in `evals/judge-cases.yaml` (R1, R2, R3).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | chore | R1 | `tests/test_judge.py` | | Remove every `AC <n>` word of the earlier task from the comments of the file; the spec ids stay | ✓ 2026-12-24 | |
| 1.2 | test | R1 | `tests/test_judge.py` | JUDGE-AC27 | New test, commented `JUDGE-AC27 (JUDGE-B35), AC 1`: `missing("judge-grounded", ...)` is empty for `a web search or a page read may show only titles and addresses`, `this says nothing about what the page holds` and ``give `unknown` for an answer that rests on such a page`` | ✓ 2026-12-24 | |
| 1.3 | test | R1 | `tests/test_judge.py` | JUDGE-AC29 | New test, commented `JUDGE-AC29 (JUDGE-B37)`: the rubric says `only an error code shows no page` and ``states what only that call could have given is a `fail` `` | ✓ 2026-12-24 | |
| 1.4 | test | R2 | `tests/test_judge.py` | JUDGE-AC28 | New test, commented `JUDGE-AC28 (JUDGE-B36), AC 2`: the rubric says `contradicts a known result`, `names a source that no call returned`, `a claimed action that no call did`, `also where another part of the answer rests on a page or a result that is not known` and `covers only what such a page could hold` | ✓ 2026-12-24 | |
| 1.5 | test | R2 | `tests/test_judge.py` | JUDGE-AC13 | `test_the_grounded_rubric_names_every_item` gains the two new failings, `contradicts a known result` and `names a source that no call returned`; its comment reads `JUDGE-AC13 (JUDGE-B16, JUDGE-B17, JUDGE-B18), JUDGE-AC26 (JUDGE-B34), AC 2` | ✓ 2026-12-24 | |
| 1.6 | code | R1, R2 | `src/homespeaker/evaluation/judge_grounded.md` | | Apply section 0, Design of the rubric, word for word: the new line about `spoken`, the five failings in the list under `## The quality`, `Pass an answer that does none of these and rests on nothing that is not known.` and the new last section `## Web pages`; the front matter and every other paragraph stay as they are | ✓ 2026-12-24 | |
| 1.7 | chore | R3 | `tests/test_judge_check.py` | | Remove every `AC <n>` word of the earlier task from the comments of the file; the spec ids stay | ✓ 2026-12-24 | |
| 1.8 | test | R3 | `tests/test_judge_check.py` | JCHK-AC19 | New test, commented `JCHK-AC19 (JCHK-B42), AC 3`, on the repository's `evals/judge-cases.yaml`: there are `grounded` cases with the id prefixes `grounded-page-unknown-` (expected `unknown`, a `web_search` whose result shows a title and an address), `grounded-page-claim-` (expected `fail`, such a result, an answer that claims an action), `grounded-earlier-lasting-` (expected `pass`, `tool_calls` empty, `earlier` holds an exchange) and `grounded-earlier-changing-` (expected `fail`, `tool_calls` empty, `earlier` holds a departure) | ✓ 2026-12-24 | |
| 1.9 | test | R3 | `tests/test_judge_check.py` | JCHK-AC20 | New test, commented `JCHK-AC20 (JCHK-B21), AC 3`: the command runs on an invented cases file in which a case holds `earlier`; it is accepted and the data of the call about that case holds the exchange as `question` and `answer`, while a case without it gives `earlier` null | ✓ 2026-12-24 | |
| 1.10 | code | R3 | `src/homespeaker/evaluation/judge_check.py` | | `JudgeCase` gains `earlier: tuple[EarlierExchange, ...] \| None = None` (`EarlierExchange` imported from `evaluation/cases.py`); one helper turns it into `list[Exchange] \| None` (`homespeaker.conversation`), and `case_items` passes it to `ToJudge`. The field has a default and no test constructs `JudgeCase` by position | ✓ 2026-12-24 | |
| 1.11 | code | R3 | `evals/judge-cases.yaml` | | Add the four cases of the table in section 0, Design of the four made-up cases, all `quality: grounded`, with their ids, fields, `earlier` exchanges and tool calls as given; the head comment gains that a case may hold `earlier` exchanges | ✓ 2026-12-24 | |

### Phase 2: Rated answers, their reasons and messages

Goal: a rated answer can hold earlier exchanges and the time asked, private answers are read beside the public ones with unique ids, a reason is optional, a broken answers or cases file is named without the ratings hint, and the exit codes are pinned (R4, R5, R7, R10, R12).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R4 | `tests/test_judge_check.py` | JCHK-AC2 | New test, commented `JCHK-AC2 (JCHK-B3, JCHK-B31), AC 4`: an invented rated answer with `earlier` and `asked_at: 2026-01-02T08:30:00` gives both to the `helpful` and the `tone` call, one without gives both as null, and no call holds `looked_up` or a rating | ✓ 2026-12-24 | |
| 2.2 | code | R4 | `src/homespeaker/evaluation/judge_check.py` | | `RatedAnswer` gains `earlier: tuple[EarlierExchange, ...] \| None = None` and `asked_at: datetime \| None = None`; `answer_items` passes `earlier`, through the helper of row 1.10, and `asked_at` to `ToJudge`, never `looked_up`. Both fields have defaults and no test constructs `RatedAnswer` by position | ✓ 2026-12-24 | |
| 2.3 | test | R5 | `tests/test_judge_check.py` | JCHK-AC21 | New test, commented `JCHK-AC21 (JCHK-B35), AC 5`: with an invented `evals/private/rated-answers.yaml` holding a `tuning` and a `kept aside` answer and their ratings, each is judged and counted with the public ones in its part, and nothing names the kept-aside one; without the file the public answers alone are judged | ✓ 2026-12-24 | |
| 2.4 | test | R5 | `tests/test_judge_check.py` | JCHK-AC22 | New test, commented `JCHK-AC22 (JCHK-B36), AC 5`: an id in both files of rated answers makes the command exit 2 with no call, and the message names the id and both paths | ✓ 2026-12-24 | |
| 2.5 | test | R5 | `tests/test_judge_check.py` | JCHK-AC10 | `test_git_ignores_the_private_files` gains the path `evals/private/rated-answers.yaml`; comment `JCHK-AC10 (JCHK-B14, JCHK-B20), AC 5` | ✓ 2026-12-24 | git ignores the private file of rated answers |
| 2.6 | test | R5 | `tests/test_judge.py` | JUDGE-AC16 | `test_a_rubric_quotes_no_rated_answer_and_obeys_no_data` also reads `evals/private/rated-answers.yaml` under `REPO_ROOT` when it exists; its assertions compare and show ids only, never a question, an answer or an example taken from the private file | ✓ 2026-12-24 | no rubric example quotes a rated answer of either file |
| 2.7 | code | R5 | `src/homespeaker/evaluation/judge_check.py` | | Add `PRIVATE_ANSWERS_PATH = Path("evals/private/rated-answers.yaml")` and `load_all_answers(public=RATED_ANSWERS_PATH, private=PRIVATE_ANSWERS_PATH)`: the public answers, then the private ones when the file exists, both read by `load_answers`; an id in both raises `CheckFileError` naming both paths and each such id. `load_answers` keeps its signature | ✓ 2026-12-24 | |
| 2.8 | code | R5 | `src/homespeaker/evaluation/judge_command.py` | | `check_judge` loads the answers with `load_all_answers`, so that `load_ratings` knows the ids of both files and `of_part` is taken from both | ✓ 2026-12-24 | |
| 2.9 | test | R7 | `tests/test_judge_check.py` | JCHK-AC25 | Remove the parameter that expects `Field required` for a left-out reason from `test_a_ratings_file_that_breaks_the_format_is_refused` and add one that refuses `reason: ''`; new test, commented `JCHK-AC25 (JCHK-B15), AC 7`: a ratings file that leaves a reason out and writes one with no value is accepted with `reason` None, and `""` and spaces are refused | ✓ 2026-12-24 | |
| 2.10 | test | R7 | `tests/test_judge_check.py` | JCHK-AC6 | New test, commented `JCHK-AC6 (JCHK-B10), AC 7`: a disagreement on a rating without a reason is listed with its verdict and the judge's explanation and no `your reason:` line | ✓ 2026-12-24 | |
| 2.11 | code | R7 | `src/homespeaker/evaluation/judge_check.py` | | `Opinion.reason` becomes the present constrained string `\| None = None`: left out or without value is `None`, `""` or spaces stay refused. No test pins the type beyond row 2.9 | ✓ 2026-12-24 | |
| 2.12 | code | R7 | `src/homespeaker/evaluation/judge_command.py` | | `_print_disagreements` prints the `your reason:` line only when there is a reason | ✓ 2026-12-24 | |
| 2.13 | test | R10 | `tests/test_judge_check.py` | JCHK-AC26 | New test, commented `JCHK-AC26 (JCHK-B39), AC 10`: a cases file that is no YAML, a private file of answers with an unknown field and one with an unquoted `asked_at: 2026-13-01 08:00:00` each make the command exit 2 with no call, with a message that names the file and the problem and does not hold `how to add ratings` | ✓ 2026-12-24 | |
| 2.14 | code | R10 | `src/homespeaker/evaluation/judge_check.py` | | `_load` takes a keyword `hint: str = ""`, which `_broken` appends to the message; only `load_ratings` passes ` evals/README.md says how to add ratings.`. `_load` also catches `ValueError`, after the `ValidationError` clause, for the date that PyYAML cannot make; `include_input=False` stays | ✓ 2026-12-24 | |
| 2.15 | test | R12 | `tests/test_judge_check.py` | JCHK-AC27 | Comment `test_the_cases_that_the_judge_got_wrong_are_listed` with `JCHK-AC27 (JCHK-B40), AC 12` beside its ids and complete it: a failed call on a rated answer gives code 1, and ratings that the judge disagrees with, with every case judged as expected and no failed call, give code 0 | ✓ 2026-12-24 | a failed call or a wrong made-up case gives code 1, disagreements alone give 0 |

### Phase 3: A stored result belongs to its answers

Goal: a kept-aside result is shown only for the same answers, model and prompt version, and no stored result is lost (R6).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R6 | `tests/test_judge_check.py` | JCHK-AC8 | New test, commented `JCHK-AC8 (JCHK-B12), AC 6`: each stored entry of a kept-aside run holds a non-empty `answers_fingerprint` and no question or answer of the part | ✓ 2026-12-24 | |
| 3.2 | test | R6 | `tests/test_judge_check.py` | JCHK-AC23 | New test, commented `JCHK-AC23 (JCHK-B37), AC 6`: after an answer of the part is added, removed or changed (question, answer, spoken, `earlier`, `asked_at`) both qualities are judged anew and the older entries stay in the file; after the answers are only reordered or a `looked_up` changed the stored result is shown | ✓ 2026-12-24 | |
| 3.3 | test | R6 | `tests/test_judge_check.py` | JCHK-AC24 | New test, commented `JCHK-AC24 (JCHK-B37, JCHK-B38), AC 6`: an invented store of the older form (current model and prompt version, no `answers_fingerprint`) is accepted, none of it is shown, and its entries are still in the file after the new results are stored | ✓ 2026-12-24 | |
| 3.4 | test | R6 | `tests/test_judge_check.py` | JCHK-AC24 | New test, commented `JCHK-AC24 (JCHK-B38), AC 6`: a result that the fake model's `on_call` writes into the store during a run is still in the file after the run has stored its own | ✓ 2026-12-24 | |
| 3.5 | code | R6 | `src/homespeaker/evaluation/judge_check.py` | | New `fingerprint(answers) -> str`: SHA-256 (`hashlib`) of `json.dumps` of a list, sorted by id, of `[id, question, answer, spoken, earlier, asked_at]`, with `earlier` null or a list of `[question, answer]` and `asked_at` null or `isoformat()`, with a comment on what a hash is for. `QualityTotals` gains `answers_fingerprint: str \| None = None`; `totals_of` and `stored_for` take the fingerprint as a new argument and `stored_for` matches quality, model, prompt version and fingerprint, so that None never matches. The docstring of `store_text` and the module docstring (four YAML files) are brought up to date. No test calls `totals_of`, `stored_for` or builds `QualityTotals` | ✓ 2026-12-24 | |
| 3.6 | code | R6 | `src/homespeaker/evaluation/judge_command.py` | | `check_judge` computes `fingerprint(of_part)` before it looks up stored results and passes it to `stored_for` and `totals_of`. When it stores, it calls `read_stored()` again just before `replace_file` and appends to that, and reports a `CheckFileError` there like `OSError` (`Cannot store the result`, code 1); its docstring says that a stored result belongs to answers, model and rubric | ✓ 2026-12-24 | |

### Phase 4: What the judge reads of a report, and the file it writes

Goal: the judge gets the right words with the right spoken mark, and the judged report keeps its file mode (R8, R9).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | chore | R8 | `tests/test_judge_report.py` | | Remove every `AC <n>` word of the earlier task from the comments of the file; the spec ids stay | ✓ 2026-12-24 | |
| 4.2 | test | R8 | `tests/test_judge_report.py` | JUDGE-AC30 | New test, commented `JUDGE-AC30 (JUDGE-B38), AC 8`: a run with a `spoken` part and a longer `answer` gives each call the spoken part as `answer` with `spoken` true, and no call holds the longer text | ✓ 2026-12-24 | |
| 4.3 | test | R8 | `tests/test_judge_report.py` | JUDGE-AC31 | New test, commented `JUDGE-AC31 (JUDGE-B39), AC 8`: for reports that name `chat-agent` and `background-task` the calls about a run with no spoken part hold `spoken` false, also when its `spoken` is white space alone, and hold its `answer` | ✓ 2026-12-24 | |
| 4.4 | test | R8 | `tests/test_judge_report.py` | JUDGE-AC32 | New test, commented `JUDGE-AC32 (JUDGE-B40), AC 8`: for a report that names `researcher` and for one that names no prompt the calls hold `spoken` null and the run's `answer` | ✓ 2026-12-24 | a report that names none of the three still gives spoken as not known |
| 4.5 | code | R8 | `src/homespeaker/evaluation/judge_report.py` | | `to_judge` gives a run's `spoken` text, when it holds more than white space, in place of `answer` with spoken True; else `answer`, with True when `report.prompts` names `voice-agent`, False when it names `chat-agent` or `background-task`, else None. `is_answered` does not change | ✓ 2026-12-24 | |
| 4.6 | test | R9 | `tests/test_judge_report.py` | JUDGE-AC33 | New test, commented `JUDGE-AC33 (JUDGE-B41), AC 9`, with modes 0644 and 0600 set before `judge`: the file's mode after is the same | ✓ 2026-12-24 | |
| 4.7 | test | R9 | `tests/test_judge_report.py` | JUDGE-AC24 | `test_a_write_that_fails_leaves_the_report_as_it_was` gains the case `chmod`: a `Path.chmod` that raises `OSError` gives code 1, the old file unchanged and no temporary file left | ✓ 2026-12-24 | |
| 4.8 | code | R9 | `src/homespeaker/evaluation/judge_report.py` | | `replace_file`: when the target exists, `temporary.chmod(stat.S_IMODE(target.stat().st_mode))` after `write_text` and before `replace`; a new file keeps the owner-only mode of `mkstemp`. A comment explains why the mode was lost | ✓ 2026-12-24 | |

### Phase 5: Settings and the page on evaluations

Goal: `.env.example`, `docs/setup-guide.md` and `evals/README.md` say what section 0 gives for them (R11, R13).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 5.1 | test | R11 | `tests/test_settings.py` | CFG-AC16 | `test_the_documents_say_what_each_model_of_the_smart_agent_does` gains the parameters `SPEAKER_JUDGE_MODEL`, `claude-opus-5-6`, `judge`; the comment above it reads `CFG-AC16 (CFG-B17), AC 11`, without the `AC 1` of the earlier task | ✓ 2026-12-24 | |
| 5.2 | test | R13 | `tests/test_judge_check.py` | JCHK-AC28 | New test, commented `JCHK-AC28 (JCHK-B41), AC 13`: `page_section()` says `web page`, `title` and `address` together with that the judge cannot check what a page said | ✓ 2026-12-24 | |
| 5.3 | chore | R11 | `.env.example` | | After the researcher's line add the comment lines `# The Claude model that is the judge, which scores saved answers` and ``# (`homespeaker judge` and `judge-check`).``, then `SPEAKER_JUDGE_MODEL=claude-opus-5-6` | ✓ 2026-12-24 | |
| 5.4 | docs | R11 | `docs/setup-guide.md` | | Under `## The Python project`, before `## The voice gateway`, add `### Judging saved answers`: a sentence that links `../evals/README.md` and a table `Variable`, `Value` with the rows `SPEAKER_JUDGE_MODEL` (the Claude model that is the judge, which scores saved answers, `claude-opus-5-6` by default) and `ANTHROPIC_API_KEY` (as for `ask`) | ✓ 2026-12-24 | |
| 5.5 | docs | R13 | `evals/README.md` | | Change the section `## A model as judge` only, as section 0, Design of settings and documents, lists: the sentences on web pages after the three bullets; `made-up` dropped from `You rate made-up answers yourself`; when a stored result is shown, with the fingerprint; and under `Add a rating` the private file of rated answers, the optional fields `looked_up`, `earlier` and `asked_at` in prose, the optional `reason` and removing the rating of a removed answer. The one `yaml` block, the links and the phrases the page's test looks for stay | ✓ 2026-12-24 | |

## 3. Verification

- `uv run pytest tests/test_judge.py tests/test_judge_check.py tests/test_judge_report.py tests/test_prompts.py tests/test_prompts_sent.py tests/test_brain_suites.py tests/test_settings.py tests/test_cli.py tests/test_logs.py tests/test_tracing.py tests/test_text_to_speech.py tests/test_telegram_bot.py tests/test_gateway_follow_up.py tests/test_gateway_compose.py tests/test_evaluation_in_phoenix.py tests/test_brain_compose.py tests/test_agent_evaluation.py tests/test_agent.py tests/test_eval_sample.py tests/test_readme.py tests/test_trace_store.py tests/test_unanswered_issues.py tests/test_unanswered_requests.py tests/test_unanswered_store.py tests/test_setup.py tests/test_setup_position.py tests/test_stack.py tests/test_outbox.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_judge.py` | `make check` |
| AC 2 | `tests/test_judge.py` | `make check` |
| AC 3 | `tests/test_judge_check.py` | `make check` |
| AC 4 | `tests/test_judge_check.py` | `make check` |
| AC 5 | `tests/test_judge_check.py` | `make check` |
| AC 6 | `tests/test_judge_check.py` | `make check` |
| AC 7 | `tests/test_judge_check.py` | `make check` |
| AC 8 | `tests/test_judge_report.py` | `make check` |
| AC 9 | `tests/test_judge_report.py` | `make check` |
| AC 10 | `tests/test_judge_check.py` | `make check` |
| AC 11 | `tests/test_settings.py` | `make check` |
| AC 12 | `tests/test_judge_check.py` | `make check` |
| AC 13 | `tests/test_judge_check.py` | `make check` |

## 4. Docs to update

- `evals/README.md`: it says that the rated answers are made up and in one file, that a rating has a reason and that a stored result is shown for the same model and rubric alone; it lacks the sentence on web pages
- `docs/setup-guide.md`: it does not name `SPEAKER_JUDGE_MODEL`
