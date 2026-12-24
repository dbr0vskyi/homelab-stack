---
task: telegram-thumbs
complexity: complex
status: in-progress
specs: [docs/specs/answer-buttons.spec.md, docs/specs/marked-answers.spec.md, docs/specs/outbox.spec.md, docs/specs/telegram-bot.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain-tasks.spec.md, docs/specs/brain-records.spec.md, docs/specs/settings.spec.md]
---

# Plan: thumbs under an answer and a store of marked answers

## 0. Hand-off

- Triage note: `docs/tasks/telegram-thumbs.triage.md`; hand-off: `docs/tasks/telegram-thumbs.handoff.md`
- Specs read: `docs/specs/answer-buttons.spec.md`, `docs/specs/marked-answers.spec.md`, `docs/specs/outbox.spec.md`, `docs/specs/telegram-bot.spec.md`, and the changed behaviours of `docs/specs/brain-client.spec.md`, `docs/specs/brain-tasks.spec.md`, `docs/specs/settings.spec.md` and `docs/specs/brain-records.spec.md`
- Why this design: the store (`homespeaker.marked`) holds one JSON file for each kept answer and knows a chat only by an opaque name, so later signals can use it. The bot writes an answer before it sends it, so that it knows whether to add buttons. The brain sends the details of a late answer with its outbox message, so the socket gets no new field.
- Files opened beyond the hand-off's reading list: `src/homespeaker/records.py`, `src/homespeaker/brain/tasks.py`, `src/homespeaker/brain/reply_parts.py`, `src/homespeaker/logs.py` and `src/homespeaker/unanswered/cases.py` (its Reach: the types the details are built from and how lines are withheld); `src/homespeaker/unanswered/text.py` (the form of a listing); `src/homespeaker/redaction.py` (what masking takes: one text); `src/homespeaker/tracing.py` and `docs/specs/agent-traces.spec.md` TRACE-B19 (how `prompts` is made); `docs/specs/brain-records.spec.md` BREC-B35 (U6); `tests/test_brain_reply.py`, `tests/test_brain_tasks.py` and `tests/test_reminders.py` (tests that pin the cut or the signature of `outbox.send`); the research note on polling (a sentence this work makes false)

### Design: store (`src/homespeaker/marked/`)

A package beside `unanswered/`, with `__init__.py`, `answers.py` (models), `store.py` and `text.py`. Nothing in it imports Telegram.

`answers.py`:

- `Verdict` (`good`, `bad`), `Signal` (`button`) and `Reason` (`wrong_facts`, `not_helpful`, `wrong_tone`, `too_long`, kept in this order) are `StrEnum`s.
- `KeptToolCall(ReportedToolCall)` adds `result_cut: bool`; `earlier` uses `ReportedExchange`, both from `evaluation/report.py`, so the names are the report's (R9).
- `Details` (frozen, `extra="forbid"`): `asked_at: AwareDatetime`, `way_in: WayIn`, `question`, `earlier` (default empty), `spoken: str | None`, `tool_calls: list[KeptToolCall] | None`, `prompts: dict[str, str]`, `models: list[str]`. It holds no `answer`: the text that is sent is the answer.
- `KeptAnswer(Details)` adds `id`, `answer`, `chat`, `kept_at`, `taken_back_at`, `verdict`, `marked_at`, `signal` (the last five `None` until set) and `reasons`. `shown()` returns the JSON form without `chat`, `kept_at` and `taken_back_at`. Every field with words or the chat has `repr=False`.
- `details_of(*, asked_at, way_in, question, earlier: Sequence[Exchange], tool_calls: Sequence[ToolCall] | None, model_calls: Sequence[ModelCall]) -> Details`: `tool_calls` come in the form of a reply; a result longer than `KEPT_RESULT_CHARS` keeps that many of its first characters and has `result_cut` true, any other is whole with `result_cut` false (U6 below). `spoken` is always `None`, as nothing of a sent answer was read aloud. `prompts` is `records.prompts_of(model_calls)`; `models` is each `model` once, in order. `_prompts_of` of `tracing.py` moves to `records.py` as `prompts_of`, and the trace uses it (added lines are no prompts, two versions are joined by a comma).
- `earlier` holds its texts as the brain has them: a written question's previous exchange already cut as a reply cuts it, a spoken question's exchanges whole. Nothing marks a cut there; no spec asks for it.

U6, `result_cut` with no new field. What a reply holds stays as it is (BREC-B35). The store's own limit for a result is one character under the reply's: `KEPT_RESULT_CHARS = REPLY_TEXT_CHARS - 1`. `REPLY_TEXT_CHARS` moves from `reply_parts.py` to `brain/messages.py`, which loads no LangChain, and `reply_parts.py` imports it. A result that a reply cut has exactly `REPLY_TEXT_CHARS` characters, so it is over the store's limit and is said to be cut. A whole result of exactly that length is over it too: the kept answer shortens it by one character, so `result_cut` is true of what the file holds. `details_of` applies this one rule to a reply's calls and to the brain's `sent_calls` alike.

`store.py`: `AnswerStore(settings, *, now=utc_now)`, folder `data_dir / "marked"`, one file `<id>.json` each, written with `unanswered.store.write_whole`. The id is `new_case_id(now())` and only a text matching `ID_PATTERN` names a file (U9).

- `keep(details, *, answer, chat) -> str | None`: `None` with zero days (nothing is written) and on `OSError`. Before the model is built it passes `answer` and every text of the details through `redact`, walking lists and objects to any depth, keys and values alike, so that a key nested inside a tool call's arguments is masked too.
- `discard(id)`; `get(id) -> KeptAnswer | None` (`None` for a bad id, no file or a file that does not validate; other `OSError` is raised).
- `mark(id, verdict)`: the same verdict again changes nothing; otherwise set `verdict`, `marked_at=now`, `signal=button`, empty `reasons`, clear `taken_back_at`.
- `toggle_reason(id, reason)`: only on a `bad` answer, else unchanged; `marked_at` stays.
- `take_back(id)`: on an unmarked answer unchanged; with zero days unlink the file and return `None`; otherwise clear the mark and set `taken_back_at=now`.
- `mark`, `toggle_reason` and `take_back` return `None` where the answer is not held, log one warning `An answer's mark cannot be kept: <type>` on `OSError` and raise it. `keep` logs `An answer cannot be kept: <type>`.
- `marked()` (only answers with a verdict, by `asked_at`, then `id`), `delete_marked(id) -> bool`, `delete_all_marked()` (also removes `*.tmp` leftovers, never an unmarked answer).
- `tidy()`, never raises: delete an unmarked answer when `now` is past both `kept_at` + 48 h and `taken_back_at` + 24 h, or at once with zero days; delete `*.tmp` older than 48 h (all with zero days); leave a marked answer and a file that cannot be read.
- One module-level `threading.Lock` covers each read-then-write of a mark and each read-then-unlink of `tidy`, so that tidying cannot delete an answer that is being marked.
- `tidied(settings)` is a context manager like `unanswered.store.tidied`: tidy now and every hour.

### Design: command

`cli.py` gets `marked` beside `unanswered`, with `EXIT_UNKNOWN_ANSWER = 2` and lazy imports. It does not tidy first: it shows only marked answers, which age never deletes. `marked/text.py` holds the printed forms, with times in `SPEAKER_TIMEZONE`.

- `homespeaker marked`: one line each, `<id>  <YYYY-MM-DD HH:MM of asked_at>  <verdict>  <reasons, comma separated>`; `No marked answers.` when there is none.
- `show (<id> | --all) [--json]`: without `--json` each field of `shown()` as `name: value` (lists and objects as JSON), an empty line between answers; `--all --json` prints a list (`[]` when none), `<id> --json` the one object.
- `delete (<id> | --all)`.
- An id that no marked answer has: `No marked answer has the id <id>.` on stderr, exit 2, nothing changed.

### Design: outbox and brain

- `OutgoingMessage.details: Details | None = None`, with a wrap field validator that turns a value that does not validate into `None` (OUT-B16). `send(settings, text, *, conversation=None, details=None)`: if writing with details raises `OSError`, write once without them; raise only if that fails too (OUT-B17). No size cap: each tool text is already cut.
- U8: an older bot's model ignores the unknown field and sends the text without buttons; a message of an older program has none. No code is needed.
- `service.py`, late answers: in `_finish`, when the run is pending, `answer is not None` and `case_days > 0`, build the details (`asked_at` from `run.started_ns` in UTC, `way_in` speaker for voice and Telegram otherwise, `question` the incoming text, `earlier` all of `incoming.earlier` for voice and `run.earlier` if any otherwise, `tool_calls=sent_calls(calls, settings)` without the fitting to a line, `model_calls` of the recorder) and pass them through `_send_late` to `outbox.send`. A notice of a failed or cut run has none.
- `service.py`, tasks: `_Ending` gets `answered: bool`. `_end_task` sets it for an answer of a task that was not cancelled; `recover_tasks` sets it where the end was kept, `failed` is `None` and the message is not the `NOT_FINISHED` one. `_settle` passes details when `answered`, `case_days > 0` and `begun` is set: `asked_at=begun`, way `Telegram`, `question` the whole `request`, no `earlier`, `tool_calls` `None` when `ending.tools` is `None` and `sent_calls` of them otherwise, `model_calls=ending.calls` (after a restart they carry no prompts, so `prompts` is empty). Reminders pass no details.

### Design: bot (`src/homespeaker/telegram/buttons.py` and `bot.py`)

`buttons.py` holds the keyboards, the reading of a press and the sending of an answer; `QUOTING_LOGGERS` and `conversation(account)` move there, and `bot.py` imports them.

- Button data, within 64 bytes: `mark:<action>:<id>`, action one of `good`, `bad`, `undo` or a `Reason`. Labels: thumbs `👍` `👎`; marked: one row `👍 Marked good` or `👎 Marked bad` (data: that verdict) and `↩ Take back`; after `bad` two rows of two: `Wrong facts`, `Didn't help`, `Wrong tone`, `Too long`, a chosen one led by `✓ `. An unmarked answer has the thumbs with days above 0 and nothing with zero days.
- `send_answer(send, parts, store, details, chat)`, used by `Chat.answer` and `deliver`. Order: keep first (in a thread), then send, the thumbs on the last part. On any exception of a send, cancellation included, discard and re-raise, so the send fails as it does today. A refusal of the buttons themselves needs no handling of its own: their labels are constants and their data has one fixed form within Telegram's 64 bytes (research note F9), which a test pins for the longest action, so nothing of an answer's text can make Telegram refuse them. A crash between the two leaves an unmarked file that tidying removes. Nothing is kept for an answer without parts.
- `Chat.answer` builds details only for a reply with no failure that is not pending: `asked_at` taken before the ask, way `Telegram`, `question` the message's text, `earlier` `reply.earlier` if any, `tool_calls` `reply.tool_calls` if `reply.every_tool_call` else `None`, `model_calls` of the reply. `deliver` passes `message.details`; `store.keep` itself returns `None` with zero days.
- Presses: a `CallbackQueryHandler` with no pattern. Refused (BTN-B16) before any `await`: the account is not approved, no message, not a private chat, the chat is not the presser's, or the data does not parse; and, after reading, a kept answer of another `chat`. A refused press gets no request at all, not even the reply that ends the progress sign, so a stranger learns nothing; one line at INFO, `Ignored a press of a button that is not allowed`.
- Order (R4): one `asyncio.Lock` per account for presses, apart from the lock of `answer`, taken before the first `await` and held over reading, changing and redrawing.
- Under the lock: `get`; not held: notice `This answer is too old to mark.` and remove the buttons; else apply the action and redraw from what was returned. A `None` from the change is "not held" as well, except after `take_back` with zero days, where the buttons are removed with no notice. A reason on an answer that is not marked bad changes nothing and redraws. On `OSError`: notice `That was not kept. Please try again later.` and redraw from what `get` gives (leave the buttons if it fails too).
- U7, the notice: `query.answer(text, show_alert=True)`; if Telegram refuses that reply (a late press), send the same words to the chat, suppressing `TelegramError`. Every other handled press gets an empty `query.answer()` after the change, its errors suppressed (BTN-B19).
- Redraw: `edit_message_reply_markup(chat_id, message_id, ...)` inside `withheld(*QUOTING_LOGGERS)`. `BadRequest` (buttons already so, message deleted or unchangeable) is ignored; caught first, as it is a kind of `NetworkError`. Another `TelegramError` is tried again after 1, 2 and 5 seconds under the lock, then logged by type.
- `_UPDATES = ["message", "callback_query"]` for `run_polling` and `get_updates`. `list_accounts` takes users from `update.message.from_user` only; its count of 100 keeps counting every update.
- `_QUOTED_FIELD` also matches `callback_query` followed by `:` or `=` (not `callback_query_id`), which covers the fetched update, the application's lines and data that cannot be read.
- `run()` enters `marked.store.tidied(settings)` beside the cases' one (deletes unmarked at start with zero days).
- A step back to an older bot or listing loses presses made meanwhile; no code.
- Tests of the chat go in `tests/test_answer_buttons.py`, with the fake Telegram of `tests/test_telegram_bot.py` extended by presses, `answerCallbackQuery` and `editMessageReplyMarkup`. Order and overlap (R4) are forced with events, never with sleeps. A test that lists what the data folder holds after a bot run now also sees `marked/`.

### Design: documents

`docs/setup-guide.md` gets a part `### Marking answers` under `## The Telegram bot`: the buttons and reasons; sent answers with their questions kept 2 days, marked ones until deleted; the folder `marked/` of the data folder (volume `homelab_gateway_data`); `docker compose --profile telegram exec telegram homespeaker marked` with `show <id>`, `show --all --json`, `delete <id>` and `delete --all`; `SPEAKER_CASE_DAYS=0` turns the buttons off and marked answers stay. The line on `0` under `### Unanswered questions` says so too. Nothing changes in `docker-compose.yml`: `telegram` and `brain` already get the data folder's and `SPEAKER_CASE_DAYS` settings they need.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | An answer of the brain (direct, late, a background task's, at a limit, a question back) has both thumbs under its last part; every other message of the bot has no button, and neither has an outbox message without details | BTN-B1, BTN-B2, OUT-B15 |
| R2 | AC 1, AC 9, AC 10 | An answer is kept when it is sent; where it cannot be kept, or `SPEAKER_CASE_DAYS` is 0, it is sent whole without buttons; where Telegram does not take it, nothing stays kept; a failed write logs one warning with the error's type only | BTN-B3, BTN-B4, BTN-B5, MARK-B22, MARK-B24, MARK-B34 |
| R3 | AC 2, AC 3 | A press marks the answer good or bad and shows the mark with a take-back, after a thumbs-down with the four reasons; a reason toggles; a take-back shows the thumbs, or with zero days deletes the answer and removes the buttons; no new message and no model call | BTN-B6, BTN-B7, BTN-B8, BTN-B9, BTN-B10, BTN-B11, BTN-B12, BTN-B13, MARK-B14, MARK-B15, MARK-B16, MARK-B23 |
| R4 | AC 3, AC 11 | Quick presses are kept and shown in their order, and no press waits for an answer being made in the chat | BTN-B14, BTN-B15 |
| R5 | AC 4, AC 13 | A press of an account that is not approved, from a group, under another chat's answer or with unknown data changes nothing, sends nothing, and is logged without words or numbers | BTN-B16, BTN-B17, TGB-B12 |
| R6 | AC 5 | The bot and `--list-accounts` ask Telegram for messages and presses; a press works after a restart and one made while the bot was stopped is done, also where Telegram takes no reply to it | BTN-B18, BTN-B19, TGB-B48 |
| R7 | AC 6 | A press under an answer that is not kept gets the notice that it is too old to mark, and its buttons go away | BTN-B20, BTN-B21 |
| R8 | AC 10 | A press that cannot be kept is told so, and the buttons show what is kept | BTN-B22, BTN-B23, MARK-B24 |
| R9 | AC 7 | A kept answer holds the fields of criterion 7 under the names and kinds of a report's run, `tool_calls` null where not all are known, and `result_cut` true where the kept result is shortened: the store keeps at most one character less of a result than a reply holds, so a result that a reply cut always says so | MARK-B6, MARK-B7, MARK-B8, MARK-B9, MARK-B10, MARK-B11, MARK-B12, MARK-B13, MARK-B17, BREC-B35 |
| R10 | AC 1, AC 7 | The brain leaves the details with a late answer and with a task's answer while `SPEAKER_CASE_DAYS` is above 0, after a restart with null `tool_calls` and no prompts; the outbox keeps them as an optional part and never loses or holds back a text because of them | BASK-B25, BTASK-B32, BTASK-B33, OUT-B1, OUT-B16, OUT-B17 |
| R11 | AC 8 | One file for each answer in the data folder, for its user only, written whole or not at all, keys masked in every text it holds, those nested in tool arguments included, no account number but in what names the chat, its words nowhere else | MARK-B1, MARK-B2, MARK-B3, MARK-B4, MARK-B5, MARK-B25 |
| R12 | AC 9 | While the bot runs an unmarked answer goes within a day after its 48 hours (and at least 24 hours after a take-back), a marked one never by age, and with zero days the unmarked go at the bot's start | MARK-B18, MARK-B19, MARK-B20, MARK-B21 |
| R13 | AC 12 | `homespeaker marked` lists, `show` prints (also all as JSON) and `delete` removes marked answers only; an unknown id gives a message and exit code 2 | MARK-B26, MARK-B27, MARK-B28, MARK-B29, MARK-B30, MARK-B31, MARK-B32 |
| R14 | AC 13 | No line of the Telegram library quotes a pressed message or a message whose buttons change, at any level, and no line above DEBUG holds a word or number of a press | BTN-B24, CFG-B8, TGB-B12 |
| R15 | AC 14 | `--list-accounts` lists only accounts that sent a message, counts waiting presses among its 100 and takes nothing away | TGB-B15, TGB-B33, TGB-B37, TGB-B38 |
| R16 | AC 15 | The setup guide says what the buttons do, what is kept, for how long, where, how to list and delete it and how to turn the buttons off | MARK-B33 |

## 2. Phases

### Phase 1: The store of kept answers

Goal: `homespeaker.marked` keeps, marks, takes back, deletes and tidies answers as R9, R11 and R12 say, and builds their details from tool calls and model calls, saying which results it shortened (design "Store").
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R9 | `tests/test_marked_answers.py` | MARK-AC4, MARK-AC5, MARK-AC6, MARK-AC7, MARK-AC10, AC 7 | New file, its first line naming `marked-answers.spec.md`. Test `details_of`, `keep`, `get` and `shown()` for written, spoken and task answers: id, times with zone, way in, question, whole answer, null `spoken`, `earlier` in order or empty, `tool_calls` null or empty or filled, `result_cut` for results one under, at and over `REPLY_TEXT_CHARS`, `prompts` (versions joined, added lines left out), `models` once each, and the report's names with no `passed`, `seconds`, `error` or `failures`. Tag tests with the spec ids and `AC 7` | ✓ 2026-12-24 |
| 1.2 | test | R11 | `tests/test_marked_answers.py` | MARK-AC2, MARK-AC3, AC 8 | Files in `marked/` of the data folder are one for each answer, mode 0600 also after a mark; a disk that fails at writing or renaming leaves no new file and the old one unchanged; a set key in the question, the answer and nested tool arguments (keys and values) is `**********`; the account number stands only in `chat`; a bad id names no file. Tag `AC 8` | ✓ 2026-12-24 |
| 1.3 | test | R2, R3, R8, R12 | `tests/test_marked_answers.py` | MARK-AC8, MARK-AC9, MARK-AC11, MARK-AC12, MARK-AC13, MARK-AC14, MARK-AC15, MARK-AC21, AC 9 | With a set clock: `mark`, `toggle_reason` and `take_back` (verdict, `marked_at` unmoved by a reason, fixed reason order, none on a good mark, deletion with zero days, `None` where not held); `tidy` at 47 and 49 hours, 23 hours and 2 days after a take-back, a year-old mark, zero days and old `*.tmp`; `tidied` tidies at entry and again after its period (short period, forced with an event); a failed write logs one warning with the error's type and no word; no line at DEBUG holds a word. Tag `AC 9` | ✓ 2026-12-24 |
| 1.4 | code | R9 | `src/homespeaker/records.py` | | Add `prompts_of(calls: Sequence[ModelCall \| FailedModelCall]) -> dict[str, str]`, moved from `_prompts_of` of `tracing.py` with its behaviour: added lines left out, several versions joined by a comma. No test names `_prompts_of` | ✓ 2026-12-24 |
| 1.5 | code | R9 | `src/homespeaker/tracing.py` | | Remove `_prompts_of` and use `records.prompts_of` for the trace's `prompts` | ✓ 2026-12-24 |
| 1.6 | code | R9 | `src/homespeaker/brain/messages.py` | | Define `REPLY_TEXT_CHARS = 2000`, the most of an argument, a result or a text of the memory that a reply holds | ✓ 2026-12-24 |
| 1.7 | code | R9 | `src/homespeaker/brain/reply_parts.py` | | Import `REPLY_TEXT_CHARS` from `brain/messages.py` in place of defining it | ✓ 2026-12-24 |
| 1.8 | code | R9 | `src/homespeaker/marked/__init__.py` | | New package with a docstring naming `marked-answers.spec.md`; it imports nothing of Telegram | ✓ 2026-12-24 |
| 1.9 | code | R9, R11 | `src/homespeaker/marked/answers.py` | | New: `Verdict`, `Signal`, `Reason`, `KeptToolCall`, `Details`, `KeptAnswer` with `shown()` and `repr=False` on words and chat, `KEPT_RESULT_CHARS = REPLY_TEXT_CHARS - 1`, and `details_of` as design "Store" says | ✓ 2026-12-24 |
| 1.10 | code | R2, R3, R8, R11, R12 | `src/homespeaker/marked/store.py` | | New `AnswerStore` (`keep`, `discard`, `get`, `mark`, `toggle_reason`, `take_back`, `marked`, `delete_marked`, `delete_all_marked`, `tidy`) and `tidied`, with `write_whole`, `new_case_id`, `ID_PATTERN`, `redact` over every text and key, one module lock and the warnings of design "Store" | ✓ 2026-12-24 |

### Phase 2: The command `homespeaker marked`

Goal: the marked answers are listed, shown and deleted from the command line (R13; design "Command").
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R11, R13 | `tests/test_marked_answers.py` | MARK-AC1, MARK-AC16, MARK-AC17, MARK-AC18, MARK-AC19, AC 12 | Through `cli.main(["marked", …])`: the listing's lines with id, local time, verdict and reasons and no word; `No marked answers.`; `show <id>`, `show <id> --json`, `show --all`, `show --all --json` (also `[]`) without unmarked answers; `delete <id>` and `delete --all` leave unmarked ones; an unknown or unmarked id prints the message on stderr, exits 2 and changes nothing; no form of `unanswered` lists a marked answer. Tag `AC 12` | ✓ 2026-12-24 |
| 2.2 | code | R13 | `src/homespeaker/marked/text.py` | | New: the listing line and the `name: value` form of `shown()` (lists and objects as JSON, an empty line between answers), times in the given zone | ✓ 2026-12-24 |
| 2.3 | code | R13 | `src/homespeaker/cli.py` | | Add the `marked` command with `show (<id> \| --all) [--json]` and `delete (<id> \| --all)`, `EXIT_UNKNOWN_ANSWER = 2`, lazy imports and no tidying first | ✓ 2026-12-24 |

### Phase 3: Details travel with late answers

Goal: the outbox keeps the optional details and the brain leaves them with late answers and with tasks' answers (R10; design "Outbox and brain"). The fixed signature of the two `outbox.send` wrappers in `tests/test_brain_tasks.py` (`held_send`, `counted`) takes `details`.
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R10 | `tests/test_outbox.py` | OUT-AC1, OUT-AC18, OUT-AC19, AC 1 | Details passed by name wait with the message; a waiting file whose details do not validate is read with its text and `details` null and is not dropped; where the write with details raises `OSError` and the one without does not, `send` returns and the message waits without them; where both fail it raises and leaves no file | ✓ 2026-12-24 | |
| 3.2 | test | R10 | `tests/test_brain_tasks.py` | BTASK-AC7 | Give the wrappers `held_send` and `counted` a `details` argument, passed by name to the real `send`, so that they take the new signature | ✓ 2026-12-24 | A cancel of an ended task and the tries to leave a task's message go as before |
| 3.3 | test | R10 | `tests/test_brain_tasks.py` | BTASK-AC22, BTASK-AC23, AC 7 | A task's answer waits with details (whole request as question, whole message as answer, no `earlier`, its tool calls); a failed task's message, a cut one and every message with `SPEAKER_CASE_DAYS=0` hold none; after a restart `tool_calls` is null and `prompts` empty. Tag `AC 7` | ✓ 2026-12-24 | |
| 3.4 | test | R10 | `tests/test_brain_service.py` | BASK-AC23, AC 1 | A late answer of a typed and of a spoken question waits with details (`asked_at`, `way_in`, `earlier`, tool calls, `spoken` null); the notice of a failed or cut run, every late answer with `SPEAKER_CASE_DAYS=0` and a reminder wait without. Tag `AC 1` | ✓ 2026-12-24 | |
| 3.5 | code | R10 | `src/homespeaker/outbox.py` | | Add `OutgoingMessage.details: Details \| None = None` with a wrap validator that gives `None` for what does not validate, and `send(..., details=None)` that writes once more without details after an `OSError` | ✓ 2026-12-24 | |
| 3.6 | code | R10 | `src/homespeaker/brain/service.py` | | Late answers: in `_finish` build the details with `details_of` for a pending run with an answer and `case_days > 0`, and pass them through `_send_late` to `outbox.send`, as design "Outbox and brain" says | ✓ 2026-12-24 | |
| 3.7 | code | R10 | `src/homespeaker/brain/service.py` | | Tasks: add `_Ending.answered`, set in `_end_task` and `recover_tasks`, and have `_settle` pass details when `answered`, `case_days > 0` and `begun` is set, `tool_calls` `None` when `ending.tools` is `None` | ✓ 2026-12-24 | |

### Phase 4: Buttons and presses in the bot

Goal: answers are sent with thumbs and presses are handled (R1 to R8, R14, R15; design "Bot"). The two expectations of `["message"]` in `tests/test_telegram_bot.py` name both kinds.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R3 | `tests/test_telegram_bot.py` | TGB-AC2 | Extend `FakeTelegram` with press updates, `answerCallbackQuery` and `editMessageReplyMarkup`, both recorded and each able to be refused, and keep the buttons of each send | ✓ 2026-12-24 | The chat's existing tests pass as they did |
| 4.2 | test | R6 | `tests/test_telegram_bot.py` | TGB-AC52, AC 14 | The two expectations of `["message"]` for `allowed_updates` become `["message", "callback_query"]`; `--list-accounts` asks for both, and a press made before or after it still waits | ✓ 2026-12-24 | |
| 4.3 | test | R15 | `tests/test_telegram_bot.py` | TGB-AC32, TGB-AC39, TGB-AC40, TGB-AC51, AC 14 | A waiting press lists no account and alone gives the line that nobody wrote; 99 messages and a press give the line that accounts may be missing; all stay waiting. Tag `AC 14` | ✓ 2026-12-24 | |
| 4.4 | test | R1, R2 | `tests/test_answer_buttons.py` | BTN-AC1, BTN-AC2, BTN-AC3, BTN-AC4, OUT-AC17, OUT-AC18, MARK-AC21, AC 1, AC 10 | New file, its first line naming `answer-buttons.spec.md`. Thumbs under the last part of a direct, long, late, task, limit and question-back answer only; none under the other messages or an outbox message without readable details; none with a store that cannot write or with zero days (one warning); a refused part, or a cancelled send, leaves nothing kept; every answer sent is kept before a press; the longest button data is within 64 bytes. Tag `AC 1`, `AC 10` | ✓ 2026-12-24 | |
| 4.5 | test | R3, R7, R8 | `tests/test_answer_buttons.py` | BTN-AC5, BTN-AC6, BTN-AC7, BTN-AC8, BTN-AC13, BTN-AC14, AC 2, AC 3, AC 6, AC 10 | Presses mark, show the labels of design "Bot", toggle reasons and take back (also with zero days), send no message and no model request; an answer not held gets the notice and loses its buttons; a store that cannot be written tells the person, also by a chat message where the reply is refused, and the buttons show what is kept; a redraw refused with `BadRequest` is ignored and another error is tried again (delays patched). Tag `AC 2`, `AC 3`, `AC 6`, `AC 10` | ✓ 2026-12-24 | |
| 4.6 | test | R4 | `tests/test_answer_buttons.py` | BTN-AC9, BTN-AC10, AC 3, AC 11 | Several presses made before a redraw are applied in order, and a press is shown while the brain holds an answer of the same chat; both orders forced with events, never sleeps. Tag `AC 3`, `AC 11` | ✓ 2026-12-24 | |
| 4.7 | test | R5, R14 | `tests/test_answer_buttons.py` | BTN-AC11, BTN-AC15, TGB-AC11, TGB-AC31, AC 4, AC 13 | A press of a stranger, from a group, under another chat's answer, without a message or with unknown data gets no request at all and one INFO line without words or numbers; no line above DEBUG holds a word of a press; at DEBUG presses, redraws and unreadable press data leave no line with a word of question or answer. Tag `AC 4`, `AC 13` | ✓ 2026-12-24 | |
| 4.8 | test | R6, R12 | `tests/test_answer_buttons.py` | BTN-AC12, MARK-AC13, MARK-AC14, AC 5, AC 9 | A press under an answer of an earlier bot run marks it; a waiting press is done at start also when its reply is refused; a start with zero days deletes the unmarked and keeps the marked; a start with 1 day keeps an old mark. Tag `AC 5`, `AC 9` | ✓ 2026-12-24 | |
| 4.9 | code | R1, R2, R14 | `src/homespeaker/telegram/buttons.py` | | New: button data and labels, keyboards, the reading of a press, `send_answer(send, parts, store, details, chat)` that keeps first and discards on any exception, `QUOTING_LOGGERS` and `conversation(account)` | ✓ 2026-12-24 | |
| 4.10 | code | R3, R4, R5, R7, R8 | `src/homespeaker/telegram/buttons.py` | | The press handler: refusals before any `await` and for another chat's answer, one lock per account, apply, notices, redraw with retries inside `withheld`, as design "Bot" says | ✓ 2026-12-24 | |
| 4.11 | code | R1, R2, R9 | `src/homespeaker/telegram/bot.py` | | `Chat.answer` and `deliver` send through `send_answer`, with details only for a reply without failure that is not pending or a message that holds them; import `QUOTING_LOGGERS` and `conversation` from `buttons.py` | ✓ 2026-12-24 | |
| 4.12 | code | R4, R6, R15 | `src/homespeaker/telegram/bot.py` | | Add the `CallbackQueryHandler` without a pattern, `_UPDATES = ["message", "callback_query"]`, and have `list_accounts` take users from `update.message.from_user` only | ✓ 2026-12-24 | |
| 4.13 | code | R14 | `src/homespeaker/telegram/bot.py` | | `_QUOTED_FIELD` also matches `callback_query` followed by `:` or `=`, not `callback_query_id` | ✓ 2026-12-24 | |
| 4.14 | code | R12 | `src/homespeaker/telegram/bot.py` | | `run()` enters `marked.store.tidied(settings)` beside the cases' one | ✓ 2026-12-24 | |

### Phase 5: The setup guide and the research notes

Goal: the documents under section 4 say what the program does (R16; design "Documents").
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | test | R16 | `tests/test_marked_answers.py` | MARK-AC20, AC 15 | The part `### Marking answers` of `docs/setup-guide.md` names the two buttons and reasons, the 2 days, until deleted, `marked/` and the volume, the forms that list, show and delete, and `SPEAKER_CASE_DAYS=0`. Tag `AC 15` | ✓ 2026-12-24 |
| 5.2 | docs | R16 | `docs/setup-guide.md` | | Add `### Marking answers` under `## The Telegram bot` as design "Documents" says, and have the line on `0` under `### Unanswered questions` say that the buttons are off and marked answers stay | ✓ 2026-12-24 |
| 5.3 | docs | R6 | `docs/research/telegram-button-presses.rsrch.md` | | Rewrite F1 to say that `run_polling` and `get_updates` are given `message` and `callback_query`, with no line numbers that the change moves | ✓ 2026-12-24 |
| 5.4 | docs | R14 | `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md` | | Rewrite F10 to say that the filter also drops a record that holds `callback_query`, and that the change of buttons is made with the quoting loggers withheld | ✓ 2026-12-24 |
| 5.5 | docs | R6, R15 | `docs/research/telegram-polling-across-restarts.rsrch.md` | | Rewrite the sentence of F4 to say that the bot and the listing ask for `message` and `callback_query`, neither of which is an edit | ✓ 2026-12-24 |

## 3. Verification

- `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py`
- `uv run pytest tests/test_telegram_bot.py tests/test_outbox.py tests/test_brain_tasks.py tests/test_brain_service.py tests/test_brain_reply.py tests/test_cli.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_answer_buttons.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 2 | `tests/test_answer_buttons.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 3 | `tests/test_answer_buttons.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 4 | `tests/test_answer_buttons.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 5 | `tests/test_answer_buttons.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 6 | `tests/test_answer_buttons.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 7 | `tests/test_marked_answers.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 8 | `tests/test_marked_answers.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 9 | `tests/test_marked_answers.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 10 | `tests/test_answer_buttons.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 11 | `tests/test_answer_buttons.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 12 | `tests/test_marked_answers.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 13 | `tests/test_answer_buttons.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |
| AC 14 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py tests/test_outbox.py tests/test_brain_tasks.py tests/test_brain_service.py tests/test_brain_reply.py tests/test_cli.py` |
| AC 15 | `tests/test_marked_answers.py` | `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py` |

## 4. Docs to update

- `docs/setup-guide.md`: it does not yet say anything of the buttons or the marked answers, and its sentence on `SPEAKER_CASE_DAYS=0` leaves out that marked answers stay
- `docs/research/telegram-button-presses.rsrch.md`: F1 says that the bot asks for `message` only
- `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md`: F10 says that a line about a press passes the program's filter
- `docs/research/telegram-polling-across-restarts.rsrch.md`: its finding on edits says that the bot and the listing ask for `message` only
