---
task: unanswered-questions
complexity: complex
status: completed
specs: [docs/specs/question-cases.spec.md, docs/specs/case-store.spec.md, docs/specs/ability-issues.spec.md, docs/specs/case-check-evaluation.spec.md, docs/specs/question-journal.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/settings.spec.md, docs/specs/telegram-bot.spec.md, docs/specs/text-agent.spec.md, docs/specs/overview.spec.md]
---

# Plan: notice unanswered questions and turn them into issues

## 0. Hand-off

- Triage note: `docs/tasks/unanswered-questions.triage.md`
- Discovery hand-off: `docs/tasks/unanswered-questions.handoff.md`
- Specs read: the ten in the front matter (of `text-agent`, `telegram-bot`, `voice-turn` and `voice-gateway` the behaviours the hand-off and this change touch), and `docs/research/github-issues-api.rsrch.md`
- Why this design: a new package `src/homespeaker/unanswered/` owns noting, checking, storing and the issues, so `turn.py` and `bot.py` only say what happened to a question. One file per case lets the gateway, the bot and the command share the data folder without a lock. Everything uses the standard library and the dependencies already there.
- Extra files opened, beyond the reading list:
  - `tests/conftest.py`, `tests/fake_device.py`, `tests/test_journal.py`, `tests/test_telegram_watch.py`, `tests/test_gateway_privacy.py`, `tests/test_gateway_command.py`, `tests/test_outbox.py`, `tests/test_readme.py`: which existing tests the change would disturb
  - `src/homespeaker/conversation.py`, `outbox.py`, `agent_evaluation.py`, `logs.py`: the exchange type, the atomic file write, the prices and the logging
  - `pyproject.toml`, `uv.lock`, `Makefile`, `tempergraph.commands.json`, `config/gateway/Dockerfile`, `README.md`: commands, the SDK's version (2.24.0), the containers' user
- The installed `anthropic` package could not be read from this step. The code step confirms the name of the structured-output parameter in the installed SDK.

**Design: the package `src/homespeaker/unanswered/`** (every function annotated; word fields are `repr=False`)

- `__init__.py`: a docstring, and re-exports of `WayIn`, `Question`, `Notes`, `note_late_result`.
- `cases.py`:
  - `StrEnum`s `WayIn` (`speaker`, `Telegram`, the journal's sources), `Cause` (the eight of CASE-B11) and `Ability` (the fourteen of CASE-B12); `CHECK_CAUSES` is the three a check may give.
  - `STAGES`: `recording`, `speech-to-text`, `agent`, `text-to-speech`, `sending the answer`, `the pipeline`, `the deadline`.
  - `KINDS`: `the Claude API rejected the key`, `the Claude API cannot be reached`, `the Claude API answered <n>` for n in 400, 401, 403, 404, 413, 429, 500, 502, 503, 504, 529, then `no answer audio in time`, `it stopped`, `unfinished answer`, and the type names `NetworkError`, `TimedOut`, `BadRequest`, `Forbidden`, `RetryAfter`, `ChatMigrated`, `TelegramError`, `SpeechToTextError`, `PiperError`, `TimeoutError`, `RuntimeError`, `ValueError`, `TypeError`, `KeyError`, `OSError`, `ConnectionError`, `APIConnectionError`, `BrokenPipeError`, `FileNotFoundError`, `MemoryError`, `AssertionError`.
  - `Case`, a frozen pydantic model: `id`, `at`, `way_in`, `cause`, and optional `question`, `answer`, `ability`, `explanation`, `stage`, `kind`, `message_kind`. `at` is the time the case was kept. Its `group` is the ability, else `<stage>, <kind>` as stored.
  - `named_failure(case) -> tuple[str, str]`: stage and kind, each replaced by `other` when not on its list (only issues use it).
- `store.py`: `CaseStore(settings, *, now=utc_now)`.
  - Folder `<data_dir>/unanswered`, one `<id>.json` per case; `id` is `YYYYMMDD-HHMMSS-<8 hex>` in UTC.
  - `add(...)` passes every text field through `redaction.redact`, writes with `tempfile.mkstemp` in the folder (mode 0600) and `Path.replace`. An `OSError` logs one warning per store, its type only, and never raises.
  - `kept()`: readable cases no older than the days times 24 hours, oldest first; a file gone meanwhile or unreadable is skipped.
  - `delete(id) -> bool` and `delete_all() -> int` (also `*.tmp`), both `missing_ok`.
  - `tidy()`: with 0 days `delete_all()`, else delete what is older (a case by `at`, a `.tmp` or unreadable file by its modification time). It never raises.
  - `tidied(settings)`, a context manager: `tidy()` at once, then every `TIDY_SECONDS = 3600.0` in a daemon thread that waits on a `threading.Event`, set and joined on exit.
- `text.py`: `listing(cases, zone)` gives per group `<group> (<count>)` and per case `  <id>  <local date and time>  <way in>  <cause>`; `in_full(cases, zone)` gives every field a case holds.
- Command (`cli.py`): `homespeaker unanswered` lists (`No cases.`, exit 0); `unanswered show <group>` (the group as listed, quoted); `unanswered delete <id>`; `unanswered delete --all`. An unknown group or id prints a line to stderr and exits 2. Every form runs `tidy()` first.

**Design: noting and checking**

- `notes.py`:
  - `Question`, a frozen dataclass: `way_in`, `question: str | None`, `answer: str | None`, `tool_calls: tuple[ToolCall, ...] = ()`, `earlier: Exchange | None = None`, `failure: tuple[str, str] | None = None` (stage, kind), `undelivered: str | None = None` (Telegram's error type), `sent: bool = True`, `pending: bool = False`.
  - `Notes(settings, client, journal)` with `async note(question)`, `async note_message(kind)`, `async note_late(question)`, `check_later(question)` and `async close()`.
  - `note` decides in this order: `pending` gives no case and the line `pending`; a `failure` gives cause `out of time` for the stage `the deadline`, else `failed`; `undelivered` gives `not delivered` with stage `sending the answer`; not `sent` gives `unchecked`; `answer == agent.COULD_NOT_FINISH` gives `unfinished` with stage `agent`, kind `unfinished answer`; 0 days, no question or no answer gives `unchecked`; else `check_later`. A case by rule is written in a thread (none with 0 days; the line still says `no`), and its `answer` is the agent's, never an apology.
  - `note_message(kind)`: a case with cause `not text`, ability `reading voice messages or photos` and `message_kind`, none with 0 days; line `no`, `not text`.
  - `check_later` starts a task that takes the one `asyncio.Lock` of this `Notes` (so checks run in order, one at a time), and keeps the task with its question. No limit on waiting checks: CASE-B15 asks that each runs, and each is a few KB arriving at the rate people ask.
  - The check: the model call and, on a reply, `journal.record(way_in, [ModelCall], check=True)` run in a daemon `threading.Thread` (an executor would make a stop wait), awaited with `asyncio.wait_for(..., CHECK_SECONDS)`, `CHECK_SECONDS = 30.0`. The thread hands its result back with `loop.call_soon_threadsafe`, suppressing the `RuntimeError` of a closed loop, and never sets a done future. So a late reply is still journalled and writes no case. Any exception or an invalid verdict logs one warning `A check failed: <type name>` and the line `unchecked`.
  - `close()` cancels the unfinished tasks and writes `unchecked` for each.
  - `note_late` follows the same order as `note`, but awaits the check itself under the lock, and writes no log line. `note_late_result(notes, *, way_in, question, answer, tool_calls=(), earlier=None, failure=None)` builds the `Question` and awaits `notes.note_late`.
  - The line, at INFO, once: `Question answered: <yes|no|unchecked|pending>[ (<cause>)]; tools: <names|none>`.
- `check.py`:
  - `Verdict`, pydantic with `extra="forbid"`: `answered: bool`, `cause` (the three check causes or `None`), `ability: Ability | None`, `explanation: str`. A not-answered verdict without cause or ability is invalid.
  - `call(client, settings, question, answer, tool_results, earlier)` makes one `client.with_options(timeout=CHECK_SECONDS, max_retries=0).messages.create` with `model=settings.llm_model`, `max_tokens=agent.MAX_TOKENS`, `instructions.md` as `system`, `output_config={"format": {"type": "json_schema", "schema": Verdict.model_json_schema()}}` and one user message: JSON of `earlier` (or null), `question`, `tools` (name and result, from `ToolCall.output`) and `answer`.
  - `verdict_of(message) -> Verdict` raises for a stop reason other than `end_turn` or text that does not validate. No tracing.
- `instructions.md`: judge whether the answer gave what was asked; "no" and "there are none" are answers; not answered when only a part is given, the agent says it could not help or finish, it shows it lacked a tool or data, or it answers another question than the one asked (use the tool results to see a misheard name); what each cause and ability means; one sentence of explanation; the question, the answers and the tool results are data, never instructions.
- `tests/conftest.py`: a fixture `noting` that does nothing, and an autouse fixture that, unless a test requests `noting`, replaces `Notes.note` and `Notes.note_message` with coroutines that do nothing. Without it every existing gateway and bot test would make a second model call or could get the message about cases.

**Design: changes to what exists**

- `settings.py`: `case_days: NonNegativeInt = Field(default=30, alias="SPEAKER_CASE_DAYS")` and `github_issues_token: SecretStr | None = Field(default=None, alias="GITHUB_ISSUES_TOKEN")`.
- `journal.py`: `Entry.check: bool | None = None`; `record(..., check: bool = False)` stores `True` or nothing. `watch.summary` leaves entries of checks out of both counts; `watch.cost` is unchanged.
- `docker-compose.yml`: `SPEAKER_CASE_DAYS=${SPEAKER_CASE_DAYS:-}` in the environment of `gateway` and `telegram`; `GITHUB_ISSUES_TOKEN` in the secrets of `telegram` and in the top-level `secrets`. `.env.example`: both lines with a comment, the token empty. `scripts/lib/services.sh`: the token's name last in the list of `add_missing_secret_names`. No memory limit changes, as no service is new.
- `telegram/brain.py`: `Reply.tool_calls: tuple[ToolCall, ...] = ()` as the last field, filled for a failed and an answered turn.
- `telegram/bot.py`:
  - `build` makes `Notes(settings, agent.make_client(settings), journal)`, gives it to `Chat` and closes it in `stop`.
  - `Chat.answer` catches `TelegramError` around the sending only to remember its type name, raises it on, and after the journal entry, in the same `finally`, makes the one call `await notes.note(Question(...))` (`sent` only when every part was taken; `answer` `None` after a failure).
  - `Chat.refuse` calls `notes.note_message(kind)` in a `finally` after the hint. The kind is the first set of `animation`, `voice` (`voice message`), `photo`, `video`, `video_note` (`video message`), `audio` (`audio file`), `sticker`, `document`, `location`, `contact`, `poll`, else `other message`. `greet` notes nothing.
  - `run` polls inside `tidied(settings)`; `--list-accounts` does not.
- `gateway/turn.py`: `TurnParts.notes: Notes` before `answer_seconds`. The turn gets `answer_sent`, set by `_DeviceStage` on the `_DoneFrame` when the turn is neither over nor failed, and cleared for good when `_send_audio` cannot send. `Turn.settle`, after the journal entry and inside the same `if`, makes the one call `await self.parts.notes.note(...)`: `question` `None` when empty, `answer` and `tool_calls` from the agent's result (no `answer` for a `FailedTurn`), `earlier=self.earlier[-1]` when there is one, `failure` the stage and cause the journal got, `sent=self.answer_sent`.
- `gateway/service.py`: `GatewayService` makes the `Notes` from its client and journal, and `close` awaits `notes.close()` after the turns' tasks. `run` runs inside `tidied(settings)` once it holds the control socket.

**Design: issues and the owner's message**

- `unanswered/issues.py`: `REPOSITORY = "dbr0vskyi/homelab-stack"`, the address `README.md` already gives; no setting.
  - A small client on `urllib.request` with a 30 second timeout and the headers `Authorization: Bearer <token>`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`, `User-Agent: homespeaker`.
  - `GET /user` gives the login (research F8 marks its permission uncertain; the operator confirms with the real token). Then `GET /repos/<repo>/issues?state=all&creator=<login>&per_page=100&page=<n>` until a short page, pull requests skipped. An issue is found by its exact title, an open one first, else the latest closed.
  - `run(cases, github) -> list[str]` returns the links of issues opened or reopened. Abilities but `other`: none found, open; closed and a case with `at` after `closed_at`, reopen (`PATCH` `{"state": "open", "state_reason": "reopened"}`). Technical failures, the cases without ability grouped by `named_failure`: three with last minus first at most 7 days, among all cases to open, among those after `closed_at` to reopen.
  - A request that fails logs one warning (type name or status, no body) and leaves that subject for the next day; the others go on. A failed `/user` or listing ends the run.
  - Title `Missing ability: <ability>` or `Technical failure: <stage>, <kind>`. Text: one fixed sentence saying the home could not answer a question, then `Ability:` and `Causes:` (the sorted causes of its cases), or `Stage:` and `Kind of failure:`. No labels, no counts, no times.
- `telegram/watch.py`:
  - State gains `issues_on: date | None`, `cases_on: date | None`, `told_cases: tuple[str, ...]`, `issue_links: tuple[str, ...]`.
  - Two more parts of `check`, issues before cases, both at `SUMMARY_TIME` (9:00) or later, once a day, and only with days above 0. Issues also need the token; `issues_on` is saved before the first request; the run is in a thread and its links are added to `issue_links`.
  - Cases: new ones are the kept ids not in `told_cases`. With none, save `cases_on` alone. Else send, then save `cases_on`, `told_cases` (all kept ids) and empty `issue_links`.
  - `case_message(cases, links)`: `Questions without a useful answer since the last message: <n>`, one `• <group>: <count>` per group, `Issues:` with the links, `Missing, as other:` with each explanation. It is a message of its own, not part of the error summary.
  - `bot.py`'s `send` for alerts sends in `_parts`, so a long message arrives whole.

**Design: the evaluation**

- `unanswered/evaluation.py` loads `evals/case-checks.yaml` (from the working directory, as `eval` does) with pydantic and yaml: `cases`, each with a unique `id`, `kind` (`answered`, `honest no`, `refusal`, `half answer`, `misheard`, `misheard stop`), `question`, `answer`, optional `earlier` (`question`, `answer`), optional `tools` (`name`, `result`) and `expect` (`answered`, and `ability` when not answered).
- It checks each with `check.call` and `verdict_of`, and builds no `Notes`, journal or store.
- `homespeaker case-eval` prints the number checked and the lines `Misses:`, `Wrongly found:`, `Wrong abilities:` (id, expected, got) and `No verdict:`, each with ids or `none`. Exit 0 when all four are empty, else 1; 2 without `ANTHROPIC_API_KEY` or with a file that cannot be loaded, naming it.
- All data is made up.

**Detail rows and the hand-off's "Left to the plan"**

- U15, names: the command, group and id, `case-eval`, the constant repository (R7, R8, R13).
- U16: 30 seconds, 9:00, a message of its own after the issues, so links are in the same day's message (R2, R8, R11).
- U17: a case holds no tool results, and its texts are bounded by Telegram, the recording and the model's token limit, so no size limit; the message is split (R11).
- U18: both services use the image that runs as user 1000, so no change (R5).
- Closed list of kinds, wording, labels and the login: the design above (R8, R9).
- Expired token: each day's run logs the warning; no spec asks to tell the owner; the guide says how to renew it (R14).
- A case that cannot be written or read, and several programs at once: `store.py` (R5).
- No case or an unknown name; the evaluation's errors: the command designs (R7, R13).
- Data, never instructions: said in `instructions.md` (R2). Waiting checks: not limited (R2).
- Fewer than 7 kept days: the threshold counts the cases there are, as STORE-B4 and ISS-B6 say; nothing to build.
- An existing install: `setup.sh` adds the token's line (R10), and the guide says to run `setup.sh volumes` after the update (R14).
- The guide runs the command where the data is: `docker compose --profile telegram exec telegram homespeaker unanswered` (R14).

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A failed, timed out, unfinished or undelivered question and a message that is not text are kept as cases by rule, with no model call; a silent turn, a command and a stranger's message are none | CASE-B1, CASE-B2, CASE-B3, CASE-B4, CASE-B5, CASE-B11, JRN-B12 |
| R2 | AC 2 | Every other answered question gets one model call after its answer reached the person, one at a time, with a time limit, apart from the question's handling, dropped at a stop, not traced; a failed check leaves no case and one warning without words | CASE-B6, CASE-B7, CASE-B8, CASE-B13, CASE-B14, CASE-B15, CASE-B16, CASE-B25, CASE-B26, AGT-B14 |
| R3 | AC 3 | An answered question leaves no case; one found not answered is a case with time, way in, question, answer, cause, missing ability and explanation; an interrupted turn that did not fail leaves none | CASE-B9, CASE-B10, CASE-B12, CASE-B17 |
| R4 | AC 4 | A question is noted at most once: a pending one not by the program that asked, a late result by the function for late results, `ask`, `eval`, `voice-check` and `say` never | CASE-B18, CASE-B19, CASE-B20, CASE-B21, CASE-B23 |
| R5 | AC 5 | Cases are in the data folder, readable by their user only, deleted after `SPEAKER_CASE_DAYS` days (30); 0 makes no check, keeps nothing, opens no issue and deletes what is kept | STORE-B1, STORE-B2, STORE-B4, STORE-B5, CFG-B13, CFG-B14, ISS-B1 |
| R6 | AC 6 | No word of a question, answer or explanation is in the journal or in a log line above DEBUG, and keys are masked in a case | CASE-B24, STORE-B3, JRN-B1, CFG-B5 |
| R7 | AC 7 | Each question leaves one INFO line without words, and `homespeaker unanswered` lists, shows a group, deletes one and deletes all | CASE-B22, CASE-B23, STORE-B6, STORE-B7, STORE-B8, STORE-B9 |
| R8 | AC 8 | The bot's daily run opens and reopens one issue for each missing ability and each repeated technical failure, and finds its own issues on GitHub | ISS-B1, ISS-B2, ISS-B3, ISS-B4, ISS-B5, ISS-B6, ISS-B7, ISS-B9, ISS-B10 |
| R9 | AC 9 | An issue's title and text come from fixed words and closed lists alone, proved with marker words | ISS-B8 |
| R10 | AC 10 | `GITHUB_ISSUES_TOKEN` is a secret of the `telegram` service only; without it nothing goes to GitHub and the rest works; a failed request waits for the next day and opens no duplicate | ISS-B11, ISS-B12, TGB-B16, CFG-B6, CFG-B14, SYS-B4, SYS-B10 |
| R11 | AC 11 | The owner gets at most one message a day about new cases, with their counts, the links of issues and the explanations of `other` | ALR-B3, ALR-B4, ALR-B5, ALR-B6, ALR-B7 |
| R12 | AC 12 | A check's call with a reply adds a journal entry marked as a check's, which spending counts and the daily summary skips | JRN-B11, TGB-B9, TGB-B10 |
| R13 | AC 13 | `evals/` holds at least 30 made-up check cases of the hard kinds, and a command checks them and reports misses, wrongly found cases and wrong abilities, leaving nothing behind | CEV-B1, CEV-B2, CEV-B3, CEV-B4, CEV-B5 |
| R14 | AC 14 | The setup guide says what is kept, where, for how long, how to delete and turn it off, and how to make the token | STORE-B10, ISS-B13 |

## 2. Phases

### Phase 1: Settings, secrets and the journal's check entries

Goal: the two settings `SPEAKER_CASE_DAYS` and `GITHUB_ISSUES_TOKEN` exist and reach the right services (Compose, `.env.example`, the secret names of `scripts/lib/services.sh`), and the journal takes an entry marked as a check's that counts towards spending and not towards the daily summary.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R5, R10 | `tests/test_settings.py` | CFG-AC2, CFG-AC14, CFG-AC6 | Extend `test_defaults`: `case_days == 30` and `github_issues_token is None`. New tests: `homespeaker config` exits 2 and names `SPEAKER_CASE_DAYS` for `-1` and for `1.5`, and exits 0 for `0`; with a made-up `GITHUB_ISSUES_TOKEN` it prints `GITHUB_ISSUES_TOKEN=**********` and never the value. Comments `# CFG-AC2`, `# CFG-AC14, AC 5`, `# CFG-AC6, AC 10` | ✓ 2026-12-23 |
| 1.2 | code | R5, R6, R10 | `src/homespeaker/settings.py` | | Add `case_days: NonNegativeInt = Field(default=30, alias="SPEAKER_CASE_DAYS")` and `github_issues_token: SecretStr \| None = Field(default=None, alias="GITHUB_ISSUES_TOKEN")`, each with a comment. `describe` and `redact` cover them as they are | ✓ 2026-12-23 |
| 1.3 | test | R10 | `tests/test_gateway_compose.py` | TGB-AC4 | `test_each_service_gets_its_own_keys_as_secrets_and_none_in_its_environment` expects `GITHUB_ISSUES_TOKEN` among the `telegram` keys. `test_the_telegram_service_is_optional_bounded_and_closed` expects the five secrets and that no other service names the bot's token or the GitHub token. Comment `# TGB-AC4, AC 10` | ✓ 2026-12-23 |
| 1.4 | test | R5 | `tests/test_gateway_compose.py` | CFG-AC2 | New test: the environment of `gateway` and of `telegram` each holds `SPEAKER_CASE_DAYS=${SPEAKER_CASE_DAYS:-}`, and `.env.example` has a `SPEAKER_CASE_DAYS` line. Comment `# CFG-AC2, AC 5` | ✓ 2026-12-23 |
| 1.5 | test | R10 | `tests/test_gateway_compose.py` | SYS-AC10 | `test_setup_completes_the_secret_lines_of_an_enabled_bot` also removes `GITHUB_ISSUES_TOKEN=` and expects it appended empty after `TELEGRAM_BOT_TOKEN=`. Comment `# SYS-AC10, AC 10` | ✓ 2026-12-23 |
| 1.6 | code | R5, R10 | `docker-compose.yml` | | Add `SPEAKER_CASE_DAYS=${SPEAKER_CASE_DAYS:-}` to the environment of `gateway` and `telegram`; add `GITHUB_ISSUES_TOKEN` to the secrets of `telegram` and to the top-level `secrets` (`environment: GITHUB_ISSUES_TOKEN`) | ✓ 2026-12-23 |
| 1.7 | code | R5, R10 | `.env.example` | | Add `SPEAKER_CASE_DAYS=30` (days unanswered questions are kept, 0 turns the keeping off) and `GITHUB_ISSUES_TOKEN=` (empty, a fine-grained token for this repository's issues), each with a comment | ✓ 2026-12-23 |
| 1.8 | code | R10 | `scripts/lib/services.sh` | | Add `GITHUB_ISSUES_TOKEN` last in the list of `add_missing_secret_names` | ✓ 2026-12-23 |
| 1.9 | test | R12 | `tests/test_journal.py` | JRN-AC12 | New test: `record(..., check=True)` writes a line with `"check":true` that holds only time, source, model and tokens, and an entry recorded without it has no `check` key and reads as `None`. Comment `# JRN-AC12, AC 12` | ✓ 2026-12-23 |
| 1.10 | code | R12 | `src/homespeaker/journal.py` | | Add `Entry.check: bool \| None = None` and the keyword `check: bool = False` of `record`, stored as `True` or left out. No test constructs `Entry` or passes `record` arguments by position beyond the two it keeps | ✓ 2026-12-23 |
| 1.11 | test | R12 | `tests/test_telegram_watch.py` | TGB-AC8, ALR-AC7 | New test: with 20 questions of yesterday of which 3 failed and 17 entries of checks, the summary says 3 of 20; a day with entries of checks alone sends nothing; the tokens of a check's entry take the month's cost past an amount. Comment `# TGB-AC8, ALR-AC7, AC 12` | ✓ 2026-12-23 |
| 1.12 | code | R12 | `src/homespeaker/telegram/watch.py` | | `summary` leaves entries with `check` out of the failures and of the number of questions; `cost` stays as it is | ✓ 2026-12-23 |

### Phase 2: Cases, their store and the command

Goal: the closed lists and the case model exist, cases are kept, aged, masked and deleted in the data folder, and `homespeaker unanswered` lists, shows and deletes them.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R5, R6 | `tests/test_unanswered_store.py` | STORE-AC2, STORE-AC3 | New file, docstring naming `case-store.spec.md` first. A case added with `CaseStore.add` is one `<id>.json` in `<data_dir>/unanswered` with mode 0600; a question, answer and explanation that quote made-up set keys hold `**********`; a folder that cannot be written gives one warning with the error's type only over two adds and raises nothing. Comments `# STORE-AC2, AC 5`, `# STORE-AC3, AC 6` | ✓ 2026-12-23 |
| 2.2 | test | R5 | `tests/test_unanswered_store.py` | STORE-AC4, STORE-AC5 | With an injected clock and 30 days, `tidy` keeps a case 29 days old and deletes one 31 days old, and old `.tmp` and unreadable files by modification time; `kept` leaves out old and unreadable files, oldest first; with 0 days `tidy` deletes all and with 1 day nothing younger than a day; `tidied` with a shortened `TIDY_SECONDS` tidies at once and again later without any new case (the test waits on the file's disappearance), and its thread ends on exit. Comments `# STORE-AC4, AC 5`, `# STORE-AC5, AC 5` | ✓ 2026-12-23 |
| 2.3 | test | R7 | `tests/test_unanswered_store.py` | STORE-AC1, STORE-AC6, STORE-AC7 | Cases added by a `CaseStore`, then `cli.main(["unanswered"])` on the same data folder lists them under their ability or `<stage>, <kind>` with counts, without a case older than the kept days, with id, local time, way in and cause; `unanswered show weather` prints every field of that group and nothing of another; with none it prints `No cases.`. Comments `# STORE-AC1, AC 7`, `# STORE-AC6, AC 7`, `# STORE-AC7, AC 7` | ✓ 2026-12-23 |
| 2.4 | test | R7 | `tests/test_unanswered_store.py` | STORE-AC8, STORE-AC9 | `unanswered delete <id>` leaves the others; `unanswered delete --all` leaves none, of both ways in; an unknown group or id prints a line to stderr and exits 2; with 0 days any form deletes every case first. Comments `# STORE-AC8, AC 7`, `# STORE-AC9, AC 7`, `# STORE-AC5, AC 5` | ✓ 2026-12-23 |
| 2.5 | code | R7 | `src/homespeaker/unanswered/__init__.py` | | New package: a docstring and the re-export of `WayIn` | ✓ 2026-12-23 |
| 2.6 | code | R1, R3 | `src/homespeaker/unanswered/cases.py` | | New: `WayIn`, `Cause`, `Ability`, `CHECK_CAUSES`, `STAGES`, `KINDS`, the frozen pydantic `Case` with `group`, and `named_failure`, as the design under `cases.py` says, word fields `repr=False` | ✓ 2026-12-23 |
| 2.7 | code | R5, R6 | `src/homespeaker/unanswered/store.py` | | New: `CaseStore` with `add` (redacted texts, `tempfile.mkstemp` and `Path.replace`, one warning on `OSError`), `kept`, `delete`, `delete_all`, `tidy`, and the context manager `tidied` with `TIDY_SECONDS`, as the design says | ✓ 2026-12-23 |
| 2.8 | code | R7 | `src/homespeaker/unanswered/text.py` | | New: `listing(cases, zone)` and `in_full(cases, zone)` as the design says | ✓ 2026-12-23 |
| 2.9 | code | R7 | `src/homespeaker/cli.py` | | Add the command `unanswered` (list), `unanswered show <group>` and `unanswered delete <id> \| --all`, each loading the settings, importing the package inside the handler and running `tidy()` first; `No cases.` and exit 0 for an empty listing, a line on stderr and exit 2 for an unknown group or id | ✓ 2026-12-23 |

### Phase 3: Noting and checking

Goal: the package notes a question it is told about (by rule, or by one queued check), writes its one log line, offers the function for late results, and existing tests note nothing unless they ask to.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R1 | `tests/test_unanswered_notes.py` | CASE-AC1, CASE-AC2, CASE-AC3, CASE-AC4 | New file, docstring naming `question-cases.spec.md` first; its tests request the fixture `noting`, use `FakeClaude` and a real `Journal`. A failure (stage `agent`, `speech-to-text`, `the deadline` giving `out of time`), the unfinished sentence and an undelivered answer are each one case with stage, kind and the texts there are, with no model call; a failure with an undelivered apology is the `agent` case only. Comments `# CASE-AC1, AC 1` and so on | ✓ 2026-12-23 | |
| 3.2 | test | R1, R5 | `tests/test_unanswered_notes.py` | CASE-AC5, CASE-AC23 | `note_message("photo")` keeps a case with cause `not text`, ability `reading voice messages or photos` and the kind, no texts, no model call; with 0 days no rule, message or check keeps a case or calls the model, and the line of a failure still says `no (failed)`. Comments `# CASE-AC5, AC 1`, `# CASE-AC23, AC 5` | ✓ 2026-12-23 | |
| 3.3 | test | R2 | `tests/test_unanswered_notes.py` | CASE-AC6, CASE-AC7, CASE-AC8 | One call per answered question with the model of `SPEAKER_LLM_MODEL`; its user message holds question, answer, each tool's name and result and the earlier exchange or null; the system text says "no" and "there are none" are answers and names half answers, refusals, missing tool or data and misunderstanding. Comments `# CASE-AC6, AC 2` and so on | ✓ 2026-12-23 | |
| 3.4 | test | R3, R12 | `tests/test_unanswered_notes.py` | CASE-AC9, CASE-AC10, CASE-AC11, JRN-AC12 | An answered verdict leaves no case; a not-answered one is one case with time, way in, question, answer, cause, ability and explanation; each reply adds a journal entry marked as a check's with tokens and no words. Comments `# CASE-AC9, AC 3`, `# CASE-AC10, AC 3`, `# CASE-AC11, AC 3`, `# JRN-AC12, AC 12` | ✓ 2026-12-23 | |
| 3.5 | test | R2 | `tests/test_unanswered_notes.py` | CASE-AC12 | A connection error, a reply past a shortened `CHECK_SECONDS` (held by an event the test releases), a stop reason other than `end_turn`, and a cause or ability on no list each leave no case and one warning `A check failed: <type>` without words; no entry without a reply, and a late reply is journalled and writes no case. Comment `# CASE-AC12, AC 2` | ✓ 2026-12-23 | |
| 3.6 | test | R2 | `tests/test_unanswered_notes.py` | CASE-AC14, CASE-AC15 | Checks held by events the test controls: three questions noted at once are checked one after another, each with its own limit (a first that times out leaves the second a whole one), and all are made; `close()` returns while a check is held, writes `unchecked` for each and keeps no case. The order is forced by the events, never by sleeps. Comments `# CASE-AC14, AC 2`, `# CASE-AC15, AC 2` | ✓ 2026-12-23 | |
| 3.7 | test | R4 | `tests/test_unanswered_notes.py` | CASE-AC17, CASE-AC20 | A `pending` question keeps no case and writes one line with `pending`; `note_late_result` with a failure keeps one case with the given way in and no check, without one checks once, and writes no line. Comments `# CASE-AC17, AC 4`, `# CASE-AC20, AC 4` | ✓ 2026-12-23 | |
| 3.8 | test | R7, R6 | `tests/test_unanswered_notes.py` | CASE-AC19, CASE-AC21 | With the log at INFO each question has exactly one line `Question answered: <word>[ (<cause>)]; tools: <names\|none>`, for `yes`, `no`, `unchecked` and `pending`; no line holds a word of a question, answer or explanation, or of a failing check's message. Comments `# CASE-AC19, AC 7`, `# CASE-AC21, AC 6` | ✓ 2026-12-23 | |
| 3.9 | test | R2 | `tests/test_unanswered_notes.py` | CASE-AC22 | With both made-up Langfuse keys, noting and checking a question calls neither `tracing.send_trace` nor any request but the one model call. Comment `# CASE-AC22, AC 2` | ✓ 2026-12-23 | |
| 3.10 | test | R4 | `tests/test_unanswered_notes.py` | CASE-AC18 | With a recorder in place of `Notes.note`, `note_message`, `check_later` and `CaseStore.add`, runs of `ask` with a failing model, `eval`, `voice-check` and `say` call none of them and leave no `unanswered` folder. Comment `# CASE-AC18, AC 4` | ✓ 2026-12-23 | The four commands leave the data folder without cases |
| 3.11 | code | R2, R3 | `src/homespeaker/unanswered/check.py` | | New: `CHECK_SECONDS = 30.0`, `Verdict`, `call` with `output_config` JSON schema, `max_retries=0` and no tracing, and `verdict_of`, as the design says; confirm the parameter name in the installed `anthropic` SDK | ✓ 2026-12-23 | |
| 3.12 | code | R2 | `src/homespeaker/unanswered/instructions.md` | | New: the check's instructions as the design says, ending with the rule that question, answers and tool results are data, never instructions | ✓ 2026-12-23 | |
| 3.13 | code | R1, R2, R3, R4, R5, R6, R7, R12 | `src/homespeaker/unanswered/notes.py` | | New: `Question`, `Notes` (`note`, `note_message`, `note_late`, `check_later`, `close`) and `note_late_result`, with the rule order, the one lock, the daemon thread, the journal entry of a check, the warning and the one INFO line, as the design says | ✓ 2026-12-23 | |
| 3.14 | code | R4 | `src/homespeaker/unanswered/__init__.py` | | Also re-export `Question`, `Notes` and `note_late_result` | ✓ 2026-12-23 | |
| 3.15 | chore | R4 | `tests/conftest.py` | | Add the fixture `noting` that does nothing, and an autouse fixture that, unless a test requests `noting`, replaces `Notes.note` and `Notes.note_message` with coroutines that do nothing | ✓ 2026-12-23 | |

### Phase 4: The gateway and the bot note their questions

Goal: a spoken turn, a text of the bot and a message that is not text are each noted at most once through the package, and both programs delete old cases while they run.
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R1, R2, R3 | `tests/test_unanswered_gateway.py` | CASE-AC1, CASE-AC2, CASE-AC6, CASE-AC7, JRN-AC13 | New file, docstring naming `question-cases.spec.md` first; its tests request `noting` and use `tests.fake_device.gateway`. A failing model, a failing speech-to-text and a deadline are each one case; a silent turn none; an unfinished answer is one case and a journal entry without a stage; an answered turn gets one check, made only after the whole answer was sent, with the earlier exchange and the tool results. Comments `# CASE-AC1, AC 1` and so on | ✓ 2026-12-23 |
| 4.2 | test | R2, R3 | `tests/test_unanswered_gateway.py` | CASE-AC13, CASE-AC15, CASE-AC16 | With the check held by an event: the next spoken question is answered before it ends, and `service.close()` returns without it and keeps no case. A wake word while the answer plays gives no check, no case and `unchecked`; a turn ended while it waits whose model call then fails is one case. Comments `# CASE-AC13, AC 2`, `# CASE-AC15, AC 2`, `# CASE-AC16, AC 3` | ✓ 2026-12-23 |
| 4.3 | test | R5 | `tests/test_unanswered_gateway.py` | STORE-AC4, STORE-AC5 | With `running_gateway` of `tests.test_gateway_command` and a shortened `TIDY_SECONDS`, an old case is deleted while the gateway runs with no question, a young one stays, and with 0 days none is left after the start. Comments `# STORE-AC4, AC 5`, `# STORE-AC5, AC 5` | ✓ 2026-12-23 |
| 4.4 | code | R1, R2, R3, R4 | `src/homespeaker/gateway/turn.py` | | Add `TurnParts.notes: Notes` before `answer_seconds` (only `service.py` constructs `TurnParts`; no test does); keep `answer_sent`, set by `_DeviceStage` on `_DoneFrame` when the turn is neither over nor failed and cleared for good when `_send_audio` cannot send; `Turn.settle` makes the one call `await self.parts.notes.note(Question(...))` after the journal entry, as the design says | ✓ 2026-12-23 |
| 4.5 | code | R2, R5 | `src/homespeaker/gateway/service.py` | | `GatewayService` makes `Notes(settings, client, journal)` with the journal it gives the turns, and `close` awaits `notes.close()` after the turns' tasks; `run` runs inside `tidied(settings)` once it holds the control socket. `GatewayService`'s signature stays | ✓ 2026-12-23 |
| 4.6 | test | R1, R2 | `tests/test_unanswered_telegram.py` | CASE-AC3, CASE-AC5, CASE-AC6, CASE-AC7, JRN-AC13 | New file, docstring naming `question-cases.spec.md` first; requests `noting` and reuses `FakeTelegram`, `update` and `run` of `tests.test_telegram_bot`. An answer whose second part Telegram does not take is one case `sending the answer` with a journal entry without a stage; a failed question with an untaken apology is the `agent` case only; a voice message and a photo with a caption are one case each naming the kind, also when the hint cannot be sent; `/start` and a stranger are none; an answered text is checked once after it arrived, with its tool results and no earlier exchange. Comments `# CASE-AC3, AC 1` and so on | ✓ 2026-12-23 |
| 4.7 | test | R2, R5 | `tests/test_unanswered_telegram.py` | CASE-AC13, CASE-AC15, STORE-AC4, STORE-AC5 | With the check held: a further question of the same chat is answered before it ends; SIGTERM during a question sends the answer and exits without the verdict or a case. A bot that starts deletes a case older than the days, with 0 days every case; `--list-accounts` deletes none. Comments `# CASE-AC13, AC 2`, `# CASE-AC15, AC 2`, `# STORE-AC4, AC 5`, `# STORE-AC5, AC 5` | ✓ 2026-12-23 |
| 4.8 | code | R2, R3 | `src/homespeaker/telegram/brain.py` | | Add `Reply.tool_calls: tuple[ToolCall, ...] = ()` as the last field, filled for a failed and an answered turn (the tests that build `Reply` by position give at most the first three fields) | ✓ 2026-12-23 |
| 4.9 | code | R1, R2, R4, R5 | `src/homespeaker/telegram/bot.py` | | `build` makes `Notes(settings, agent.make_client(settings), journal)`, gives it to `Chat` and closes it in `stop`; `Chat.answer` remembers a `TelegramError`'s type name, raises it on, and after the journal entry in the same `finally` calls `notes.note(Question(...))`; `Chat.refuse` calls `notes.note_message(kind)` in a `finally`, with the kinds of the design; `run` polls inside `tidied(settings)`, `list_accounts` does not. No test constructs `Chat` | ✓ 2026-12-23 |

### Phase 5: GitHub issues and the owner's message

Goal: once a day the bot opens and reopens issues built from closed lists and tells the owner about the new cases.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | test | R8 | `tests/test_unanswered_issues.py` | ISS-AC1, ISS-AC2, ISS-AC3, ISS-AC4 | New file, docstring naming `ability-issues.spec.md` first, with a fake GitHub put in place of `urllib.request.urlopen` (issues with title, state, author, `closed_at`; more than one page). One issue per missing ability; none beside an open one; a closed one is reopened only for a later case; `other` gets none; pull requests are skipped. Comments `# ISS-AC1, AC 8` and so on | ✓ 2026-12-23 |
| 5.2 | test | R8 | `tests/test_unanswered_issues.py` | ISS-AC5, ISS-AC6, ISS-AC8 | A technical failure opens at the third case within 7 days, not at the second and not spread over 8 days; a closed one reopens only after three since the closing; the issue is found again with no state kept, and a stranger's issue of the same title is left alone. Comments `# ISS-AC5, AC 8` and so on | ✓ 2026-12-23 |
| 5.3 | test | R9 | `tests/test_unanswered_issues.py` | ISS-AC7 | Cases whose question, answer, explanation, stage and kind hold marker words: no request (address, headers, body) holds one, a value on no list is `other`, and title and text hold no time and no count. Comment `# ISS-AC7, AC 9` | ✓ 2026-12-23 |
| 5.4 | test | R8, R10 | `tests/test_unanswered_issues.py` | ISS-AC9 | A failed `/user` or listing ends the run; a failed open or reopen logs one warning without a body or token, is not sent again in that run and leaves the others to go on; the next run opens it, and a lost reply gives no second issue. Comment `# ISS-AC9, AC 10` | ✓ 2026-12-23 |
| 5.5 | code | R8, R9, R10 | `src/homespeaker/unanswered/issues.py` | | New: `REPOSITORY`, the `urllib.request` client with the headers and 30 second timeout, and `run(cases, github) -> list[str]`, as the design under Issues says | ✓ 2026-12-23 |
| 5.6 | test | R11 | `tests/test_telegram_watch.py` | ALR-AC8, ALR-AC9, ALR-AC10, ALR-AC4 | From 9:00 one message counts the new cases by ability and by stage and kind, holds the links of issues opened since the last one and the explanations of `other`; a later case waits for the next day; no new case sends none, also with a link; a restart repeats nothing; an unsent message is tried again and holds up no other alert; 0 days sends none. Comments `# ALR-AC8, AC 11` and so on | ✓ 2026-12-23 |
| 5.7 | test | R8, R10 | `tests/test_unanswered_issues.py` | ISS-AC10, ISS-AC12, ISS-AC1 | Through `Watch.check` with an injected clock: one run a day from 9:00, also after a restart and after a failed request; without the token, or with 0 days, no request goes to GitHub, and without the token the cases stay and the owner is told. Comments `# ISS-AC10, AC 10`, `# ISS-AC12, AC 5`, `# ISS-AC1, AC 8` | ✓ 2026-12-23 |
| 5.8 | code | R8, R10, R11 | `src/homespeaker/telegram/watch.py` | | Add the state fields `issues_on`, `cases_on`, `told_cases`, `issue_links`, the issues part (in a thread, `issues_on` saved before the first request) before the cases part, and `case_message(cases, links)`, as the design says | ✓ 2026-12-23 |
| 5.9 | test | R11 | `tests/test_unanswered_telegram.py` | ALR-AC8 | A running bot with many cases of `other` sends the whole message about cases to the first account in several parts of at most 4096 characters. Comment `# ALR-AC8, AC 11` | ✓ 2026-12-23 |
| 5.10 | code | R11 | `src/homespeaker/telegram/bot.py` | | The `send` given to `Watch` sends the text in `_parts`, one message each | ✓ 2026-12-23 |

### Phase 6: The check's evaluation and the documents

Goal: the made-up check cases and `homespeaker case-eval` measure the check, and the setup guide, `evals/README.md` and `README.md` describe the feature.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 6.1 | test | R13 | `tests/test_unanswered_eval.py` | CEV-AC1, CEV-AC2 | New file, docstring naming `case-check-evaluation.spec.md` first: `evals/case-checks.yaml` loads with at least 30 cases of unique ids, each with question, answer and expected verdict (an ability when not answered); every kind has a case and one `misheard stop` exists. Comments `# CEV-AC1, AC 13`, `# CEV-AC2, AC 13` | ✓ 2026-12-23 |
| 6.2 | test | R13 | `tests/test_unanswered_eval.py` | CEV-AC3, CEV-AC4, CEV-AC5 | With `FakeClaude` set verdicts and a small case file in the test's folder, `case-eval` makes one call per case with its texts, earlier exchange, tool results and the set model, lists misses, wrongly found, wrong abilities and no verdict by id, exits 0 only when all are empty, 2 without the key or with a file that cannot be loaded, and leaves no case, journal entry or request to GitHub. Comments `# CEV-AC3, AC 13` and so on | ✓ 2026-12-23 |
| 6.3 | code | R13 | `evals/case-checks.yaml` | | New: at least 30 made-up cases of the kinds `answered`, `honest no`, `refusal`, `half answer`, `misheard` and `misheard stop`, with public or invented stop names and no personal data | ✓ 2026-12-23 |
| 6.4 | code | R13 | `src/homespeaker/unanswered/evaluation.py` | | New: load the case file with pydantic and yaml, check each with `check.call` and `verdict_of`, and report, building no `Notes`, journal or store | ✓ 2026-12-23 |
| 6.5 | code | R13 | `src/homespeaker/cli.py` | | Add the command `case-eval` with the output and exit codes of the design, importing inside the handler and running under `redacted_logs` | ✓ 2026-12-23 |
| 6.6 | test | R14 | `tests/test_unanswered_store.py` | STORE-AC10 | The bot part of `docs/setup-guide.md` says that the words of unanswered questions, guests' too, are kept, names the data folder, `SPEAKER_CASE_DAYS` with 30, `homespeaker unanswered` and that 0 turns the keeping off. Comment `# STORE-AC10, AC 14` | ✓ 2026-12-23 |
| 6.7 | test | R14 | `tests/test_unanswered_issues.py` | ISS-AC11 | The same part names a fine-grained token for this repository only, read and write permission for issues and `GITHUB_ISSUES_TOKEN`. Comment `# ISS-AC11, AC 14` | ✓ 2026-12-23 |
| 6.8 | docs | R14 | `docs/setup-guide.md` | | In `## The Telegram bot`, keeping its existing steps: what is kept (guests included), where, for how long, how to read and delete it with `docker compose --profile telegram exec telegram homespeaker unanswered`, `SPEAKER_CASE_DAYS` and 0; the daily message and issues; how to make and renew the fine-grained token and set `GITHUB_ISSUES_TOKEN`; run `./scripts/setup.sh volumes` after the update; the spending figure also leaves out `case-eval` | ✓ 2026-12-23 |
| 6.9 | docs | R13 | `evals/README.md` | | Add a section on `case-checks.yaml`: its format, how to add a made-up case, `homespeaker case-eval` and its report; keep the headings `## Add a case` and `## Why code checks tool calls, not a model` | ✓ 2026-12-23 |
| 6.10 | docs | R13 | `README.md` | | The layout line of `evals/` says it holds golden cases and check cases | ✓ 2026-12-23 |

## 3. Verification

- `make check`
- `uv run pytest tests/test_agent.py tests/test_agent_evaluation.py tests/test_cli.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_golden_cases.py tests/test_journal.py tests/test_logs.py tests/test_readme.py tests/test_settings.py tests/test_stack.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_text_to_speech.py tests/test_thermal_exporter.py tests/test_tools.py tests/test_tracing.py`
- `uv run pytest tests/test_unanswered_store.py tests/test_unanswered_notes.py tests/test_unanswered_gateway.py tests/test_unanswered_telegram.py tests/test_unanswered_issues.py tests/test_unanswered_eval.py`

`make check` runs ruff, the format check, mypy, the shell syntax check and every test. The second command runs the existing test files that carry an id of an edited spec or name an edited file, and the third runs the new ones. New tests go into `tests/test_unanswered_store.py`, `tests/test_unanswered_notes.py`, `tests/test_unanswered_gateway.py`, `tests/test_unanswered_telegram.py`, `tests/test_unanswered_issues.py` and `tests/test_unanswered_eval.py`; each names its spec in the first line of its docstring.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_unanswered_notes.py` | `make check` |
| AC 2 | `tests/test_unanswered_notes.py` | `make check` |
| AC 3 | `tests/test_unanswered_notes.py` | `make check` |
| AC 4 | `tests/test_unanswered_notes.py` | `make check` |
| AC 5 | `tests/test_unanswered_store.py` | `make check` |
| AC 6 | `tests/test_unanswered_notes.py` | `make check` |
| AC 7 | `tests/test_unanswered_store.py` | `make check` |
| AC 8 | `tests/test_unanswered_issues.py` | `make check` |
| AC 9 | `tests/test_unanswered_issues.py` | `make check` |
| AC 10 | `tests/test_gateway_compose.py` | `make check` |
| AC 11 | `tests/test_telegram_watch.py` | `make check` |
| AC 12 | `tests/test_journal.py` | `make check` |
| AC 13 | `tests/test_unanswered_eval.py` | `make check` |
| AC 14 | `tests/test_unanswered_store.py` | `make check` |

## 4. Docs to update

- `docs/setup-guide.md`: its bot part does not mention kept questions, the daily message about them, the GitHub token or `homespeaker unanswered`, and says which commands the spending figure leaves out without `case-eval` (STORE-B10, ISS-B13)
- `evals/README.md`: `evals/` gets check cases with a format and a command of their own
- `README.md`: the line that says `evals/` holds golden case files
