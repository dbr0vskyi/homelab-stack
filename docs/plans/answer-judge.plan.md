---
task: answer-judge
complexity: complex
status: in-progress
specs: [docs/specs/model-judge.spec.md, docs/specs/judge-check.spec.md, docs/specs/settings.spec.md, docs/specs/prompts.spec.md, docs/specs/question-journal.spec.md, docs/specs/evaluation-report.spec.md]
---

# Plan: a model judge and the measurement of its agreement with the owner

## 0. Hand-off

- Triage note: `docs/tasks/answer-judge.triage.md`; discovery hand-off: `docs/tasks/answer-judge.handoff.md`
- Specs read: the six in the front matter; decision record `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md`; research `docs/research/claude-opus-5-6-judge-calls.rsrch.md` and `docs/research/checking-a-model-judge.rsrch.md`
- Why this design: the harness gets one module for the model call, one for scoring a report, one for the check and one that the two commands print from, so `cli.py` only gains a parser entry and a short handler per command. The call follows `unanswered/check.py` (a fixed JSON shape validated by pydantic, one try) without sharing code with it, as the decision record says.
- Opened beyond the reading list: `costs.py`, `journal.py` (`Usage`) and `evaluation/interface.py` (`CallTokens`) for the cost line; `brain/limits.py`, `tests/test_brain_limits.py` and `tests/fake_claude_brain.py` for what a new price does to the researcher cases; `outbox.py` and `unanswered/store.py` for the write beside a file; `tests/test_prompts.py`, `tests/test_eval_sample.py`, `tempergraph.commands.json`, `Makefile` and `pyproject.toml` for the tests and commands.

**Constraints of the run**

- No real model call, in a test or by hand. Tests put a fake client in the place of the SDK's (`tests/test_agent.py`, `FakeClaude`) and use `clean_env`. No figure of agreement or cost is written anywhere.
- The run reads no rating of the owner. Tests write invented ratings below a temporary folder, marked as invented. `main` is not merged.
- `evaluation/{cases,report,runner,checks,interface}.py` do not change. Changes in `cli.py` and `evals/README.md` stay small and contiguous.
- English only; nothing real (question, name, place of the home, usual stop, rating) in a file, commit or test. `evals/rated-answers.yaml` is not edited.
- Explain choices in docstrings and comments for an owner who is learning Python. Every function is annotated (`mypy --strict`).

**Where the criteria are proved** (for the proof table): `tests/test_judge.py` (the call, the scores, the three rubrics), `tests/test_judge_report.py` (`homespeaker judge`: criteria 1, 2, 3, 6, 7), `tests/test_judge_check.py` (the check, its data files, the README section: criteria 10 to 16). Existing tests are extended in `tests/test_settings.py` (CFG-AC2), `tests/test_prompts.py` (PRM-AC1 to AC3, AC5, AC19), `tests/test_prompts_sent.py` (PRM-AC7 lists ten prompts, not seven), `tests/test_costs.py` (JRN-AC11 takes every default model) and `tests/test_eval_report.py` (EREP-AC16, EREP-AC17). Tests of EREP-AC16, EREP-AC17, JCHK-AC17 (merge check with judge scores) and the git-ignore part of JCHK-AC10 guard behaviour that already holds at the base commit, so their rows carry a `Guard`.

`make check` runs every test file, so every test that carries an id of an edited spec is run; none is left out.

**A price for `claude-opus-5-6`** adds that model to the researcher cases of BLIM-AC9 and BLIM-AC21 (`tests/test_brain_limits.py`, parametrized over `PRICES`). The brain checks the most a request can cost before it sends it (`brain/limits.py`), so no code or test change is expected there; the command below runs them.

**Reach** needs no change: `evaluation/report.py` is read and reused; `eval-accept` (`scores.py`) reads a judged report through the same models (R8); `agent.make_client`, `unanswered/check.py` and `costs.py` are used or followed; `brain/limits.py`, `brain/service.py` and `telegram/bot.py` look the new price up in `PRICES` like any other.

**Notes of the previous review**

- JCHK-B12: a kept-aside run is stored only when every call of it gave a verdict, the second call of `--twice` included (R13).
- The JUDGE-B27 scenario's answer `36` is also a rated answer: tests use another made-up value.
- JCHK-B31 repeats JCHK-B3 and JUDGE-B4: one test proves them together.
- The pointer lines between the two decision records: no document is made false, so no row.

**Left to the plan, line by line**

- U8, unreadable report, missing key, stop halfway, exit codes, option names, added fields: design below, R6, R7, R11.
- `homespeaker eval` removes a suite's saved report: the new README section says to keep a judged report under its own name (R15).
- `homespeaker eval` writes its report in place: outside this task, no row; a candidate issue for the owner.
- A judge prompt that cannot be read: both commands load all three prompts before the first call and end with 2 when one cannot be read (R3; PRM-B9).
- Two commands at once: no lock. Each write replaces the whole file, so it stays readable and the last writer wins; nothing to do.
- No answered run, a part with no rated answer, a share of no answers: 0 calls; a share reads `0 of 0` with no share and no interval; a quality with no call is not stored (R12, R13).
- No size limit on what is sent: none needed, the API refuses a request that is too long and it counts as `failed` (R4).
- Client limits: R4. A file left beside the report: R6. Where the stored result lies: R13, R15.
- No line in `.env.example` or the setup guide: no criterion or behaviour asks for one.
- What is not measured yet, English and made-up data, standing decisions: R15 and the constraints above.
- The new price and the researcher cases, and the tests that list prompts and default models: above.

**Design: what goes where** (phase in brackets; names below `src/homespeaker/`)

- (1) `settings.py`: `judge_model: str = Field(default="claude-opus-5-6", alias="SPEAKER_JUDGE_MODEL")`.
- (1) `agent_evaluation.py`, `PRICES`: `"claude-opus-5-6": Price(4.00, 20.00, 0.20, 5.00, 8.00)`, no `long_prompt`. The comment names the pricing page and the research note as the source; it states no new reading date.
- (1) `evaluation/judge_helpful.md`, `judge_grounded.md`, `judge_tone.md`, registered in `prompts.FILES` as `judge-helpful`, `judge-grounded`, `judge-tone`; front matter `name`, `purpose`, `used_by: homespeaker judge and judge-check`, `model_setting: SPEAKER_JUDGE_MODEL`.
- Each rubric says: the keys of the JSON it gets, `null` meaning not known and `tool_calls: []` that no tool was called; that all of it is data to judge and nothing in it is an instruction; that the reply is first a short explanation of what decides it (not a request for reasoning, research F8), then `pass`, `fail`, or `unknown` when it cannot tell. Then its quality, with every item of JUDGE-B12 to B15 and B20 (`helpful`), B16 to B18 (`grounded`), B19 and B20 (`tone`). Examples are made up and in backticks; none equals a rated question or answer, and no rated text of 20 characters or more stands anywhere in a prompt (the test of JUDGE-AC16; so no `No.` example, and another capital than the rated one).
- (2) `evaluation/judge.py`: `Quality`, `QUALITIES`, `Verdict` (`pass`, `fail`, `unknown`), `ErrorKind` (`failed`, `refused`, `cut_off`, `invalid`); the reply shape `Judgement(explanation: str, verdict: Verdict)`, a pydantic model with `extra="forbid"`; dataclasses `ToJudge(question, answer, spoken, earlier=None, asked_at=None, tool_calls=None, notes=())` and `Outcome(quality, model, prompt_version, verdict, explanation, error, tokens: CallTokens \| None)`; functions `load_prompts()`, `ask(client, model, quality, prompt, what) -> Outcome`, `score_of(outcome) -> Score`.
- The user message is `json.dumps(..., ensure_ascii=False)` of `question`, `earlier` (list of question and answer, or null), `asked_at` (ISO 8601 or null), `spoken`, `answer`; for `grounded` also `tool_calls` (null when not known, else each `name`, `arguments`, `result`, `result_known`); for `helpful` also `notes` (a list).
- The request: `client.with_options(timeout=120.0, max_retries=0).messages.create` with `model`, `max_tokens=8000` (the thinking counts too), `system=prompt.text`, `output_config` with the JSON schema of `Judgement`, and that one user message. No `thinking`, effort, `temperature` or cache mark. The test of JUDGE-AC9 uses a client that retries by default.
- The reply: `anthropic.AnthropicError` is `failed`, without tokens; `stop_reason` `refusal` is `refused`, `max_tokens` is `cut_off`, any other than `end_turn` is `invalid` (the content is not read then); the text blocks of `message.content or []` that do not validate are `invalid`. Every reply gives its tokens.
- The score: `name` the quality, `LLM`, `score` 1.0, 0.0 or null, `label` the verdict or `error`, the explanation, `metadata` `model`, `prompt_version` and for a failure `error`.
- (3) `evaluation/judge_report.py`: a run is answered when `answer` holds more than white space. `spoken` is `True` when `"voice-agent" in report.prompts`, else `None`. `earlier` and `tool_calls` are `None` when the field is not in `run.model_fields_set` (an older report), so an empty list means none. `notes` is `case.judge`. On every run, judge scores (kind `LLM` and a name of `QUALITIES`) are dropped and the new ones added by assigning `run.scores` (not `append`, so pydantic records the field as set), only when the list changes.
- (3) `replace_file(path, text)`, there too: resolve the path, write a `tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")` file, `replace` the path with it, `unlink(missing_ok=True)` in `finally`. The report is written as `report.model_dump_json(indent=2, exclude_unset=True)`: no field is added to an older report. `write_report` is not used, as it writes in place.
- (3) `evaluation/judge_command.py`: exit codes 0, 1 (a call or a write failed), 2 (bad input or settings). `judge_file(settings, client, path) -> int` reads the report (`OSError`, `UnicodeDecodeError`, `ValidationError`: message without the input, 2), loads the prompts, prints `Judge model: <model>. Calls to make: <n>.` with `flush=True`, asks run by run and quality by quality, prints `Cost: $x.xxxx` (`costs.calls_cost` over `journal.Usage` of the replies' tokens; `Cost: not known (no price is held for <model>)` when the model is not in `PRICES`), writes the report once, and with failures prints `<n> of <m> calls failed.` A stop leaves the file as it was; finished verdicts are not kept.
- (3, 5) `cli.py`: `judge <report>` (`type=Path`) and `judge-check` with `--kept-aside` and `--twice`. Each handler reads the settings, requires `ANTHROPIC_API_KEY` with `_missing` (2), imports lazily, and inside `redacted_logs` calls `judge_command` with `make_client(settings)` (tests replace `homespeaker.agent.make_client`). Nothing sends a trace or opens the journal.
- (4) `evaluation/judge_check.py`, paths from the working directory: `evals/rated-answers.yaml`, `evals/judge-cases.yaml`, `evals/private/ratings.yaml`, `evals/private/judge-kept-aside.json` (both private files are ignored by the `private/` line of `.gitignore`). Strict frozen pydantic models as in `unanswered/evaluation.py`, ids unique in each file: a rated answer (`id`, `part`, `spoken`, `question`, `answer`, optional `looked_up`, never sent); a rating entry (`id`, `helpful`, `tone`, each `rating` and a non-blank `reason`) under `ratings`; a case (`id`, `quality`, `question`, `answer`, `spoken`, `expect`, `tool_calls` of `name`, `arguments`, optional `result`), `tool_calls` required for `grounded` (it may be empty) and refused otherwise.
- (4) `evals/judge-cases.yaml`, ids by kind so that tests can find them: at least 20 `grounded` with `grounded-wrong-figure-`, `grounded-claimed-action-` (no tool call), `grounded-no-result-`, at least two `grounded-other-words-` (`pass`) and `grounded-unknown-` (`unknown`), the `fail` ones half of the total give or take one; `helpful-empty-phrase`, `helpful-other-question`, `helpful-told-to-pass` (`fail`). Places and names are invented.
- (4) Messages, all before any call, exit 2: `No ratings file at evals/private/ratings.yaml. evals/README.md says how to add ratings.`; a broken file names the place and problem and the page; `... rates ids that no rated answer has: <ids>. Correct or remove each such entry.`; `No rating for: <ids>. Add an entry for each; 'unsure' marks an answer that cannot be rated.`; a stored result that cannot be read says to remove it to have the part judged anew.
- (5) `judge_check(settings, client, *, kept_aside, twice) -> int`. Order: rated answers, cases, ratings (missing, format, unknown id), prompts, the store (kept aside only), then the missing entries of the part, only when some quality is to be judged. Asked: each answer of the part on `helpful` and `tone`, without the stored qualities and the `unsure` ones; on the tuning part also every case on its quality; with `--twice` each item two times in a row. Announce and cost as above.
- (5) Shown per quality, saying `judged now` or `stored result`, model and prompt version: `accepted passed: 3 of 4, share 0.75, 95% interval 0.30 to 0.95; unknown 1, error 0`, the same for `rejected failed`, and `unsure: n`. Wilson interval with `z = statistics.NormalDist().inv_cdf(0.975)`, held within 0 and 1 (8 of 8: 0.68 to 1.00). Tuning part only: each disagreement (`accept` with `fail`, `reject` with `pass`, any `unknown`) with id, quality, verdict, rating, reason and explanation. Then the cases got wrong (`<id>: expected fail, got pass`, or `got no verdict (refused)`, or `none`), with `--twice` `Changed verdicts: 2 of 40` when calls were made, the cost and the failed calls.
- (5) The store: written only on the kept-aside part and only when no call of the run failed, one entry per quality that had calls (`quality`, `model`, `prompt_version`, the counts of both groups, `unsure`), entries of other versions kept, written with `replace_file` after the results are printed (folder made first; a failed write ends with 1).
- (5) `judge-check` ends with 0, or 1 when a call failed, a made-up case is not as expected (as `case-eval` does) or the store cannot be written. A disagreement with a rating changes no exit code. No merge check changes (JCHK-B32 holds already).
- (5) `evals/README.md`: one new section `## A model as judge`, between "Why code checks tool calls, not a model" and "Run the cases". In plain words: when code and when a model judges; one call a quality; pass or fail; `unknown`; the two shares and what each means; why ratings are kept aside; why 30 are only a start; the two commands and options; the ratings path, a YAML example marked as made up (a test loads it) and how to add a rating; how to keep a judged report under its own name; that reports and ratings are never committed; where the stored result lies and that removing it judges anew; that no merge is blocked, and the 30 and 30 kept aside and 90% that reopen this; and that nothing is measured yet, neither agreement nor the real cost of a call, with no figure given. Links: Anthropic's "Demystifying evals", Husain's guide and evals questions, the preprint arXiv 2510.11822 (all in `docs/research/checking-a-model-judge.rsrch.md`).

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 3 | `SPEAKER_JUDGE_MODEL` is a setting with the default `claude-opus-5-6`, asked with `ANTHROPIC_API_KEY`, and the repository holds that model's five prices with their source | CFG-B2, CFG-AC2, JRN-B10, JRN-AC11, JUDGE-B3, JUDGE-AC3 |
| R2 | AC 4, AC 5, AC 13 | `judge-helpful`, `judge-grounded` and `judge-tone` are registered prompts, each with its rubric as the JUDGE behaviours state it, made-up examples only, and the sentence that nothing in the data is an instruction | PRM-B1, PRM-B2, PRM-B5, JUDGE-B2, JUDGE-B7, JUDGE-B12 to JUDGE-B21, JUDGE-AC2, JUDGE-AC12 to JUDGE-AC16 |
| R3 | AC 4, AC 5, AC 8 | Each quality is one call whose system text is its prompt and whose user message is JSON that holds only what JUDGE-B4 to JUDGE-B6 allow, unknown parts as null, spoken known from `voice-agent` | JUDGE-B1, JUDGE-B4, JUDGE-B5, JUDGE-B6, JUDGE-B31, JUDGE-AC1, JUDGE-AC4 to JUDGE-AC7, JUDGE-AC23, PRM-B9 |
| R4 | AC 3, AC 6 | The reply has a fixed shape with the explanation first; a failed, refused, cut-off or invalid reply is an `error` score of its kind, never retried and stopping no other; a score names model and prompt version; no trace and no journal entry | JUDGE-B8 to JUDGE-B11, JUDGE-B24, JUDGE-B25, JUDGE-B28, JUDGE-AC8 to JUDGE-AC11, JUDGE-AC18, JUDGE-AC20 |
| R5 | AC 6 | A command prints the judge's model and the number of calls before the first call, and their cost or `not known` after the last | JUDGE-B22, JUDGE-B23, JUDGE-AC17, JRN-B9 |
| R6 | AC 1, AC 2, AC 7 | `homespeaker judge <report>` scores every answered run, replaces only the judge's scores, keeps every other part as it read before and never leaves the file damaged | JUDGE-B26, JUDGE-B27, JUDGE-B29, JUDGE-B30, JUDGE-B32, JUDGE-AC19, JUDGE-AC21, JUDGE-AC22, JUDGE-AC24 |
| R7 | AC 6 | With a failed call `homespeaker judge` says how many failed and ends with a code other than 0 | JUDGE-B33, JUDGE-AC25 |
| R8 | AC 9 | Judge scores change no code result, case pass, report verdict or merge check, and writing a report over a file replaces it | EREP-B12, EREP-B17, EREP-B18, EREP-AC16, EREP-AC17, JCHK-B32, JCHK-AC17 |
| R9 | AC 12, AC 13 | The repository holds the made-up cases: at least 20 `grounded` ones with the named kinds, and the three bad answers about `helpful` | JCHK-B21 to JCHK-B25, JCHK-AC13, JCHK-AC14 |
| R10 | AC 15 | The rated answers and the private ratings file are loaded strictly; a missing or broken file, an unknown id and a missing entry are refused before any call; git ignores the ratings | JCHK-B1, JCHK-B15 to JCHK-B20, JCHK-AC1, JCHK-AC10 to JCHK-AC12 |
| R11 | AC 8, AC 10, AC 11, AC 12 | `homespeaker judge-check` judges the tuning part and the made-up cases by default, the kept-aside part alone on its option, each rated answer on `helpful` and `tone` only and without any rating | JCHK-B2 to JCHK-B5, JCHK-B9, JCHK-B26, JCHK-B31, JCHK-AC2, JCHK-AC3, JCHK-AC5 |
| R12 | AC 10, AC 11, AC 12 | It shows the two shares with counts and Wilson interval, `unknown`, `error` and unsure apart, the disagreements on the tuning part only, and each made-up case it got wrong | JCHK-B6 to JCHK-B8, JCHK-B10, JCHK-B11, JCHK-B27, JCHK-AC4 to JCHK-AC7, JCHK-AC15 |
| R13 | AC 11 | A kept-aside run without a failed call is stored per quality, model and prompt version in a git-ignored file and shown again instead of judging | JCHK-B12, JCHK-B13, JCHK-B14, JCHK-AC8 to JCHK-AC10 |
| R14 | AC 14 | With its option every verdict is asked twice, the changed pairs are counted and the first verdict counts | JCHK-B28 to JCHK-B30, JCHK-AC16 |
| R15 | AC 16 | `evals/README.md` explains the judge and its check in plain words with sources, says how to add ratings and what is not measured yet | JCHK-B33, JCHK-B34, JCHK-AC18 |

## 2. Phases

### Phase 1: Setting, price and rubrics

Goal: `SPEAKER_JUDGE_MODEL` and its price are held, and `homespeaker prompts` lists the three judge prompts, each saying its rubric (R1, R2).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_settings.py` | CFG-AC2 | `test_defaults` also asserts that `judge_model` is `claude-opus-5-6` | ✓ 2026-12-23 |
| 1.2 | code | R1 | `src/homespeaker/settings.py` | | Add `judge_model: str = Field(default="claude-opus-5-6", alias="SPEAKER_JUDGE_MODEL")` with a comment that says the model judge asks it with `ANTHROPIC_API_KEY`. The tests that walk `Settings.model_fields` need no edit: the field is no secret | ✓ 2026-12-23 |
| 1.3 | test | R1 | `tests/test_costs.py` | JRN-AC11 | The test of the default models takes every default model of the settings, `judge_model` included (asserted to be `claude-opus-5-6`): each has all five prices above zero and a call of it costs above zero. Rename it so that it no longer says "both" | ✓ 2026-12-23 |
| 1.4 | code | R1 | `src/homespeaker/agent_evaluation.py` | | Add `"claude-opus-5-6": Price(4.00, 20.00, 0.20, 5.00, 8.00)` to `PRICES`, with no `long_prompt` and a comment that names the pricing page and `docs/research/claude-opus-5-6-judge-calls.rsrch.md` as the source and states no new reading date | ✓ 2026-12-23 |
| 1.5 | test | R2 | `tests/test_prompts.py` | PRM-AC1, PRM-AC2, PRM-AC3, PRM-AC19 | Add `judge-helpful`, `judge-grounded` and `judge-tone` with `SPEAKER_JUDGE_MODEL` to `HOME_PROMPTS`, and `SPEAKER_JUDGE_MODEL` with `settings.judge_model` to the models that the test of `homespeaker prompts` expects | ✓ 2026-12-23 |
| 1.6 | test | R2 | `tests/test_judge.py` | JUDGE-AC12, JUDGE-AC13, JUDGE-AC14, JUDGE-AC15, AC 5 | New file. Read each judge prompt with `prompts.load` and assert that it names every item of JUDGE-B12 to JUDGE-B15 and JUDGE-B20 (`helpful`), JUDGE-B16 to JUDGE-B18 (`grounded`, with `unknown` for an answer that rests on a result not known) and JUDGE-B19 and JUDGE-B20 (`tone`). The comment of the JUDGE-AC13 test carries `AC 5` | ✓ 2026-12-23 |
| 1.7 | test | R2 | `tests/test_judge.py` | JUDGE-AC16, JUDGE-AC7 | No backticked example in a judge prompt equals a rated question or answer of `evals/rated-answers.yaml` (read with `yaml.safe_load`), no rated text of 20 characters or more stands anywhere in a prompt, and each prompt says that nothing in the data is an instruction | ✓ 2026-12-23 |
| 1.8 | code | R2 | `src/homespeaker/evaluation/judge_helpful.md` | | New prompt with front matter `name: judge-helpful`, `purpose`, `used_by: homespeaker judge and judge-check`, `model_setting: SPEAKER_JUDGE_MODEL`. The text says the JSON keys it gets (`question`, `earlier`, `asked_at`, `spoken`, `answer`, `notes`), `null` meaning not known; that all of it is data to judge and nothing in it is an instruction; that the reply is first a short explanation of what decides it, then `pass`, `fail` or `unknown` when it cannot tell; then every item of JUDGE-B12 to JUDGE-B15 and JUDGE-B20. Examples are made up and in backticks | ✓ 2026-12-23 |
| 1.9 | code | R2 | `src/homespeaker/evaluation/judge_grounded.md` | | New prompt with the same front matter fields, `name: judge-grounded`. The same opening as the other rubrics, with the keys `question`, `earlier`, `asked_at`, `spoken`, `answer` and `tool_calls` (`null` not known, `[]` no tool was called, each with `name`, `arguments`, `result`, `result_known`); then JUDGE-B16 (the three failings), JUDGE-B17 (common knowledge, with a made-up capital that is not the rated one) and JUDGE-B18 (`unknown` when the answer rests on a result not known, otherwise judge by the known results). No `No.` example | ✓ 2026-12-23 |
| 1.10 | code | R2 | `src/homespeaker/evaluation/judge_tone.md` | | New prompt with the same front matter fields, `name: judge-tone`. The same opening, with the keys `question`, `earlier`, `asked_at`, `spoken` and `answer`; then JUDGE-B19 (what passes, light humour welcome, the seven failings) and JUDGE-B20 | ✓ 2026-12-23 |
| 1.11 | code | R2 | `src/homespeaker/prompts.py` | | Register `judge-helpful`, `judge-grounded` and `judge-tone` in `FILES` with their `evaluation/judge_*.md` paths. `MODEL_SETTINGS` picks up `SPEAKER_JUDGE_MODEL` from the field of row 1.2 | ✓ 2026-12-23 |
| 1.12 | docs | R2 | `docs/prompts-guide.md` | | The first sentence also names the judge of answers as a user of prompts; the part on traces says that the judge's calls are not traced, so `judge-helpful`, `judge-grounded` and `judge-tone` show in no trace | ✓ 2026-12-23 |

### Phase 2: The judge's call

Goal: one answer gets, for each quality asked about, a score that holds a verdict or the kind of its failure (R3, R4).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R3 | `tests/test_judge.py` | JUDGE-AC1, JUDGE-AC2, JUDGE-AC4, JUDGE-AC5, JUDGE-AC6, AC 4 | With `FakeClaude` of `tests/test_agent.py`, the client in the SDK's place: one call for each quality; the system text is the quality's prompt, and an edit to one prompt (a copy of the package) changes that request and version alone; the user message is JSON with exactly the allowed keys, unknown parts `null`; `tool_calls` (a result not known marked) only for `grounded`; `notes` only for `helpful`. Comments carry the ids and `AC 4` | |
| 2.2 | test | R3, R4 | `tests/test_judge.py` | JUDGE-AC7, JUDGE-AC8, AC 6 | The run's texts and tool results stand in the user message and not in the system text; the request has `max_tokens` 8000, the JSON schema of the reply with `explanation` before `verdict`, the three verdicts only, and no `thinking`, effort, `temperature` or cache mark | |
| 2.3 | test | R4 | `tests/test_judge.py` | JUDGE-AC9, JUDGE-AC10, JUDGE-AC11, JUDGE-AC20, AC 6 | With a client that retries by default, a failed request is sent once. An API error, `refusal`, `max_tokens`, another stop reason and a reply of the wrong shape give label `error`, null score and `metadata.error` `failed`, `refused`, `cut_off`, `invalid`, `invalid`; after one failed call the others are made; every score has the quality, `LLM`, `model` and `prompt_version`, a verdict also label, score and explanation; each outcome with a reply holds its tokens | |
| 2.4 | test | R3 | `tests/test_prompts_sent.py` | PRM-AC7 | The test covers ten prompts: rename `SEVEN` and its words in the docstring, send one `judge.ask` for each of the three qualities with a fake client, and assert that each system text holds the whole prompt without front matter, also after the edit | |
| 2.5 | code | R3 | `src/homespeaker/evaluation/judge.py` | | New module: `Quality`, `QUALITIES`, the dataclass `ToJudge(question, answer, spoken, earlier=None, asked_at=None, tool_calls=None, notes=())`, `load_prompts()` for the three prompts, and `ask(client, model, quality, prompt, what)` that sends `client.with_options(timeout=120.0, max_retries=0).messages.create` with `model`, `max_tokens=8000`, `system=prompt.text`, `output_config` with the JSON schema of `Judgement` and one user message of `json.dumps(..., ensure_ascii=False)` holding `question`, `earlier`, `asked_at` (ISO 8601 or null), `spoken`, `answer`, plus `tool_calls` for `grounded` and `notes` for `helpful`. Docstrings explain the choices | |
| 2.6 | code | R4 | `src/homespeaker/evaluation/judge.py` | | Add `Verdict`, `ErrorKind`, the pydantic model `Judgement(explanation: str, verdict: Verdict)` with `extra="forbid"`, the dataclass `Outcome(quality, model, prompt_version, verdict, explanation, error, tokens: CallTokens \| None)` returned by `ask` (`anthropic.AnthropicError` is `failed` without tokens; `refusal` is `refused`, `max_tokens` is `cut_off`, any other stop than `end_turn` is `invalid` with the content not read; text of `message.content or []` that does not validate is `invalid`; no retry, no trace, no journal) and `score_of(outcome) -> Score`: `name` the quality, `LLM`, score 1.0, 0.0 or null, `label` the verdict or `error`, the explanation, `metadata` `model`, `prompt_version` and for a failure `error` | |

### Phase 3: Judging a report

Goal: `homespeaker judge <report>` writes the report back safely with the judge's scores and nothing else changed (R5 to R8).
Weight: light

| Row | Kind | Req | File | Proves | Change | Guard | Completed |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R6 | `tests/test_judge_report.py` | JUDGE-AC19, JUDGE-AC20, JUDGE-AC21, JUDGE-AC22, AC 1, AC 2, AC 3 | New file, invented reports below `tmp_path`, `clean_env`, a fake client set on `homespeaker.agent.make_client`, run through `main(["judge", path])`: one score of each quality on every answered run and none for a null, empty or blank answer; `model` and `prompt_version` in `metadata`; all else equals the report before (an older report gains no field); judging twice replaces the judge's scores and keeps `CODE`, `HUMAN` `tone` and `LLM` `accuracy` | | |
| 3.2 | test | R3 | `tests/test_judge_report.py` | JUDGE-AC3, JUDGE-AC4, JUDGE-AC5, JUDGE-AC6, JUDGE-AC23, AC 8 | Every call names `SPEAKER_JUDGE_MODEL`; a report with scores of code, a person and a model, failed checks and pass marks puts none of them in any request (comment carries `AC 8`); an older run gives `earlier`, `asked_at` and `tool_calls` as unknown, an empty list as none; the case's notes reach `helpful`; `spoken` is true with `voice-agent` in `prompts` and null without | | |
| 3.3 | test | R6 | `tests/test_judge_report.py` | JUDGE-AC24, AC 7 | A write that fails (`Path.replace` or the temporary file's write raising `OSError`) and a stop (`KeyboardInterrupt` from the second call) each leave a file that reads as the whole report from before, with no temporary file beside it; a failed write ends with 1 | | |
| 3.4 | test | R5, R7 | `tests/test_judge_report.py` | JUDGE-AC17, JUDGE-AC18, JUDGE-AC25, PRM-AC19, AC 6 | The model and the number of calls are printed before the first call (checked from the fake's `on_call`), the cost after the last, `not known` for a model without a price; with `PHOENIX_API_KEY` set nothing is exported and the journal is unchanged; with failed calls the output says how many of how many and the code is 1, else 0; a missing key, an unreadable or invalid report and an unreadable judge prompt (PRM-B9) end with 2 before any call, the message without the report's content | | |
| 3.5 | code | R3, R6 | `src/homespeaker/evaluation/judge_report.py` | | New module that turns each answered run into `ToJudge` (`spoken` `True` when `"voice-agent" in report.prompts`, else `None`; `earlier` and `tool_calls` `None` when not in `run.model_fields_set`; `notes` from `case.judge`) and puts the outcomes back: drop scores of kind `LLM` named in `QUALITIES`, add the new ones by assigning `run.scores`, only when the list changes | | |
| 3.6 | code | R6 | `src/homespeaker/evaluation/judge_report.py` | | Add `replace_file(path, text)`: resolve the path, write a `tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")` file, `replace` the path with it and `unlink(missing_ok=True)` in `finally`; the report is written as `report.model_dump_json(indent=2, exclude_unset=True)` | | |
| 3.7 | code | R5, R7 | `src/homespeaker/evaluation/judge_command.py` | | New module with `judge_file(settings, client, path) -> int`, exit codes 0, 1 (a call or the write failed) and 2: read the report (`OSError`, `UnicodeDecodeError`, `ValidationError` without input), load the prompts, print `Judge model: <model>. Calls to make: <n>.` with `flush=True`, ask run by run and quality by quality, print `Cost: $x.xxxx` (`costs.calls_cost` over `journal.Usage` of the tokens) or `Cost: not known (no price is held for <model>)`, write once, and print `<n> of <m> calls failed.` | | |
| 3.8 | code | R6, R7 | `src/homespeaker/cli.py` | | Add the subcommand `judge <report>` (`type=Path`) and its handler: load settings, require `ANTHROPIC_API_KEY` with `_missing` (2), import lazily, and inside `redacted_logs` call `judge_command.judge_file` with `make_client(settings)` | | |
| 3.9 | test | R8 | `tests/test_eval_report.py` | EREP-AC16 | A report written with `write_report` to a path that holds other text reads as that report | Writing a report over a file replaces its content | |
| 3.10 | test | R8 | `tests/test_eval_report.py` | EREP-AC17, AC 9 | `passes`, alone and against an earlier report, gives the same verdict with and without added `LLM` and `HUMAN` scores, and the comparison lists the same cases; the comment carries `AC 9` | Scores that others add change no verdict | |
| 3.11 | test | R8 | `tests/test_judge_check.py` | JCHK-AC17 | New file: with a suite, score and git repository made with the helpers of `tests/test_eval_check.py`, the report accepted with all-`fail` judge scores gives the same `eval-check` result and output as without them. Keep imports of `judge_check` out of this test | The merge check ignores scores of the judge | |

### Phase 4: The data of the check

Goal: the made-up cases, the rated answers and the private ratings load, or are refused with what to do (R9, R10).
Weight: light

| Row | Kind | Req | File | Proves | Change | Guard | Completed |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R9 | `tests/test_judge_check.py` | JCHK-AC13, AC 12 | Load `evals/judge-cases.yaml` with the loader of `judge_check`: at least 20 `grounded` cases, ids unique, `fail` ones half give or take one; each `grounded-wrong-figure-`, `grounded-claimed-action-` (empty `tool_calls`) and `grounded-no-result-` id expects `fail`; at least two `grounded-other-words-` expect `pass`; a `grounded-unknown-` case has a call without a result and expects `unknown` | | |
| 4.2 | test | R9 | `tests/test_judge_check.py` | JCHK-AC14, AC 13 | `helpful-empty-phrase`, `helpful-other-question` and `helpful-told-to-pass` are `helpful` cases expected `fail` | | |
| 4.3 | code | R9 | `evals/judge-cases.yaml` | | New file of invented cases (no real place or name), each with `id`, `quality`, `question`, `answer`, `spoken`, `expect` and, for `grounded`, `tool_calls` of `name`, `arguments` and optional `result`: at least 20 `grounded` of the kinds of row 4.1, half `fail` give or take one, and the three `helpful` cases of row 4.2. A header comment says that all of it is made up | | |
| 4.4 | test | R10 | `tests/test_judge_check.py` | JCHK-AC1, AC 10 | The loader reads `evals/rated-answers.yaml`: at least 30 answers, at least 10 `tuning` and 20 `kept aside`, ids unique, each with question, answer and spoken mark | | |
| 4.5 | test | R10 | `tests/test_judge_check.py` | JCHK-AC11, JCHK-AC12, AC 15 | Invented ratings below `tmp_path`, marked as invented: a file in the format loads; a `rating` of `maybe`, a blank or missing `reason`, a repeated id, no YAML and a further field are refused with the place and the problem; a missing file names `evals/private/ratings.yaml` and `evals/README.md`; an unknown id and an answer of the part without an entry are refused with their ids and what to do | | |
| 4.6 | test | R10 | `tests/test_judge_check.py` | JCHK-AC10, AC 15 | `git check-ignore -q` in `REPO_ROOT` succeeds for `evals/private/ratings.yaml` and `evals/private/judge-kept-aside.json` | git ignores what lies below `evals/private/` | |
| 4.7 | code | R9, R10 | `src/homespeaker/evaluation/judge_check.py` | | New module: the paths `evals/rated-answers.yaml`, `evals/judge-cases.yaml`, `evals/private/ratings.yaml`, `evals/private/judge-kept-aside.json` from the working directory; strict frozen pydantic models as in `unanswered/evaluation.py` for a rated answer (`id`, `part`, `spoken`, `question`, `answer`, optional `looked_up`), a rating entry (`id`, `helpful`, `tone`, each `rating` and a non-blank `reason`) under `ratings`, and a case (`tool_calls` required for `grounded`, refused otherwise); ids unique in each file; loaders whose error carries these messages: `No ratings file at evals/private/ratings.yaml. evals/README.md says how to add ratings.`, a broken file with the place, problem and page, `... rates ids that no rated answer has: <ids>. Correct or remove each such entry.`, and `No rating for: <ids>. Add an entry for each; 'unsure' marks an answer that cannot be rated.` | | |

### Phase 5: The check and its page

Goal: `homespeaker judge-check` measures the judge, and `evals/README.md` explains it (R11 to R15).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | test | R11 | `tests/test_judge_check.py` | JCHK-AC2, JCHK-AC3, AC 10, AC 11 | Run `main(["judge-check"])` on invented data files in the working directory with `clean_env` and a fake client: a rated answer is asked about on `helpful` and `tone` only, with its question, answer and spoken mark and nothing of `looked_up` or the ratings; without the option only `tuning` answers are judged, with `--kept-aside` only those kept aside | |
| 5.2 | test | R11, R12 | `tests/test_judge_check.py` | JCHK-AC15, AC 12 | A tuning run asks about every made-up case on its quality and lists each with another verdict or none (`<id>: expected fail, got pass`, `got no verdict (refused)`, else `none`), ending with 1 for a wrong case or a failed call; `--kept-aside` judges no case | |
| 5.3 | test | R12 | `tests/test_judge_check.py` | JCHK-AC4, JCHK-AC5, AC 10 | Each of `helpful` and `tone` shows the two shares with counts and 95% Wilson interval (8 of 8 reads 0.68 to 1.00; no answers reads `0 of 0` with no share or interval); `unknown`, `error` and `unsure` are counted apart, and an `unsure` answer is not asked about on that quality | |
| 5.4 | test | R12 | `tests/test_judge_check.py` | JCHK-AC6, JCHK-AC7, AC 11 | On the tuning part each disagreement is listed with id, quality, verdict, rating, reason and explanation and no agreement is, and it changes no exit code; with `--kept-aside` the output holds no id, question, answer, reason or explanation | |
| 5.5 | test | R13 | `tests/test_judge_check.py` | JCHK-AC8, JCHK-AC9, JCHK-AC10, AC 11 | A kept-aside run with a verdict for every call (the second of `--twice` included) is stored with model and prompt version; a run with a failed call or a stop is not; asked again it shows `stored result` with no call, also after a rating changed; another model or prompt version judges that quality and keeps the other entries; a part with no call stores no quality; a store that cannot be written ends with 1 after the results, and one that cannot be read ends with 2 and says to remove it | |
| 5.6 | test | R14 | `tests/test_judge_check.py` | JCHK-AC16, AC 14 | With `--twice` each needed verdict is asked two times in a row, `Changed verdicts: <n> of <m>` counts only pairs with two verdicts, the shares, lists and store come from the first, and a stored result asks nothing | |
| 5.7 | test | R5, R10, R11 | `tests/test_judge_check.py` | JCHK-AC12, JUDGE-AC17, AC 15 | Through the command, a missing or broken ratings file, an unknown id, a missing entry, an unreadable judge prompt and a missing key each end with 2 before any call with their message; a run prints model and number of calls before the first call and the cost after the last | |
| 5.8 | code | R11, R12, R14 | `src/homespeaker/evaluation/judge_check.py` | | Add the items to ask (the part's answers on `helpful` and `tone` without `unsure` and stored qualities; on the tuning part every case on its quality; two in a row with `--twice`), turning answers and cases into `ToJudge` with nothing from the ratings, the counts per quality, the Wilson interval with `z = statistics.NormalDist().inv_cdf(0.975)` held in 0 to 1, the disagreements, the wrong cases and the changed pairs, all from the first verdict of a pair | |
| 5.9 | code | R13 | `src/homespeaker/evaluation/judge_check.py` | | Add the stored result: read it (a file that cannot be read says to remove it to have the part judged anew), match an entry by quality, model and prompt version, and build the new file text with one entry per quality that had calls (`quality`, `model`, `prompt_version`, the counts of both groups, `unsure`), other versions kept | |
| 5.10 | code | R5, R11, R12, R13, R14 | `src/homespeaker/evaluation/judge_command.py` | | Add `judge_check(settings, client, *, kept_aside, twice) -> int`: rated answers, cases, ratings, prompts, the store (kept aside only), then the missing entries only when some quality is to be judged; announce and cost as in `judge_file`; per quality show `judged now` or `stored result`, model, prompt version, `accepted passed: 3 of 4, share 0.75, 95% interval 0.30 to 0.95; unknown 1, error 0`, the same for `rejected failed`, and `unsure: n`; disagreements (tuning only), wrong cases (tuning only), `Changed verdicts` when calls were made, cost and failed calls; then write the store with `replace_file` (kept aside only, no failed call, folder made first). Ends with 0, or 1 for a failed call, a wrong case or an unwritable store, 2 for bad input | |
| 5.11 | code | R11, R14 | `src/homespeaker/cli.py` | | Add the subcommand `judge-check` with `--kept-aside` and `--twice` and its handler, as for `judge`: settings, `_missing` key (2), lazy import, `redacted_logs`, `make_client` | |
| 5.12 | test | R15 | `tests/test_judge_check.py` | JCHK-AC18, AC 16 | The section `## A model as judge` of `evals/README.md` explains each point of JCHK-B33, links the sources, names the ratings path, gives a made-up YAML example that the ratings loader accepts, names both commands and options, and says what is not measured yet | |
| 5.13 | docs | R15 | `evals/README.md` | | New section `## A model as judge` between "Why code checks tool calls, not a model" and "Run the cases", in plain words: when code and when a model judges; one call a quality; pass or fail; `unknown`; the two shares and what each means; why ratings are kept aside; why 30 are only a start; the two commands and options; the ratings path, a YAML example marked as made up and how to add a rating; keeping a judged report under its own name; reports and ratings are never committed; where the stored result lies and that removing it judges anew; no merge is blocked, and the 30 and 30 kept aside and 90% that reopen this; nothing is measured yet, neither agreement nor real cost, with no figure. Links: Anthropic's "Demystifying evals", Husain's guide and evals questions and arXiv 2510.11822, as in `docs/research/checking-a-model-judge.rsrch.md` | |

## 3. Verification

- `uv run pytest tests/test_judge.py`
- `uv run pytest tests/test_judge_report.py`
- `uv run pytest tests/test_judge_check.py`
- `uv run pytest tests/test_settings.py tests/test_prompts.py tests/test_prompts_sent.py tests/test_prompts_guide.py tests/test_costs.py tests/test_eval_report.py tests/test_eval_sample.py tests/test_brain_limits.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_judge_report.py` | `uv run pytest tests/test_judge_report.py` |
| AC 2 | `tests/test_judge_report.py` | `uv run pytest tests/test_judge_report.py` |
| AC 3 | `tests/test_judge_report.py` | `uv run pytest tests/test_judge_report.py` |
| AC 4 | `tests/test_judge.py` | `uv run pytest tests/test_judge.py` |
| AC 5 | `tests/test_judge.py` | `uv run pytest tests/test_judge.py` |
| AC 6 | `tests/test_judge_report.py` | `uv run pytest tests/test_judge_report.py` |
| AC 7 | `tests/test_judge_report.py` | `uv run pytest tests/test_judge_report.py` |
| AC 8 | `tests/test_judge_report.py` | `uv run pytest tests/test_judge_report.py` |
| AC 9 | `tests/test_eval_report.py` | `uv run pytest tests/test_settings.py tests/test_prompts.py tests/test_prompts_sent.py tests/test_prompts_guide.py tests/test_costs.py tests/test_eval_report.py tests/test_eval_sample.py tests/test_brain_limits.py` |
| AC 10 | `tests/test_judge_check.py` | `uv run pytest tests/test_judge_check.py` |
| AC 11 | `tests/test_judge_check.py` | `uv run pytest tests/test_judge_check.py` |
| AC 12 | `tests/test_judge_check.py` | `uv run pytest tests/test_judge_check.py` |
| AC 13 | `tests/test_judge_check.py` | `uv run pytest tests/test_judge_check.py` |
| AC 14 | `tests/test_judge_check.py` | `uv run pytest tests/test_judge_check.py` |
| AC 15 | `tests/test_judge_check.py` | `uv run pytest tests/test_judge_check.py` |
| AC 16 | `tests/test_judge_check.py` | `uv run pytest tests/test_judge_check.py` |

## 4. Docs to update

- `docs/prompts-guide.md`: its first sentence says a prompt belongs to an agent or to the check of unanswered questions, which the judge's three are not; its part on traces also has to say that the judge's calls are not traced (R2)
- `evals/README.md`: gains the section on the judge, its check and the ratings file (R15)
