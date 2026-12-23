---
task: unanswered-late-answers
complexity: complex
status: in-progress
specs: [docs/specs/question-cases.spec.md, docs/specs/brain.spec.md, docs/specs/brain-service.spec.md, docs/specs/ability-issues.spec.md, docs/specs/case-store.spec.md, docs/specs/brain-tasks.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain-limits.spec.md, docs/specs/brain-records.spec.md, docs/specs/question-journal.spec.md, docs/specs/telegram-bot.spec.md, docs/specs/voice-hand-over.spec.md, docs/specs/case-check-evaluation.spec.md, docs/specs/settings.spec.md]
---

# Plan: note late results of the brain, and four corrections

## 0. Hand-off

- Triage note: `docs/tasks/unanswered-late-answers.triage.md`, hand-off `docs/tasks/unanswered-late-answers.handoff.md`
- Specs read: those of the front matter
- For the code step: the work of every unmarked row but 4.6 is in its file already. Those files changed after the rows were marked, so check each such row against its file and mark it; row 4.6 is the change to make
- Why this design: the brain calls the existing late function from a task of its own, so nothing the person gets waits for a check. What a task's check needs is held in a new table of `tasks.sqlite` with a case id chosen in advance, so it survives a kill and the task's row, and a second write replaces the same case file. `src/homespeaker/tracing.py` is not touched.

**Design: `src/homespeaker/unanswered/`**

- `Question` and `note_late_result` gain `at_limit: bool = False` and `case_id: str | None = None`.
- `store.py`: `new_case_id(at)` gives an id in today's format; `CaseStore.add` takes an optional `case_id` and writes that file (a second write replaces it); `CaseStore.has(case_id)` says whether that case is kept. Both ways of keeping a case in `notes.py` pass the id on.
- `Notes.note_late`: with a `case_id` that is kept already it returns without a check. A case by rule is written as today, also after `close`. A check runs as a task that `Notes` owns, which takes the lock and calls the check; `note_late` waits for it with `asyncio.wait` and keeps a verdict only if that task was not cancelled.
- `Notes.close` also sets a closed flag and cancels those check tasks. A later `note_late` starts no check. In both cases `note_late` returns normally. `check_later` works as today.
- `check.call` gains `at_limit: bool = False` and adds `"limit_reached": true` to the user JSON only when it is true, so `evaluation.py` and every other check send the JSON of today.
- `instructions.md`: the list of the JSON's fields gets `limit_reached` (present when the assistant stopped at a limit and the answer may be incomplete; judge it like any other answer, answered when it gives what was asked). Under Missing ability: `trams: stop not found` also for an answer about another stop than the person probably meant; `trams: line not served` also for one about another line, and for a question about a bus or another line that the tram data does not hold, never `other`.

**Design: `src/homespeaker/brain/tasks.py`**

- New table `notes (task INTEGER PRIMARY KEY, case_id TEXT NOT NULL, question TEXT NOT NULL, answer TEXT, failed TEXT, at_limit INTEGER NOT NULL DEFAULT 0)`, created `IF NOT EXISTS`; `_VERSION` stays 1.
- A frozen dataclass `TaskNote` holds those fields (question and answer with `repr=False`). `TaskStore.end` takes an optional `note` and inserts it in the same transaction, only when the update changed a row, so a cancelled task gets none.
- `note_of(number)`, `noted()` (numbers with a held note) and `delete_note(number)`. `delete` leaves notes.

**Design: `src/homespeaker/brain/service.py`**

- `BrainService` gains `client: anthropic.Anthropic | None = None`, by default `agent.make_client(settings)`, and builds `Notes(settings, client, self._journal)`.
- `_finish`: after `Journal.record` and before `_send_late`, if `pending and not run.terminal and (answer is not None or kind)`, start `note_late_result` with `self._keep(...)`, never awaited: way in `speaker` for voice, else `Telegram`; question `incoming.text`; answer `None` if `kind`, else `reply.text`; `run.recorder.all_tool_calls()`; earlier `incoming.earlier[-1]` for voice where there is one; failure `(STAGE, kind)` if `kind`; `at_limit` from `answered_at_limit`. `kind` decides, not `reply.failure`.
- `_end_task`: when `case_days > 0` and `answer is not None or kind`, pass a `TaskNote` to `store.end`: a new case id, the request line that `_task_message` writes (cut at `REQUEST_CHARS`, without `Your request: `), the body as sent or `None` for a failure, the kind, the limit flag. Keep the run's `all_tool_calls()` in a dictionary by task number, in memory only.
- `_settle`: inside `if task.started is not None and not task.journalled:`, between `Journal.record` and `mark_journalled`, call `self._note_task(number)`.
- `_note_task(number)`: nothing if the number is already in the set `self._noting`; else add it and `self._keep(self._note_held(number))`. It is synchronous.
- `_note_held(number)`: read the note; if there is one, await `note_late_result` (`Telegram`, the tool calls popped from the dictionary, none after a restart, the note's `case_id`), then `delete_note`. The delete follows a normal return only, never a `finally`: a kill or a cancel leaves the note. Then drop the number from the set.
- `recover_tasks`: after all tasks are settled, `_note_task` for each number of `noted()`.
- `close`: right after `self._stopping = True`, `await self._notes.close()`. The loop over `_background` that follows then waits for noting tasks that have no check left.

**Design: the other files**

- `telegram/bot.py`: a handler for `approved & filters.StatusUpdate.ALL`, registered before `refuse`, replies `TEXT_ONLY`, notes nothing and writes no question line.
- `unanswered/issues.py`: `_Issue.body: str | None = None`. The marker lines are built once per issue and used for the body and for `_find`, which takes the issues whose `(body or "").splitlines()` hold every marker line, whatever the title; the choice among several stays. The module docstring says so.
- `docker-compose.yml`: `brain` gets `SPEAKER_CASE_DAYS=${SPEAKER_CASE_DAYS:-}` and `SPEAKER_LLM_MODEL=${SPEAKER_LLM_MODEL:-}`; no secret and no limit changes.
- `docs/setup-guide.md`, inside `## The Telegram bot`: the smart agent keeps questions too; the four commands (list, `show weather`, `delete <id>`, `delete --all`) with `docker compose --profile gateway exec gateway homespeaker unanswered` for a home without the bot. The table of `## The smart agent` gets `SPEAKER_CASE_DAYS` and `SPEAKER_LLM_MODEL`.
- `docs/specs/brain.spec.md`: the brain's service now also sends the check, with the model of `SPEAKER_LLM_MODEL` (CASE-B6), so BRAIN-B1 is narrowed to the model requests of a run, as its criterion BRAIN-AC3 already reads. A check is no run. The tests that carry `BRAIN` ids (`tests/test_brain_agent.py`, `tests/test_brain_service.py`) are of runs and need no change.

**Tests the rows must cover**

- `tests/conftest.py`: `no_noting` also replaces `Notes.note_late`, or every brain test with a late result would use a real API client.
- `tests/test_brain_memory.py`: its subprocess, which `pytest-socket` does not guard, gets `SPEAKER_CASE_DAYS=0`, so it makes no check and measures what it measures today.
- New `tests/test_brain_noting.py` (CASE-AC24 to AC31, and CASE-AC15 for the brain): requests `noting`; the check's model is `tests.test_agent.FakeClaude(...).client` passed as `client`, the brain's is `tests.fake_claude_brain.FakeClaude`. Orders and overlaps are forced with events, never sleeps. A crash is set up as held rows in the store, as `tests/test_brain_tasks.py` lines 700-741 set up one.
- `tests/test_unanswered_issues.py`: `FakeGitHub` keeps bodies (`add` takes `body`, by default the marker lines of the title's form; `POST` stores the sent one). `tests/test_telegram_watch.py` uses this fake.
- `tests/test_gateway_compose.py` (days, `brain` too) and `tests/test_brain_compose.py` (BSVC-AC8); `tests/test_unanswered_store.py` (STORE-AC11); `tests/test_unanswered_notes.py` (limit, instructions, `close`, case id); `tests/test_unanswered_telegram.py` (service messages).
- No test pins a changed signature: every new parameter has a default, and `TaskStore.end` keeps its positional form.

**Left to the plan** (the triage note has no `Detail` row; the lines of the hand-off's section, in order)

1. The check must not delay the send: R4, `_keep` in `_finish`, `_note_task`.
2. A stop drops checks without `close` waiting: R4, `Notes.close` first in `close`.
3. What a cut-off check needs outlives process and row: R5, table `notes`.
4. Cleared at a stop, survives a kill: R4, R5, the delete after a normal return only.
5. No second case across a crash; a new table sets no tasks aside: R5, the held case id and `has`.
6. A check that every start cuts off is made at every start: needs none, no criterion asks for a bound.
7. Days 0 at the next start: R5, `note_late` makes no check and the note is deleted; with days 0 none is held.
8. A crash during a message's check loses the case: needs none (BASK-B13).
9. A task journalled before the upgrade: needs none, it has no held note and no behaviour covers it.
10. Cut short and answered look alike in the store: R2, a note is written only for an answer or a failure.
11. `CancelledError` with an empty kind is no failure: R1, `kind` decides.
12. A failed late result has no answer: R1, R2.
13. How the check is told of a limit: R3; a check case needs no field (CEV-B3).
14. Service messages: R8, a handler of their own that writes no line.
15. Marker: R9, `splitlines` for CRLF, an optional body. A hand-written issue of the token's account with a marker line is taken, as ISS-B14 says.
16. Check cases: needs none, `evals/case-checks.yaml` stays.
17. Setup guide: R10; its words stay in the bot's part, which STORE-B10's test reads.
18. The brain deletes no old cases: needs none, no behaviour asks it (STORE-B4).
19. The memory limit: needs none, a check is no run (BSVC-B2) and the limit stays.
20. A `pending` reply nobody reads at the turn's deadline: needs none, the hand-off finds the window small and no behaviour asks for more.

**Reach**: `gateway/service.py`, `telegram/watch.py`, `brain/client.py` and `unanswered/evaluation.py` need no change; the new parameters have defaults.

**Extra files opened**, beyond the reading list: `brain/recorder.py` (tool calls), `brain/messages.py` and `gateway/turn.py` (order of `earlier`), `unanswered/store.py` (case ids), `unanswered/evaluation.py` (the check's other caller), `agent.py` (`make_client`, by search), `tests/conftest.py`, `tests/test_agent.py`, `tests/test_brain_memory.py` and `tests/test_brain_service.py` (what could reach the network), `tests/test_unanswered_notes.py`, `tests/test_unanswered_telegram.py`, `tests/test_unanswered_eval.py` (helpers), the specs the triage note names, and `docs/adr/` by search (no record is contradicted).

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The brain notes, once, the answer or failure of a message's run after `pending`; it notes nothing of a reply that was waited for or of `think` | CASE-B28, CASE-B33, CASE-B21, CASE-B18, CASE-B20, CASE-AC24, CASE-AC29 |
| R2 | AC 1, AC 10 | A background task that ends with an answer or a failure is a question of its own, with its request line; work cut short or cancelled is none | CASE-B29, CASE-B32, CASE-AC25, CASE-AC28 |
| R3 | AC 2 | A late answer at a limit is checked, and the check is told of the limit | CASE-B30, CASE-B20, CASE-AC26 |
| R4 | AC 3 | Noting changes and delays nothing the person gets; a failed or slow check keeps no case, and a stop drops checks for good without waiting | CASE-B31, CASE-B13, CASE-B14, CASE-B16, CASE-AC27, CASE-AC15 |
| R5 | AC 10 | A task whose noting a crash cut off is noted after the next start, without tool results, and never gets a second case | CASE-B34, CASE-B35, CASE-AC30, CASE-AC31 |
| R6 | AC 5 | No words of a question, answer or explanation reach the journal or a log line above DEBUG | CASE-B24, JRN-B11, CASE-AC21 |
| R7 | AC 4 | The `brain` service gets the number of days and the check's model, and no GitHub token; a check names that model, while every model request of a run names `SPEAKER_BRAIN_MODEL` | BSVC-B10, BSVC-B6, BSVC-AC8, BRAIN-B1, BRAIN-AC3, CASE-B6 |
| R8 | AC 6 | A service message gets the hint and is no case; a voice message and a photo stay cases | CASE-B27, CASE-B5, CASE-AC5 |
| R9 | AC 7 | An issue is found by its marker whatever its title, and reopened as any other | ISS-B14, ISS-B9, ISS-B10, ISS-AC8, ISS-AC13 |
| R10 | AC 8 | The setup guide lists, shows and deletes cases through the `gateway` service | STORE-B11, STORE-B10, STORE-AC11 |
| R11 | AC 9 | The check's instructions hold the two tram rules; no expected verdict changes | CASE-B36, CASE-B37, CASE-AC32 |

## 2. Phases

### Phase 1: The noting of late results

Goal: the late function takes a limit flag and a case id, drops its checks at `close`, and the check knows the limit and the two tram rules (R3, R4, R5, R11).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R3 | `tests/test_unanswered_notes.py` | CASE-AC26 | New test, commented `# CASE-AC26, AC 2`: through `note_late_result`, a late answer given with `at_limit=True` is checked once and the call's user JSON holds `"limit_reached": true`; with the default it has no `limit_reached` key | ✓ 2026-12-23 |
| 1.2 | test | R11 | `tests/test_unanswered_notes.py` | CASE-AC32 | New test, commented `# CASE-AC32, AC 9`: the system text of a check names `trams: stop not found` for an answer about another stop than the person probably meant, `trams: line not served` for another line and for a bus or a line the tram data does not hold (not `other`), and describes `limit_reached` | ✓ 2026-12-23 |
| 1.3 | test | R4 | `tests/test_unanswered_notes.py` | CASE-AC15 | New test, commented `# CASE-AC15, AC 3`, with `Held`: `close` while `note_late_result` is under check returns without the verdict, `note_late_result` returns normally and no case is kept, also once the held call is released; a later call after `close` starts no model call and returns normally; a late failure after `close` is still a case by rule | ✓ 2026-12-23 |
| 1.4 | test | R5 | `tests/test_unanswered_notes.py` | CASE-AC30 | New test, commented `# CASE-AC30, AC 10`: `note_late_result` with a `case_id` from `new_case_id` keeps the case under that id, for a verdict and for a failure; a second call with that id makes no model call and leaves one case; `CaseStore.add` twice with one `case_id` leaves one file and `CaseStore.has` says whether it is kept; with `SPEAKER_CASE_DAYS=0` a call with a `case_id` makes no check and keeps nothing | ✓ 2026-12-23 |
| 1.5 | code | R5 | `src/homespeaker/unanswered/store.py` | | Add `new_case_id(at: datetime) -> str` with today's id format; `CaseStore.add` takes `case_id: str \| None = None`, uses it for the case and the file name (a second write replaces the file) and else makes one with `new_case_id`; add `CaseStore.has(case_id: str) -> bool`, true when that case is kept, false for a text that is no id. No test pins the signature, as the new parameter has a default | ✓ 2026-12-23 |
| 1.6 | code | R3, R5 | `src/homespeaker/unanswered/notes.py` | | `Question` and `note_late_result` gain `at_limit: bool = False` and `case_id: str \| None = None`, passed through; `note_late` returns without a check or a case when its `case_id` is kept already; `_keep_by_rule` and `_keep_verdict` pass `case_id` to `CaseStore.add`; `_ask` passes `at_limit` to `check.call`. No test constructs `Question` by position | ✓ 2026-12-23 |
| 1.7 | code | R4 | `src/homespeaker/unanswered/notes.py` | | `note_late` runs its check (lock, then `_check`) as a task that `Notes` owns, waits for it with `asyncio.wait` and keeps a verdict only if that task was not cancelled; `close` sets a closed flag and cancels these tasks besides what it does today, without waiting for a verdict; a later `note_late` starts no check but still keeps a case by rule; in both cases `note_late` returns normally. `check_later` works as today | ✓ 2026-12-23 |
| 1.8 | code | R3 | `src/homespeaker/unanswered/check.py` | | `call` gains `at_limit: bool = False` and adds `"limit_reached": true` to the user JSON only when it is true, so that every other check, `evaluation.py`'s too, sends the JSON of today. No test pins the signature | ✓ 2026-12-23 |
| 1.9 | code | R3, R11 | `src/homespeaker/unanswered/instructions.md` | | In the list of the JSON's fields add `limit_reached` (present when the assistant stopped at a limit and the answer may be incomplete; judge it like any other answer, answered when it gives what was asked). Under Missing ability: `trams: stop not found` also for an answer about another stop than the person probably meant; `trams: line not served` also for an answer about another line, and for a question about a bus or another line that the tram data does not hold, never `other` | ✓ 2026-12-23 |

### Phase 2: The brain notes late results

Goal: pending messages and background tasks are noted as section 0 says, across a stop and a crash, without holding anything up (R1 to R6).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | chore | R1, R2 | `tests/conftest.py` | | `no_noting` also replaces `Notes.note_late` with `nothing`, so that no brain test with a late result uses a real API client | ✓ 2026-12-23 |
| 2.2 | chore | R4 | `tests/test_brain_memory.py` | | The environment of the measuring subprocess, which `pytest-socket` does not guard, gets `SPEAKER_CASE_DAYS=0`, so that it makes no check and measures what it measures today | ✓ 2026-12-23 |
| 2.3 | test | R1 | `tests/test_brain_noting.py` | CASE-AC24 | New file, `pytestmark` uses `noting`; the brain's model is `tests.fake_claude_brain.FakeClaude`, the check's `tests.test_agent.FakeClaude(...).client` passed to `BrainService` as `client`; pending runs use `wait_seconds=0`, voice ones with `TELEGRAM_ACCOUNTS` set; orders are forced with events, never sleeps. Test `# CASE-AC24, AC 1`: a pending run that fails is one case with `failed`, stage `brain`, its kind and no check; a voice one that reaches its time limit is `failed`, not `out of time`; a pending answer is checked once with its tool calls, the answer as sent, the latest earlier exchange for voice and none for Telegram | ✓ 2026-12-23 |
| 2.4 | test | R1 | `tests/test_brain_noting.py` | CASE-AC29 | Test `# CASE-AC29, AC 1`: no check and no case for a reply that was waited for, for a `terminal` run, also a pending or failed one, for a run cut by a stop before `pending` and for one given up before `pending` | ✓ 2026-12-23 |
| 2.5 | test | R2 | `tests/test_brain_noting.py` | CASE-AC25 | Test `# CASE-AC25, AC 10`: a task that fails is one case with `Telegram`, stage `brain`, the kind, no answer and as question the request line of its message cut at 200, without `Your request: `; an answer found not answered is one case with that line and the body as sent; no `Question answered:` line is written for the task, and the message that started it is noted apart | ✓ 2026-12-23 |
| 2.6 | test | R2 | `tests/test_brain_noting.py` | CASE-AC28 | Test `# CASE-AC28, AC 10`: a cancelled running task, a cancelled waiting one, a task and a pending message cut short by a stop, and a task that a crash left running or waiting leave no case and no check | ✓ 2026-12-23 |
| 2.7 | test | R3 | `tests/test_brain_noting.py` | CASE-AC26 | Test `# CASE-AC26, AC 2`: the check of a pending answer and of a task's answer given at a limit says `limit_reached`, also for a held note with the limit flag checked after a restart; one given before any limit does not | ✓ 2026-12-23 |
| 2.8 | test | R4 | `tests/test_brain_noting.py` | CASE-AC27 | Test `# CASE-AC27, AC 3`: while the check is held, the result of a pending run and the message of a task are in the outbox; with a failing check the message is the one sent without noting and no case is kept; a stop asked during a check leaves the result in the outbox | ✓ 2026-12-23 |
| 2.9 | test | R4 | `tests/test_brain_noting.py` | CASE-AC15 | Test `# CASE-AC15, AC 3`: `BrainService.close` returns while the check of a pending run and of a task is held; neither has a case, then or after a new service has run `recover_tasks` and closed; the task's note is gone | ✓ 2026-12-23 |
| 2.10 | test | R5 | `tests/test_brain_noting.py` | CASE-AC30 | Test `# CASE-AC30, AC 10`: a crash is set up as held rows (`TaskStore.end` with a `TaskNote`, as `test_brain_tasks.py` sets up its crash): killed during the check, after the journal entry of a failed task and before its case, and after its case was kept each give exactly one case after `recover_tasks`; no second journal entry; with `SPEAKER_CASE_DAYS=0` at the start no check is made and the note is deleted | ✓ 2026-12-23 |
| 2.11 | test | R5 | `tests/test_brain_noting.py` | CASE-AC31 | Test `# CASE-AC31, AC 10`: a task that ran a tool, its held note checked by a later service, is checked with its question and answer and an empty list of tools | ✓ 2026-12-23 |
| 2.12 | test | R6 | `tests/test_brain_noting.py` | CASE-AC21 | Test `# CASE-AC21, AC 5`: with `SPEAKER_LOG_LEVEL=INFO`, after a pending message and a task are checked and kept, and after a check that fails with a message quoting the question, neither the journal files nor a log record above DEBUG holds a word of a question, answer or explanation | ✓ 2026-12-23 |
| 2.13 | test | R2, R5 | `tests/test_brain_noting.py` | CASE-AC30 | Two tests of the store that CASE-AC30 rests on, with no criterion comment of their own, since they check the store and not the one case after a restart, which the test of row 2.10 proves and carries `# CASE-AC30, AC 10` for in this file: `end` with a note holds it, a cancelled task gets none, `delete` of the task leaves it, `noted`, `note_of` and `delete_note` read and remove it; and a file of today's tables with kept tasks gains the `notes` table and is not set aside | ✓ 2026-12-23 |
| 2.14 | code | R2, R5 | `src/homespeaker/brain/tasks.py` | | Add table `notes (task INTEGER PRIMARY KEY, case_id TEXT NOT NULL, question TEXT NOT NULL, answer TEXT, failed TEXT, at_limit INTEGER NOT NULL DEFAULT 0)` with `IF NOT EXISTS`, `_VERSION` stays 1; frozen dataclass `TaskNote` of those fields but the task (question and answer with `repr=False`); `TaskStore.end` takes `note: TaskNote \| None = None` and inserts it in the same transaction only when the update changed a row; add `note_of(number)`, `noted()` and `delete_note(number)`; `delete` leaves notes. The positional form of `end`, which tests call, stays | ✓ 2026-12-23 |
| 2.15 | code | R1, R3, R4, R6 | `src/homespeaker/brain/service.py` | | `BrainService` gains `client: anthropic.Anthropic \| None = None`, by default `agent.make_client(settings)`, and builds `Notes(settings, client, self._journal)`. In `_finish`, after `Journal.record` and before `_send_late`, if `pending and not run.terminal and (answer is not None or kind)`, start `note_late_result` with `self._keep`, never awaited: way in `speaker` for voice, else `Telegram`; question `incoming.text`; answer `None` if `kind`, else `reply.text`; `run.recorder.all_tool_calls()`; earlier `incoming.earlier[-1]` for voice where there is one; failure `(STAGE, kind)` if `kind`, which decides, not `reply.failure`; `at_limit` from `run.recorder.answered_at_limit`. Existing constructions of `BrainService` keep working | ✓ 2026-12-23 |
| 2.16 | code | R2, R3 | `src/homespeaker/brain/service.py` | | In `_end_task`, when `case_days > 0` and `answer is not None or kind`, pass a `TaskNote` to `store.end`: a new case id, the request line that `_task_message` writes (cut at `REQUEST_CHARS`, without `Your request: `), the body as sent or `None` for a failure, the kind, the limit flag; keep the run's `all_tool_calls()` in a dictionary by task number, in memory only | ✓ 2026-12-23 |
| 2.17 | code | R4, R5 | `src/homespeaker/brain/service.py` | | In `_settle`, inside `if task.started is not None and not task.journalled:`, between `Journal.record` and `mark_journalled`, call `self._note_task(number)`. `_note_task` is synchronous: nothing if the number is in the set `self._noting`, else add it and `self._keep(self._note_held(number))`. `_note_held` reads the note and, if there is one, awaits `note_late_result` (`Telegram`, the tool calls popped from the dictionary, none after a restart, the note's `case_id`), then `delete_note`, after a normal return only and never in a `finally`; then drops the number from the set. `recover_tasks` calls `_note_task` for each of `noted()` after all tasks are settled. `close` awaits `self._notes.close()` right after `self._stopping = True` | ✓ 2026-12-23 |

### Phase 3: Service messages and the issue marker

Goal: the bot keeps no case of a service message, and issues are found by their marker lines (R8, R9).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R8 | `tests/test_unanswered_telegram.py` | CASE-AC5 | New test, commented `# CASE-AC5, AC 6`: an approved account's pinned message and changed timer of disappearing messages each get the hint `TEXT_ONLY`, leave no case and write no `Question answered:` line, while a voice message and a photo sent in the same run are still one case each | ✓ 2026-12-23 | |
| 3.2 | test | R9 | `tests/test_unanswered_issues.py` | ISS-AC8 | `FakeGitHub` keeps bodies: `add` takes `body`, by default the marker lines of the title's form (none for another title), and `POST` stores the sent one, which `test_telegram_watch.py`, using this fake, needs no change for. New test `# ISS-AC8, AC 7`: with a changed title, an open issue gets no second one and a closed one is reopened after a later case, for an ability and for a failure, also with CRLF line ends and `body` null on another issue; a stranger's issue with the title and the marker is not taken; a marker line that is only part of a longer line does not match | ✓ 2026-12-23 | |
| 3.3 | test | R9 | `tests/test_unanswered_issues.py` | ISS-AC13 | New test `# ISS-AC13, AC 7`: the body of an opened issue holds the line `Ability: weather`, or the lines `Stage: agent` and `Kind of failure: TimeoutError`, as whole lines, and a kind on no closed list is written `other` | ✓ 2026-12-23 | The marker lines that an opened issue already holds in its text |
| 3.4 | code | R8 | `src/homespeaker/telegram/bot.py` | | Add a handler for `approved & filters.StatusUpdate.ALL`, registered before `refuse`, that replies `TEXT_ONLY`, notes nothing and writes no question line | ✓ 2026-12-23 | |
| 3.5 | code | R9 | `src/homespeaker/unanswered/issues.py` | | `_Issue` gains `body: str \| None = None`; the marker lines are built once per issue and used for the body and for `_find`, which takes the issues whose `(body or "").splitlines()` hold every marker line, whatever the title, and keeps its choice among several; the module docstring says an issue is found by its marker. No test calls `_find` or builds `_Issue` | ✓ 2026-12-23 | |

### Phase 4: Settings of the service and the setup guide

Goal: the `brain` service has the two settings, the brain's spec keeps its own model to the requests of a run, and the guide serves a home with only the gateway (R7, R10).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R7 | `tests/test_brain_compose.py` | BSVC-AC8 | New test, commented `# BSVC-AC8, AC 4`: the `brain` service's environment holds `SPEAKER_CASE_DAYS=${SPEAKER_CASE_DAYS:-}` and `SPEAKER_LLM_MODEL=${SPEAKER_LLM_MODEL:-}`, and its environment and secrets name no `GITHUB_ISSUES_TOKEN` | ✓ 2026-12-23 |
| 4.2 | test | R7 | `tests/test_gateway_compose.py` | BSVC-AC8 | The test of the number of days that the programs get covers `brain` beside `gateway` and `telegram`, is named for all three and adds `BSVC-AC8` to its comment | ✓ 2026-12-23 |
| 4.3 | test | R10 | `tests/test_unanswered_store.py` | STORE-AC11 | New test, commented `# STORE-AC11, AC 8`: the part `## The Telegram bot` of the setup guide holds `docker compose --profile gateway exec gateway homespeaker unanswered` alone on a line or before a comment, and the same with `show weather`, `delete <id>` and `delete --all` | ✓ 2026-12-23 |
| 4.4 | code | R7 | `docker-compose.yml` | | The `brain` service's environment gets `SPEAKER_CASE_DAYS=${SPEAKER_CASE_DAYS:-}` and `SPEAKER_LLM_MODEL=${SPEAKER_LLM_MODEL:-}`; no secret and no limit changes | ✓ 2026-12-23 |
| 4.5 | docs | R7, R10 | `docs/setup-guide.md` | | Inside `## The Telegram bot`, under Unanswered questions: say that the smart agent keeps questions too, and give the four commands (list, `show weather`, `delete <id>`, `delete --all`) also as `docker compose --profile gateway exec gateway homespeaker unanswered` for a home without the bot, keeping the words that the guide's tests read. The table under `## The smart agent` gets `SPEAKER_CASE_DAYS` and `SPEAKER_LLM_MODEL` | ✓ 2026-12-23 |
| 4.6 | docs | R7 | `docs/specs/brain.spec.md` | | In BRAIN-B1 only: its sentence speaks of "a model request of a run" in place of "a model request", its first scenario ends "every request of the run names `claude-sonnet-5-6`" and its second "every request of the run, those of the research included, names that model". BRAIN-AC3, which reads so already, and every other line stay | ✓ 2026-12-23 |

## 3. Verification

- `make check`
- `uv run pytest tests/test_unanswered_notes.py`
- `uv run pytest tests/test_brain_noting.py`
- `uv run pytest tests/test_unanswered_telegram.py`
- `uv run pytest tests/test_unanswered_issues.py`
- `uv run pytest tests/test_brain_compose.py`
- `uv run pytest tests/test_unanswered_store.py`
- `uv run pytest tests/test_brain_agent.py tests/test_brain_client.py tests/test_brain_memory.py tests/test_brain_service.py tests/test_gateway_compose.py tests/test_readme.py tests/test_stack.py tests/test_trace_store.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py`

`make check` runs the whole of `tests/`, so every test file that carries an id of a spec of this plan or reads a file that a row changes is run, beside the lint and the types.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_brain_noting.py` | `uv run pytest tests/test_brain_noting.py` |
| AC 2 | `tests/test_brain_noting.py` | `uv run pytest tests/test_brain_noting.py` |
| AC 3 | `tests/test_brain_noting.py` | `uv run pytest tests/test_brain_noting.py` |
| AC 4 | `tests/test_brain_compose.py` | `uv run pytest tests/test_brain_compose.py` |
| AC 5 | `tests/test_brain_noting.py` | `uv run pytest tests/test_brain_noting.py` |
| AC 6 | `tests/test_unanswered_telegram.py` | `uv run pytest tests/test_unanswered_telegram.py` |
| AC 7 | `tests/test_unanswered_issues.py` | `uv run pytest tests/test_unanswered_issues.py` |
| AC 8 | `tests/test_unanswered_store.py` | `uv run pytest tests/test_unanswered_store.py` |
| AC 9 | `tests/test_unanswered_notes.py` | `uv run pytest tests/test_unanswered_notes.py` |
| AC 10 | `tests/test_brain_noting.py` | `uv run pytest tests/test_brain_noting.py` |

## 4. Docs to update

- `docs/setup-guide.md`: it says that only the speaker and the bot keep questions, gives the commands through the `telegram` service only and lacks the two settings in the brain's table
- `docs/specs/brain.spec.md`: BRAIN-B1 says that every model request the brain sends names the model of `SPEAKER_BRAIN_MODEL`, and the check that the brain's service sends names that of `SPEAKER_LLM_MODEL`
