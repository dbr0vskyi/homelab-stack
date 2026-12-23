---
task: unanswered-questions
complexity: complex
status: planned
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
| R1 | AC 1 | A failed, timed out, unfinished or undelivered question and a message that is not text are kept as cases by rule, with no model call; a silent turn, a command and a stranger's message are none | CASE-B1, CASE-B2, CASE-B3, CASE-B4, CASE-B5, CASE-B11, JRN-B9 |
| R2 | AC 2 | Every other answered question gets one model call after its answer reached the person, one at a time, with a time limit, apart from the question's handling, dropped at a stop, not traced; a failed check leaves no case and one warning without words | CASE-B6, CASE-B7, CASE-B8, CASE-B13, CASE-B14, CASE-B15, CASE-B16, CASE-B25, CASE-B26, AGT-B14 |
| R3 | AC 3 | An answered question leaves no case; one found not answered is a case with time, way in, question, answer, cause, missing ability and explanation; an interrupted turn that did not fail leaves none | CASE-B9, CASE-B10, CASE-B12, CASE-B17 |
| R4 | AC 4 | A question is noted at most once: a pending one not by the program that asked, a late result by the function for late results, `ask`, `eval`, `voice-check` and `say` never | CASE-B18, CASE-B19, CASE-B20, CASE-B21, CASE-B23 |
| R5 | AC 5 | Cases are in the data folder, readable by their user only, deleted after `SPEAKER_CASE_DAYS` days (30); 0 makes no check, keeps nothing, opens no issue and deletes what is kept | STORE-B1, STORE-B2, STORE-B4, STORE-B5, CFG-B11, CFG-B12, ISS-B1 |
| R6 | AC 6 | No word of a question, answer or explanation is in the journal or in a log line above DEBUG, and keys are masked in a case | CASE-B24, STORE-B3, JRN-B1, CFG-B5 |
| R7 | AC 7 | Each question leaves one INFO line without words, and `homespeaker unanswered` lists, shows a group, deletes one and deletes all | CASE-B22, CASE-B23, STORE-B6, STORE-B7, STORE-B8, STORE-B9 |
| R8 | AC 8 | The bot's daily run opens and reopens one issue for each missing ability and each repeated technical failure, and finds its own issues on GitHub | ISS-B1, ISS-B2, ISS-B3, ISS-B4, ISS-B5, ISS-B6, ISS-B7, ISS-B9, ISS-B10 |
| R9 | AC 9 | An issue's title and text come from fixed words and closed lists alone, proved with marker words | ISS-B8 |
| R10 | AC 10 | `GITHUB_ISSUES_TOKEN` is a secret of the `telegram` service only; without it nothing goes to GitHub and the rest works; a failed request waits for the next day and opens no duplicate | ISS-B11, ISS-B12, TGB-B16, CFG-B6, CFG-B12, SYS-B4, SYS-B10 |
| R11 | AC 11 | The owner gets at most one message a day about new cases, with their counts, the links of issues and the explanations of `other` | ALR-B3, ALR-B4, ALR-B5, ALR-B6, ALR-B7 |
| R12 | AC 12 | A check's call with a reply adds a journal entry marked as a check's, which spending counts and the daily summary skips | JRN-B8, TGB-B9, TGB-B10 |
| R13 | AC 13 | `evals/` holds at least 30 made-up check cases of the hard kinds, and a command checks them and reports misses, wrongly found cases and wrong abilities, leaving nothing behind | CEV-B1, CEV-B2, CEV-B3, CEV-B4, CEV-B5 |
| R14 | AC 14 | The setup guide says what is kept, where, for how long, how to delete and turn it off, and how to make the token | STORE-B10, ISS-B13 |

## 2. Phases

### Phase 1: Settings, secrets and the journal's check entries

Goal: the two settings `SPEAKER_CASE_DAYS` and `GITHUB_ISSUES_TOKEN` exist and reach the right services (Compose, `.env.example`, the secret names of `scripts/lib/services.sh`), and the journal takes an entry marked as a check's that counts towards spending and not towards the daily summary.
Weight: light

### Phase 2: Cases, their store and the command

Goal: the closed lists and the case model exist, cases are kept, aged, masked and deleted in the data folder, and `homespeaker unanswered` lists, shows and deletes them.
Weight: light

### Phase 3: Noting and checking

Goal: the package notes a question it is told about (by rule, or by one queued check), writes its one log line, offers the function for late results, and existing tests note nothing unless they ask to.
Weight: heavy (many-tests)

### Phase 4: The gateway and the bot note their questions

Goal: a spoken turn, a text of the bot and a message that is not text are each noted at most once through the package, and both programs delete old cases while they run.
Weight: heavy (large-context)

### Phase 5: GitHub issues and the owner's message

Goal: once a day the bot opens and reopens issues built from closed lists and tells the owner about the new cases.
Weight: light

### Phase 6: The check's evaluation and the documents

Goal: the made-up check cases and `homespeaker case-eval` measure the check, and the setup guide, `evals/README.md` and `README.md` describe the feature.
Weight: light

## 3. Verification

- `make check`

`make check` runs ruff, the format check, mypy, the shell syntax check and every test, so no test file that carries an id of an edited spec or names an edited file is left out. New tests go into `tests/test_unanswered_store.py`, `tests/test_unanswered_notes.py`, `tests/test_unanswered_gateway.py`, `tests/test_unanswered_telegram.py`, `tests/test_unanswered_issues.py` and `tests/test_unanswered_eval.py`; each names its spec in the first line of its docstring.

## 4. Docs to update

- `docs/setup-guide.md`: its bot part does not mention kept questions, the daily message about them, the GitHub token or `homespeaker unanswered`, and says which commands the spending figure leaves out without `case-eval` (STORE-B10, ISS-B13)
- `evals/README.md`: `evals/` gets check cases with a format and a command of their own
- `README.md`: the line that says `evals/` holds golden case files
