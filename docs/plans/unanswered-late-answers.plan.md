---
task: unanswered-late-answers
complexity: complex
status: planned
specs: [docs/specs/question-cases.spec.md, docs/specs/brain-service.spec.md, docs/specs/ability-issues.spec.md, docs/specs/case-store.spec.md, docs/specs/brain-tasks.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain-limits.spec.md, docs/specs/brain-records.spec.md, docs/specs/question-journal.spec.md, docs/specs/telegram-bot.spec.md, docs/specs/voice-hand-over.spec.md, docs/specs/case-check-evaluation.spec.md, docs/specs/settings.spec.md]
---

# Plan: note late results of the brain, and four corrections

## 0. Hand-off

- Triage note: `docs/tasks/unanswered-late-answers.triage.md`, hand-off `docs/tasks/unanswered-late-answers.handoff.md`
- Specs read: those of the front matter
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
| R7 | AC 4 | The `brain` service gets the number of days and the check's model, and no GitHub token | BSVC-B10, BSVC-B6, BSVC-AC8 |
| R8 | AC 6 | A service message gets the hint and is no case; a voice message and a photo stay cases | CASE-B27, CASE-B5, CASE-AC5 |
| R9 | AC 7 | An issue is found by its marker whatever its title, and reopened as any other | ISS-B14, ISS-B9, ISS-B10, ISS-AC8, ISS-AC13 |
| R10 | AC 8 | The setup guide lists, shows and deletes cases through the `gateway` service | STORE-B11, STORE-B10, STORE-AC11 |
| R11 | AC 9 | The check's instructions hold the two tram rules; no expected verdict changes | CASE-B36, CASE-B37, CASE-AC32 |

## 2. Phases

### Phase 1: The noting of late results

Goal: the late function takes a limit flag and a case id, drops its checks at `close`, and the check knows the limit and the two tram rules (R3, R4, R5, R11).
Weight: light

### Phase 2: The brain notes late results

Goal: pending messages and background tasks are noted as section 0 says, across a stop and a crash, without holding anything up (R1 to R6).
Weight: heavy (many-tests)

### Phase 3: Service messages and the issue marker

Goal: the bot keeps no case of a service message, and issues are found by their marker lines (R8, R9).
Weight: light

### Phase 4: Settings of the service and the setup guide

Goal: the `brain` service has the two settings and the guide serves a home with only the gateway (R7, R10).
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `docs/setup-guide.md`: it says that only the speaker and the bot keep questions, gives the commands through the `telegram` service only and lacks the two settings in the brain's table
