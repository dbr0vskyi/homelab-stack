---
task: telegram-thumbs-fixes
complexity: complex
status: in-progress
specs: [docs/specs/answer-buttons.spec.md, docs/specs/marked-answers.spec.md, docs/specs/outbox.spec.md, docs/specs/settings.spec.md, docs/specs/telegram-bot.spec.md]
---

# Plan: fixes to the thumbs under an answer

## 0. Hand-off

- Triage note: `docs/tasks/telegram-thumbs-fixes.triage.md`; discovery hand-off: `docs/tasks/telegram-thumbs-fixes.handoff.md`
- Specs read: `docs/specs/answer-buttons.spec.md`, `docs/specs/marked-answers.spec.md`, `docs/specs/outbox.spec.md`, `docs/specs/settings.spec.md`; `docs/specs/telegram-bot.spec.md` (TGB-B21, TGB-B37, TGB-B39, TGB-B40)
- Opened beyond the reading list: `tempergraph.commands.json` and `Makefile` (the commands), `src/homespeaker/marked/answers.py` and a search for `Carried` in `src/homespeaker/records.py` (what criterion 4 hands on), `docs/research/telegram-button-presses.rsrch.md` (the heading of F1 is true already), finding 7 of `docs/tasks/telegram-thumbs.review.md` (criterion 6), and searches of `tests/` for tests that list the requests to Telegram; `tests/test_settings.py` (the test of row 4.4, named by the reason the run came back)
- The reason the run came back, both points met by the tests as they are: the test of the CFG-B8 wording names AC 6 and no CFG-AC8 (row 4.4), and the late-answer test of BTN-AC4 asserts that nothing is kept after each refused try, so it fails without the discard at 429 (row 1.2)
- Why this design: each fix stays where its rule lives today (`send_answer` and the presses in `telegram/buttons.py`, the start in `telegram/bot.py`, the files in `marked/store.py`), with the library's own polling unchanged. A wait that Telegram asks for moves into a task of its own, so that the common path without a wait behaves as now
- Change in a `.claude/` file: none
- Rows with an empty Completed cell: their changes are in the files already; check each against its Change cell and mark it. Assertions that go beyond a row (code report, Deviations) stay. A row has no mark where its file changed after the marking commit, or may have: the marks left are on rows 1.10, 4.5 and 4.6

**Design: the deletion at a start (R1, R2)**

- In `post_init`, before the library polls and so before anything is fetched, the bot asks `bot.get_webhook_info()` for `pending_update_count`, the number of updates that waited. It asks until it gets an answer: on a `TelegramError` it logs `Telegram: <type of the error>`, sleeps `_ASK_AGAIN_SECONDS` (a module constant of 5.0 in `bot.py`) and asks again; `InvalidToken` is raised on
- A small class `Backlog` in `bot.py` holds the number still to come and an `asyncio.Event` `fetched`: `expect(count)` sets the event at once for 0, and its handler method counts one down for each update and sets the event at 0. `Chat` owns it and registers it with `TypeHandler(Update, ...)` in `group=-1`, so it sees every update before the handler that does the work. Updates come oldest first, so the first `count` of them are the ones that waited, also when there are more than 100
- `Presses` gets a method that waits until the presses dispatched so far are done: it takes each chat's lock once and lets it go. An `asyncio.Lock` serves in the order of asking, and a press asks for its lock with nothing awaited before
- A task in the list `background` of `build` waits for `fetched`, then for those presses, then runs `AnswerStore(settings).tidy` in `asyncio.to_thread`. `tidy` already deletes exactly what MARK-B35 names
- The hour of MARK-B36 and the hourly pass are the thread of `tidied` in `store.py` as it is: it runs apart from the event loop, so it needs no Telegram. Only its docstring changes. With 0 days the deletion at once stays (MARK-B21)

**Design: changing buttons (R3, R4, R5)**

- A class `Redraws` in `buttons.py`, owned by `Presses`, replaces the function `_redraw`. Every place that changed buttons calls it with the message and the answer's id only; the markup is made from what the store holds at each try (`None` when it holds nothing, else `_keyboard`). A read that raises `OSError` leaves the buttons as they are
- One try loop: `BadRequest` ends it quietly; `RetryAfter` returns the seconds to the caller; any other `TelegramError` takes the next of `iter(_REDRAW_WAITS)`, sleeps it and tries again, and with none left logs today's warning. `RetryAfter` neither uses up nor restarts these 1, 2 and 5 seconds: the iterator belongs to one change and is passed on across a wait
- `show`: when a change of this message (chat and message number) already waits, it only notes that the message was pressed and returns. Otherwise it runs the try loop inline, under the chat's lock as now; when that returns seconds it starts one task for the message with `asyncio.create_task` (not the application's `create_task`, which a stop waits for), keeps it in a dict and returns, so the lock and the handler are free
- That task sleeps the seconds, returns if the bot is stopping (`context.application.updater.running` is false), clears the note of a press just before each read, and runs the try loop. A new `RetryAfter` sleeps again. When a press was noted while a change was under way, it changes once more, with fresh 1, 2, 5 waits. It removes itself from the dict at its end, with nothing awaited between the last check and the removal
- Each call of `edit_message_reply_markup` is inside `with withheld(*QUOTING_LOGGERS)`, in the try loop itself, so the task is covered too (BTN-B24)
- `retry_after` is an `int`, `float` or `timedelta`, and reading it warns: read it inside `warnings.catch_warnings()` with `PTBDeprecationWarning` (`telegram.warnings`) ignored, and turn a `timedelta` into seconds. Comment why
- All sleeps of the changes go through a module name `_sleep = asyncio.sleep`, which tests replace; `_REDRAW_WAITS` keeps its name
- `Presses.close()` cancels the waiting tasks and gathers them; `stop` in `bot.py` calls it

**Design: the send (R6, R7)**

- `send_answer` discards only on a refusal that no earlier try outlived: a refusal is a tuple `_REFUSALS` of `BadRequest`, `ChatMigrated`, `Conflict`, `Forbidden`, `InvalidToken` and `RetryAfter`. Every other end, a time-out, another `NetworkError`, a cancel, keeps the answer and raises as now
- One kept answer for each message of the outbox: `_deliver_always` keeps a dict from the file's name to an id (`new_case_id(utc_now())`) beside `held`, `deliver` takes it, passes the id to `send_answer(..., answer_id=...)` and drops the entry when it removes the file. A bot that restarts starts a new id
- `AnswerStore.keep(..., answer_id: str | None = None)` writes under that id with `kept_at` now, so the 2 days start at the latest try; it leaves a marked answer of that id untouched and gives the id; it reads and writes under `_lock`
- `send_answer` asks a new `AnswerStore.holds(answer_id)` before it keeps: an answer that an earlier try left is not discarded when this try is refused, as it may have arrived (BTN-B32)

**Design: the texts and the documents (R8 to R11)**

- Comment at `_message`: `(a `MessageHandler` gets a message, and `_UPDATES` asks for no edit)`. The listing's line says `Telegram gives at most 100 waiting updates, messages and presses of buttons together.` in place of `at most 100 waiting messages`, and keeps `may miss accounts`
- CFG-B8: this step could not read git. The code step runs `git log -p -- docs/specs/settings.spec.md`, takes the sentence as it was before the first task added BTN-B24 to it, adds only `, or that would quote a pressed or changed message (BTN-B24),` in the list of the Telegram library's lines, and changes nothing else. Where the file holds that already, the row is marked and the code report says so
- The warning of OUT-B18 and the `prompts` and `models` of MARK-B12 and MARK-B13 need no source change; rows 4.1 and 4.6 are their tests

**Tests (for the rows)** Every wait and order is forced by an event, never by a short sleep; `FakeTelegram.done` says when the bot may stop.

- Shared fake (`tests/test_telegram_bot.py`): answers `getWebhookInfo` with `url` empty, `has_custom_certificate` false and `pending_update_count` the number of waiting updates; a 429 of `edit_errors` carries `retry_after` (an attribute, 30); a way for a send to arrive and then raise `TimedOut`. The two sets of request names that a test allows (line 432 there, `LOOKING` in `tests/test_answer_buttons.py`) gain `getWebhookInfo`
- Send (`tests/test_answer_buttons.py`): the two BTN-AC4 tests refuse with the codes of BTN-B5, not with a 500; the late one also asserts that nothing is kept after each refused try, as all tries of a message share one answer id and the end state is the same without the discard. The cancelled send keeps (BTN-AC16). Add: each class of `_REFUSALS` discards; time-out with arrival (a later press marks), lost connection, server error on the first of two parts; a late answer that times out and then succeeds, one kept answer and both messages' thumbs mark it; a refusal after a time-out keeps it
- Waits (same file): a stand-in for `_sleep` records the seconds and lasts until the test ends it. The retry test records `[1.0, 2.0, 5.0]` and one warning (BTN-AC17), no warning for 400 (BTN-AC18), and 500, 429, 500, 500, 500 gives 5 tries and waits 1, 30, 2, 5. BTN-AC19: one change after the wait, two waits in a row, a take-back with 0 days, an unknown id, a press while the late change is under way. BTN-AC20: during the wait a press on the same answer, one of account 1002, a question and an outbox message all go through. BTN-AC21: SIGTERM during the wait; and a wait that ends while the stop still waits for a question, with no further change
- Start (same file): MARK-AC22 with an old, a 47 hour old, a marked and a just taken-back answer, `done` waiting for the old one to go; a waiting press on a 50 hour old answer whose marking is held until a deletion ran or 0.5 seconds (BTN-AC12); 101 waiting presses, the second `getUpdates` held in the same way; a first `getWebhookInfo` that fails; MARK-AC23 with `TIDY_SECONDS` small and Telegram out of reach while the old file exists. With 0 days a waiting press is told that it is too old (MARK-AC14, guards behaviour that stays)
- Criterion 4: a `FakeBrain` reply whose `model_calls` carry `Carried` prompts and two models; assert `prompts` and `models` of the kept answer (MARK-AC7; passes today, guards the hand-over)
- Criterion 5: the listing's test also asserts that the line names presses of buttons. Criterion 6: a test in `tests/test_settings.py` reads CFG-B8 and pins its wording (AC 6; guard). It carries no spec criterion: CFG-AC8 is about which lines are written, which `tests/test_logs.py` proves and this run does not change. Criterion 7: the warning's test in `tests/test_outbox.py` gains `OUT-AC20` (guard)

**Left to the plan and notes of the review**

- U4 ("soon"): in the same run, right after the waiting presses; R1. U5: R10
- CFG-B8 is longer than 500 characters: criterion 6 outranks that rule; R10
- How a start learns that the presses are done: the count above, which waits neither for the questions under way nor for a long poll; R1
- A bot that restarts more often than hourly while Telegram is out of reach deletes nothing: MARK-B35 and MARK-B36 state when each deletion happens; no code
- `_redraw` under the lock, a change made from what is kept, `withheld` in a task, the count of retries, `retry_after`: R3 to R5 above
- Buttons stay as they were after a crash or a kill during a wait: BTN-B31 covers SIGTERM; no code
- Tries of an outbox message: one kept answer while the bot runs, R7
- A discard that fails (a disk that refuses the delete): the deletion of old answers takes the answer (MARK-B18), and a later try of the same message takes it for one that may have arrived. No behaviour asks for more; no code
- The setup guide: R7, under Docs to update. Criterion 4 fakes: R8. Criterion 5: R9. The tests that pin old behaviour: listed above
- BTN-B32 and MARK-B34 sit close: one mechanism serves both, no spec edit

**Left to the plan by the hand-off**

- BTN-B5, BTN-B32, BTN-AC4, BTN-AC16, MARK-B34 and MARK-AC21 as they read now: R6 and R7, rows 1.2 to 1.8; no further row
- U4 and U5: R1 and R10, above
- An update that Telegram drops between the count and the first fetch: the start's deletion then waits for the next update, or the hourly pass (MARK-B36) takes the old answers; a later start counts anew. It takes an update that turns 24 hours old (research, `telegram-polling-across-restarts`) between two requests made one after the other. The count stays, as it leaves the library's polling unchanged; no row
- A restart between a try that ended with no word and the next try keeps the answer under a second id: both may have arrived, so both are kept (BTN-B32, MARK-B34) and deleted as unmarked ones (MARK-B18). No behaviour asks for one id across runs; no row
- A late answer marked between two tries: the next message has the two thumbs (BTN-B1), and a press on one is kept and shown (BTN-B14). No behaviour asks a new message to show an earlier mark; no row
- Telegram out of reach for a bot that restarts more often than hourly: MARK-B35 and MARK-B36 state when each deletion happens; no row
- A crash or a kill during a wait, and a discard that fails: above; no row
- Reach: `logs.py` and `marked/answers.py` are used as they are; `cli.py` needs no change, as `run` and `list_accounts` keep their signatures; the tests named there are those of rows 1.2 to 4.6

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | At a start, unmarked answers past their time are deleted once the presses that waited are done; such a press marks its answer, a marked answer stays, and 0 days is as before | MARK-B35, MARK-B21, BTN-B19, MARK-AC22, MARK-AC14, BTN-AC12 |
| R2 | AC 1 | An hour after a start, and hourly from then, the deletion runs also without Telegram | MARK-B36, MARK-B18, MARK-AC23, MARK-AC11 |
| R3 | AC 2 | A failed change of buttons is retried after 1, 2 and 5 seconds and then warned about once; a bad request is let be | BTN-B25, BTN-B26, BTN-B27, BTN-AC17, BTN-AC18 |
| R4 | AC 2 | A change of buttons waits as long as Telegram asks and then shows what is kept, once | BTN-B28, BTN-B29, BTN-B14, BTN-AC19 |
| R5 | AC 2 | A wait holds up no press, question, message or stop, the kept mark is right, and no library line quotes the message | BTN-B30, BTN-B31, BTN-B24, BTN-AC20, BTN-AC21 |
| R6 | AC 3 | An answer that Telegram refuses at every try keeps nothing | BTN-B5, BTN-AC4 |
| R7 | AC 3 | An answer that may have arrived stays kept, also where a later try is refused, is deleted like any unmarked one, and the setup guide says so | BTN-B5, BTN-B32, MARK-B34, MARK-B18, MARK-B33, BTN-AC16, MARK-AC21, MARK-AC20 |
| R8 | AC 4 | A test through the bot proves the prompts and models of a kept answer | MARK-B12, MARK-B13, MARK-AC7 |
| R9 | AC 5 | The comment and the listing's line in `bot.py` and the research heading are true | TGB-B37, TGB-AC39 |
| R10 | AC 6 | CFG-B8 has its earlier wording with only the BTN-B24 lines added | CFG-B8 |
| R11 | AC 7 | The warning for a message kept without its details has its behaviour and a test | OUT-B18, OUT-AC20 |

## 2. Phases

### Phase 1: An answer that may have arrived

Goal: only an answer that Telegram refused at every try is discarded, each message of the outbox has one kept answer across its tries, and the setup guide says what is kept (R6, R7).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R7 | `tests/test_telegram_bot.py` | BTN-AC16 | `FakeTelegram` gets a set `timing_out` of sends, counted from 1, that are taken (kept in `calls`, `sent_buttons` and `shown` as any send) and then raise `telegram.error.TimedOut` | ✓ 2026-12-24 | The existing tests of the shared fake behave as before |
| 1.2 | test | R6 | `tests/test_answer_buttons.py` | BTN-AC4 | `test_an_answer_with_a_refused_part_is_not_kept` refuses the second part through `answer_for`, parametrized over the codes 400, 401, 403, 404, 409 and 429, and no file is left. `test_a_late_answer_that_is_not_taken_is_kept_only_once_it_is` refuses with 429 twice through `answer_for` and then takes the message. It adds a `logging.Handler` to `logging.getLogger(bot.__name__)`, removed in a `finally`, whose `emit` records `files()` for each message that starts `A message is not delivered yet`; that line is logged after a try has ended and before the next one begins. It asserts that the record is `[[], []]` (nothing kept after either refused try), then 3 send attempts and one kept answer under the thumbs. With the discard of `send_answer` not applied to `RetryAfter` the record holds a file and the test fails. Comments name BTN-AC4 and AC 3 | ✓ 2026-12-24 | A refused answer keeps nothing |
| 1.3 | test | R7 | `tests/test_answer_buttons.py` | BTN-AC16 | `test_a_cancelled_send_keeps_nothing` becomes a test that a cancelled `send_answer` leaves one kept answer. New tests through the bot, with made-up words: a reply that arrives and times out (`timing_out`) is kept and a later press of its thumbs-up, in a second run, marks it good; after a lost connection (`answer_for` 0) the answer is kept; after a server error on the first of two parts it is kept although no button was sent. Comments name BTN-AC16 and AC 3 | ✓ 2026-12-24 | |
| 1.4 | test | R6, R7 | `tests/test_answer_buttons.py` | BTN-AC16 | New tests with `quick_tries`: a late answer of the outbox whose first try times out after arriving and whose second succeeds leaves exactly one kept answer, and the thumbs under each of the two messages name it and mark it; a late answer whose first try times out and whose second is refused with 400 (the message is dropped) keeps that answer. Comments name BTN-AC16 and AC 3 | ✓ 2026-12-24 | |
| 1.5 | test | R7 | `tests/test_marked_answers.py` | MARK-AC21 | New test of the store: `keep(..., answer_id=...)` writes under that id; a second keep under it with a later clock leaves one file whose `kept_at` is the later time; a keep under the id of a marked answer leaves it as it was and gives the id; `holds` is true for a kept id and false for an unknown one; with 0 days `keep` with an id keeps nothing. The comment names MARK-AC21 and AC 3 | ✓ 2026-12-24 | |
| 1.6 | test | R7 | `tests/test_marked_answers.py` | MARK-AC20 | `test_the_setup_guide_says_what_is_kept_and_how_to_delete_it` also requires the words `whether it arrived` in the part `Marking answers`. The comment names MARK-AC20 and AC 3 | ✓ 2026-12-24 | |
| 1.7 | code | R7 | `src/homespeaker/marked/store.py` | | `AnswerStore.keep` gets `answer_id: str \| None = None`: given, the answer is written under that id with `kept_at` now; a marked answer of that id is left untouched and its id returned; the read and the write are under `_lock`; with none given a new id as before. With 0 days it still keeps nothing, and a failed read or write still warns by type and gives `None`. New method `holds(answer_id: str) -> bool`: whether the store holds a readable answer of this id, `False` when it cannot be read (`OSError`). No test pins the signature of `keep` in a way the default breaks | ✓ 2026-12-24 | |
| 1.8 | code | R6, R7 | `src/homespeaker/telegram/buttons.py` | | New tuple `_REFUSALS` of `BadRequest`, `ChatMigrated`, `Conflict`, `Forbidden`, `InvalidToken` and `RetryAfter`. `send_answer` gets `answer_id: str \| None = None`, passed by name; before `keep` it asks `store.holds(answer_id)` in `asyncio.to_thread` and passes the id to `keep`. It discards only on an error of `_REFUSALS` and only when no earlier try had left the answer; every other end, a time-out, another `NetworkError`, a cancel, keeps it and raises as now. The docstring says so. The call of the existing test by position still fits | ✓ 2026-12-24 | |
| 1.9 | code | R7 | `src/homespeaker/telegram/bot.py` | | `_deliver_always` keeps a dict from the outbox file's name to an answer id beside `held` and hands it to `deliver` (no test calls `deliver` directly). `deliver` takes the id for the file, made with `new_case_id(utc_now())` when there is none, passes it to `send_answer(..., answer_id=...)` and drops the entry wherever it removes the file. A bot that restarts starts new ids | ✓ 2026-12-24 | |
| 1.10 | docs | R7 | `docs/setup-guide.md` | | In the paragraph **The words are kept** of `### Marking answers`: an answer whose sending ended with no word whether it arrived is kept too, for the same 2 days unless someone marks it | ✓ 2026-12-24 | |

### Phase 2: The wait that Telegram asks for

Goal: buttons change no sooner than Telegram allows and then show what is kept, while nothing else waits and a stop gives the change up (R3, R4, R5).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R4 | `tests/test_telegram_bot.py` | BTN-AC19 | In `FakeTelegram`, a 429 taken from `edit_errors` carries `parameters.retry_after`, from a new attribute `retry_after` that is 30 | ✓ 2026-12-24 | The existing tests of the shared fake behave as before |
| 2.2 | test | R3, R4 | `tests/test_answer_buttons.py` | BTN-AC17 | A helper replaces `buttons._sleep` with a stand-in that records the seconds and lasts until the test ends it (an event, no real wait). `test_a_change_of_buttons_that_fails_is_tried_again_unless_refused` no longer sets `_REDRAW_WAITS`: with a server error at every try it records `[1.0, 2.0, 5.0]`, 4 tries, one warning that names the error's type and the mark stays kept; with errors 500 and 0 the third try shows the mark; with 500, 429, 500, 500, 500 there are 5 tries and the waits 1, 30, 2, 5. Comments name BTN-AC17 and AC 2 | ✓ 2026-12-24 | |
| 2.3 | test | R3 | `tests/test_answer_buttons.py` | BTN-AC18 | A test of its own for a change refused with 400: tried once, no warning, the mark kept. The comment names BTN-AC18 and AC 2 | ✓ 2026-12-24 | A bad request is tried once and brings no warning |
| 2.4 | test | R4 | `tests/test_answer_buttons.py` | BTN-AC19 | New tests, the wait held and ended by the test: after several presses during a wait of 30 seconds one change shows what is kept; two waits in a row end in the mark shown; a take-back with 0 days during a wait ends with the buttons removed; an unknown id has its buttons removed after the wait; a press while the late change is under way (held by an event in the fake) leads to one more change that shows the last state. No change is made before the stand-in ends. Comments name BTN-AC19 and AC 2 | ✓ 2026-12-24 | |
| 2.5 | test | R5 | `tests/test_answer_buttons.py` | BTN-AC20 | New test: while a wait is held, a reason tapped under the same answer is kept at once, a press of account 1002 is kept, a question is answered and a message of the outbox arrives, all before the test ends the wait. The comment names BTN-AC20 and AC 2 | ✓ 2026-12-24 | |
| 2.6 | test | R5 | `tests/test_answer_buttons.py` | BTN-AC21 | New tests: SIGTERM while a wait is held ends the bot with code 0, without the change and with the mark kept; a wait that ends while the stop still waits for a question under way brings no further change. Comments name BTN-AC21 and AC 2 | ✓ 2026-12-24 | |
| 2.7 | test | R5 | `tests/test_answer_buttons.py` | BTN-AC15 | New test with `SPEAKER_LOG_LEVEL=DEBUG`: the change made by the task after a 429 gives back the message's made-up words (`edited_text`), and no log line holds one of them. The comment names BTN-AC15 and AC 2 | ✓ 2026-12-24 | |
| 2.8 | code | R3, R4 | `src/homespeaker/telegram/buttons.py` | | New class `Redraws`, owned by `Presses`, replaces the function `_redraw`; every place that changed buttons calls its `show` with the message and the answer's id only. Each try reads the store and builds the markup (`None` when it holds nothing, else `_keyboard`); a read that raises `OSError` leaves the buttons as they are. One try loop, each `edit_message_reply_markup` inside `with withheld(*QUOTING_LOGGERS)`: `BadRequest` ends it quietly; `RetryAfter` returns its seconds; another `TelegramError` takes the next of `iter(_REDRAW_WAITS)` and sleeps it with `_sleep = asyncio.sleep`, and with none left logs today's warning. `RetryAfter` neither uses up nor restarts that iterator. `retry_after` is read inside `warnings.catch_warnings()` with `PTBDeprecationWarning` ignored and a `timedelta` turned into seconds, with a comment why | ✓ 2026-12-24 | |
| 2.9 | code | R4, R5 | `src/homespeaker/telegram/buttons.py` | | In `Redraws`: when `show` gets seconds it starts one task for the message (chat and message number) with `asyncio.create_task`, keeps it in a dict and returns, so the chat's lock and the handler are free; while a change of that message waits, `show` only notes the press and returns. The task sleeps, returns if `context.application.updater.running` is false (`show` is handed what it needs to ask this), clears the note just before each read, runs the try loop, sleeps again on a new `RetryAfter`, changes once more with fresh waits when a press was noted during a change, and removes itself from the dict with nothing awaited after the last check. `Presses.close()` cancels the waiting tasks and gathers them | ✓ 2026-12-24 | |
| 2.10 | code | R5 | `src/homespeaker/telegram/bot.py` | | `build` creates the `Chat` where `stop` can reach it, and `stop` awaits the `close()` of its `Presses` | ✓ 2026-12-24 | |

### Phase 3: The deletion at a start

Goal: a start deletes old unmarked answers after the presses that waited, and an hour after it in any case (R1, R2).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R1 | `tests/test_telegram_bot.py` | MARK-AC22 | `FakeTelegram` answers `getWebhookInfo` with `url` empty, `has_custom_certificate` false and `pending_update_count` the number of waiting updates; the set of request names in `test_strangers_and_groups_get_nothing` gains `getWebhookInfo` | ✓ 2026-12-24 | Strangers and groups get nothing, and the other tests of the fake behave as before |
| 3.2 | test | R1 | `tests/test_answer_buttons.py` | BTN-AC11 | `LOOKING` gains `getWebhookInfo` | ✓ 2026-12-24 | A press that is not allowed makes no request beyond looking for updates |
| 3.3 | test | R1 | `tests/test_answer_buttons.py` | MARK-AC22 | New test: with an old unmarked answer, one 47 hours old, a marked old one and one just taken back, `done` waits for the old one to go; the other three stay. A second case in which the first `getWebhookInfo` fails (the subclass of the fake raises `NetworkError` for it, and `bot._ASK_AGAIN_SECONDS` is set small) still ends with the old one gone. The comment names MARK-AC22 and AC 1 | ✓ 2026-12-24 | |
| 3.4 | test | R1 | `tests/test_answer_buttons.py` | BTN-AC12 | New tests: a waiting press on an answer 50 hours old, whose marking is held until a deletion ran or 0.5 seconds passed, marks it; with 101 waiting presses, the second `getUpdates` held in the same way, the answer that the last press names is marked and not deleted. Comments name BTN-AC12 and AC 1 | ✓ 2026-12-24 | A press that waited marks its answer also when the answer has grown old |
| 3.5 | test | R2 | `tests/test_answer_buttons.py` | MARK-AC23 | New test with `marked_store.TIDY_SECONDS` small: Telegram stays out of reach (`getUpdates` and `getWebhookInfo` raise) while the old unmarked answer's file exists, and once it is gone the waiting press is told that the answer is too old. The comment names MARK-AC23 and AC 1 | ✓ 2026-12-24 | The hourly deletion runs apart from Telegram |
| 3.6 | test | R1 | `tests/test_answer_buttons.py` | MARK-AC14 | New test: with `SPEAKER_CASE_DAYS=0`, a press that waited on an unmarked answer is told that it is too old, and the answer is gone. The comment names MARK-AC14 and AC 1 | ✓ 2026-12-24 | With 0 days the start deletes the unmarked answers before any press |
| 3.7 | code | R1 | `src/homespeaker/telegram/bot.py` | | New class `Backlog`: `expect(count)` with an `asyncio.Event` `fetched`, set at once for 0, and a handler method that counts one down for each update and sets the event at 0. `Chat` owns it and `add_handlers` registers it with `TypeHandler(Update, ...)` in `group=-1`, with a comment that updates come oldest first, so the first `count` of them are the ones that waited | ✓ 2026-12-24 | |
| 3.8 | code | R1 | `src/homespeaker/telegram/buttons.py` | | New method of `Presses` that waits until the presses dispatched so far are done: it takes each chat's lock once and lets it go, with a comment that `asyncio.Lock` serves in the order of asking | ✓ 2026-12-24 | |
| 3.9 | code | R1 | `src/homespeaker/telegram/bot.py` | | In `post_init` (`start`), the bot asks `app.bot.get_webhook_info()` for `pending_update_count` until it gets an answer: on a `TelegramError` other than `InvalidToken`, which is raised on, it logs `Telegram: <type of the error>` and sleeps the new module constant `_ASK_AGAIN_SECONDS = 5.0`. It gives the count to the backlog. A task added to `background` waits for `fetched`, then for the presses (row 3.8), then runs `AnswerStore(settings).tidy` in `asyncio.to_thread` | ✓ 2026-12-24 | |
| 3.10 | code | R2 | `src/homespeaker/marked/store.py` | | Only the docstring of `tidied`: the start of the bot deletes old answers itself once the waiting presses are done (MARK-B35), and this thread's first pass after `TIDY_SECONDS` needs no Telegram (MARK-B36); with 0 days it still deletes at once (MARK-B21) | ✓ 2026-12-24 | |

### Phase 4: Proofs and true texts

Goal: the prompts test, the listing's line and comment, the wording of CFG-B8 and the test of the outbox warning are in place (R8, R9, R10, R11).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R8 | `tests/test_answer_buttons.py` | MARK-AC7 | New test through the bot: a `FakeBrain` reply whose `model_calls` carry `Carried` prompts and two models; the kept answer's `prompts` and `models` are asserted. The comment names MARK-AC7 and AC 4 | ✓ 2026-12-24 | The bot hands the reply's model calls on to the kept answer |
| 4.2 | test | R9 | `tests/test_telegram_bot.py` | TGB-AC39 | `test_listing_says_when_accounts_may_be_missing` also asserts that the line for a full list names `messages and presses of buttons`. The comment names TGB-AC39 and AC 5 | ✓ 2026-12-24 | |
| 4.3 | code | R9 | `src/homespeaker/telegram/bot.py` | | The comment at `_message` reads `(a `MessageHandler` gets a message, and `_UPDATES` asks for no edit)`; the line of `list_accounts` says `Telegram gives at most 100 waiting updates, messages and presses of buttons together.` in place of `at most 100 waiting messages`, and keeps `may miss accounts`. The research heading of F1 is true already | ✓ 2026-12-24 | |
| 4.4 | test | R10 | `tests/test_settings.py` | AC 6 | `test_the_log_level_rule_keeps_its_wording` reads the CFG-B8 sentence from `docs/specs/settings.spec.md` and compares it with the whole expected sentence: the wording before the first task with only `, or that would quote a pressed or changed message (BTN-B24),` added. Its comment names AC 6 and no spec criterion, as it asserts the wording and nothing about which lines are written | ✓ 2026-12-24 | The wording of CFG-B8 |
| 4.5 | docs | R10 | `docs/specs/settings.spec.md` | | Run `git log -p -- docs/specs/settings.spec.md`, take the CFG-B8 sentence as it was before the first task added BTN-B24 to it, add only `, or that would quote a pressed or changed message (BTN-B24),` in the list of the Telegram library's lines, and change nothing else. Where the file holds that already, mark the row and say so in the code report; the expected sentence of row 4.4 is this one | ✓ 2026-12-24 | |
| 4.6 | test | R11 | `tests/test_outbox.py` | OUT-AC20 | The comment of `test_a_message_is_kept_without_details_that_do_not_fit` also names OUT-AC20 and AC 7; its assertions of the one warning, by the error's type only, stay | ✓ 2026-12-24 | The warning for a message kept without its details |

## 3. Verification

- `uv run pytest`
- `make check`

`uv run pytest` runs every test file of the repository, and `make check` adds ruff, the format check, mypy and the shell syntax.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_answer_buttons.py` | `uv run pytest` |
| AC 2 | `tests/test_answer_buttons.py` | `uv run pytest` |
| AC 3 | `tests/test_answer_buttons.py` | `uv run pytest` |
| AC 4 | `tests/test_answer_buttons.py` | `uv run pytest` |
| AC 5 | `tests/test_telegram_bot.py` | `uv run pytest` |
| AC 6 | `tests/test_settings.py` | `uv run pytest` |
| AC 7 | `tests/test_outbox.py` | `uv run pytest` |

## 4. Docs to update

- `docs/setup-guide.md`: its part on the buttons names sent answers only as kept, while an answer whose sending ended with no word whether it arrived is kept for the same 2 days (R7)
- `docs/specs/settings.spec.md`: the CFG-B8 sentence is compared with its git history and restored where it differs (R10)
