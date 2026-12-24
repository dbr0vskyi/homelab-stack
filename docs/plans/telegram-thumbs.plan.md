---
task: telegram-thumbs
complexity: complex
status: planned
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

### Phase 2: The command `homespeaker marked`

Goal: the marked answers are listed, shown and deleted from the command line (R13; design "Command").
Weight: light

### Phase 3: Details travel with late answers

Goal: the outbox keeps the optional details and the brain leaves them with late answers and with tasks' answers (R10; design "Outbox and brain"). The fixed signature of the two `outbox.send` wrappers in `tests/test_brain_tasks.py` (`held_send`, `counted`) takes `details`.
Weight: heavy (large-context)

### Phase 4: Buttons and presses in the bot

Goal: answers are sent with thumbs and presses are handled (R1 to R8, R14, R15; design "Bot"). The two expectations of `["message"]` in `tests/test_telegram_bot.py` name both kinds.
Weight: heavy (many-tests)

### Phase 5: The setup guide and the research notes

Goal: the documents under section 4 say what the program does (R16; design "Documents").
Weight: light

## 3. Verification

- `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py`
- `uv run pytest tests/test_telegram_bot.py tests/test_outbox.py tests/test_brain_tasks.py tests/test_brain_service.py tests/test_brain_reply.py tests/test_cli.py`
- `make check`

## 4. Docs to update

- `docs/setup-guide.md`: it does not yet say anything of the buttons or the marked answers, and its sentence on `SPEAKER_CASE_DAYS=0` leaves out that marked answers stay
- `docs/research/telegram-button-presses.rsrch.md`: F1 says that the bot asks for `message` only
- `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md`: F10 says that a line about a press passes the program's filter
- `docs/research/telegram-polling-across-restarts.rsrch.md`: its finding on edits says that the bot and the listing ask for `message` only
