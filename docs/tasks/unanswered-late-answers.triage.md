# Triage: unanswered-late-answers

## Task

From the run's task text: the brain notes a question that it could not answer when nobody waited for its reply (`BrainService._finish` and `BrainService._settle` in `src/homespeaker/brain/service.py`), and four corrections of the unanswered-questions feature are made in the same change.

The task also states these limits, which are not numbered criteria:

- The call stands beside `Journal.record` in `_finish` and in `_settle`, uses the function that `src/homespeaker/unanswered/` offers for late results, and leaves out runs of `homespeaker think` (`run.terminal`). In `_settle` it belongs inside the same step as `Journal.record` there.
- A run that stopped at a limit but still answered is `run.recorder.answered_at_limit`.
- The issue marker is built by code from the closed lists only.
- On the check's instructions: the made-up case `refusal-line-not-served` was the only one of 33 judged wrong in three measurements, each time as `other`. No expected verdict in `evals/case-checks.yaml` changes; cases may be added.
- `src/homespeaker/tracing.py` is changed by other work and stays as it is here.
- The repository is public: no real question, name, address or account in code, tests, documents or commit messages. Tests never touch the network and use made-up questions.

## Acceptance criteria

1. A question handed to the smart agent whose late result is a failure or no useful answer, and whose reply nobody waited for, is kept as a case once; one whose reply somebody waited for is noted only by the bot or the gateway, and a run of `homespeaker think` by nobody.
2. A late result that stopped at a limit but holds an answer is checked by the model like any answered question, and the check is told that a limit was reached.
3. Noting a late result changes and delays nothing that the person gets, also when the check fails, takes too long or the service stops.
4. The `brain` service gets in `docker-compose.yml` the settings that noting needs, among them the number of days, and not the GitHub token; the specs and tests that list them say so.
5. No words of a question, an answer or an explanation are in the journal or in a log line above DEBUG.
6. A Telegram service message leaves no case; a voice message and a photo still do.
7. An issue whose title was changed gets no second issue for the same ability or failure, and is reopened when it was closed before a new case. The marker holds words of the closed lists only.
8. The setup guide shows how to list, show and delete cases when only the voice gateway is installed.
9. The check's instructions hold the two rules about stops and lines above, and the expected verdicts of the existing check cases are unchanged.
10. A background task that ended without a useful answer is noted once as a question of its own, also when the service crashed after its journal line was written and settles it again at the next start. A cancelled task that did not fail is no case by rule.

The "two rules about stops and lines above" of criterion 9, as the task states them: an answer about another stop or line than the person probably meant counts as `trams: stop not found` or `trams: line not served`; a question about a bus or another line that the assistant's tram data does not hold is `trams: line not served`, not `other`.

## Intent

- Goal: the list of cases, the owner's message and the issues show what the home really could not do, including answers that arrive late, without false or double entries
- In scope: noting late results of messages and background tasks in the brain; the brain service's settings; telling the check of a limit; no case for a Telegram service message; finding issues by a marker; the gateway-only commands in the setup guide; the two tram rules in the check's instructions; the specs these make false
- Out of scope: noting replies that somebody waited for, or runs of `homespeaker think`, in the brain; the Telegram bot asking the brain; changes to `tracing.py`; new missing abilities or causes; a new tool for buses; the GitHub token in the brain's service
- Assumptions:
  - A1: the settings the brain needs for noting are `SPEAKER_CASE_DAYS` and `SPEAKER_LLM_MODEL`, the model of a check (CASE-B6); the key and the data folder are already there. If wrong: a setting is missing from the service and the brain checks with a default the owner did not choose
  - A2: a late result counts as given to the person (CASE-B20), also when the outbox then drops it (BASK-B16). If wrong: a case is kept for an answer nobody got, judged as if they had
  - A3: a failed late run is a case with the stage and kind the brain's journal entry names and the cause `failed`, its own time limit included (`out of time` stays for a spoken turn's deadline). If wrong: the cause of such cases and CASE-B11 change
  - A4: a cancelled background task is neither a case by rule nor checked, as its chat gets no result of it (BTASK-B13). If wrong: cancelled tasks need a check of their own
  - A5: a "service message" is what Telegram itself writes about a chat (a pinned message, a changed title, a timer setting and the like), as the bot's library classes status updates; all other non-text messages stay as today. If wrong: the filter lets a service message through or drops a person's message

## Existing documents

- `docs/specs/question-cases.spec.md`: what a case is, the check, late results through a function (CASE-B20), once only (CASE-B18, B19), words out of logs (CASE-B24). It does not say that the brain calls the function, nothing of background tasks or limits; CASE-B16 names only the gateway and the bot; CASE-B5 takes every non-text message
- `docs/specs/ability-issues.spec.md`: issues from cases; ISS-B9 and ISS-B10 do not say how an issue is found, the code uses the exact title
- `docs/specs/case-store.spec.md`: where cases are kept; STORE-B10 is the setup guide's part, which gives the commands through the `telegram` service only (`docs/setup-guide.md`, lines 164-171)
- `docs/specs/brain-service.spec.md`: the `brain` service; BSVC-B6 lists its three keys, no behaviour lists its other settings
- `docs/specs/brain-tasks.spec.md`: background tasks, cancel, cut-short tasks, survival of a crash (BTASK-B19, B21)
- `docs/specs/brain-client.spec.md`: pending, late results, stops and crashes (BASK-B3 to B7, B13, B14)
- `docs/specs/brain-records.spec.md`: which runs the brain journals (BREC-B4, B10)
- `docs/specs/brain-limits.spec.md`: an answer at a limit (BLIM-B25)
- `docs/specs/question-journal.spec.md`: entries hold no words; a check adds its own entry (JRN-B11)
- `docs/specs/voice-hand-over.spec.md`: pending and cancelled hand-overs, the gateway answering when the brain cannot be reached (HAND-B14, B15, B17)
- `docs/specs/telegram-bot.spec.md`: the hint for non-text messages (TGB-B6), secrets per service
- `docs/specs/case-check-evaluation.spec.md`: the made-up check cases and the command
- `docs/specs/settings.spec.md`: `SPEAKER_CASE_DAYS`, `SPEAKER_LLM_MODEL`
- `docs/tasks/unanswered-questions.handoff.md`: the earlier task's choices, among them no second line for a late result
- `docs/adr/brain-runs-background-tasks-itself.adr.md`, `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`: no criterion contradicts them by their subject

## Uncertainties

- U1 actors: besides a run whose caller was told `pending`, does a message's run that was given up (lost connection, cancel) or cut short by a stop before `pending` count as one nobody waited for? Shapes which runs `_finish` notes; the gateway may answer and note such a question itself (HAND-B15), and an ended turn leaves no case (CASE-B17). Route: docs
- U2 scope: is work that a stop or a crash cut short (a pending message, a running background task, a task that never began) a case? It was not cancelled by anyone and did not fail, and its chat is told it was not finished. Shapes which ends are cases. Route: owner
- U3 data: which words are the question of a background task, the request line its chat is shown or the task text written for the worker? Shapes what the case holds and what the check judges. Route: owner
- U4 data: the task store keeps neither a task's tool results, nor whether it answered at a limit, nor the answer apart from the message with its request line (`src/homespeaker/brain/tasks.py`, lines 32-45). What is the check given when the task is settled after a restart? Shapes the check after a crash; a changed table version would set kept tasks aside (BTASK-B23). Route: code
- U5 failures: the check can take 30 seconds. Is a task whose check a stop or crash cut off checked again at the next start, or is that case lost? Shapes what "noted once" promises. Route: owner
- U6 side effects: is a late message whose answer only says that a background task was started checked like any answer, although the task is a question of its own? Shapes whether one request can give a case for the message and one for the task. Route: owner
- U7 side effects: does a background task's question get a log line of its own? CASE-B22 asks one for each question, the function for late results writes none, and a task has no earlier `pending` line. Shapes CASE-B22 or CASE-B23. Route: owner
- U8 existing behaviour: the bot answers every non-text message with the hint (TGB-B6). Does a service message still get it? Shapes TGB-B6. Route: owner
- U9 life cycle: how is an issue opened before this change, which has no new marker, found after an upgrade, so that it gets no second one? Shapes ISS-B9 and what the marker is. Route: owner
- U10 names: the stage `brain` and kinds such as `limit` are on neither closed list (`src/homespeaker/unanswered/cases.py`, lines 56-101), so an issue for a brain failure names them `other`. Are they added? Shapes which failure issues exist and their markers. Route: owner

## Gaps

- G1 spec update: the brain notes the late results of its own runs and no others (waited-for replies left to the bot and the gateway, none for `think`). Owner `docs/specs/question-cases.spec.md`; CASE-B18 to B21 state the function and the once-only rule, but "brain", "think" name no noting there. Findable
- G2 spec gap: a background task as a question of its own, noted once also when settled again after a crash; a cancelled one that did not fail is no case. Owner `docs/specs/question-cases.spec.md`; searched it for "background", "task", "cancel": nothing. Findable
- G3 spec update: a late answer given at a limit is checked, and the check is told of the limit. Owner `docs/specs/question-cases.spec.md` (CASE-B7, B8, B20); searched it for "limit": only the check's time limit. Findable
- G4 spec update: noting in the brain delays and changes nothing, also when the check fails, is slow or the service stops. Owner `docs/specs/question-cases.spec.md`; CASE-B13 and B14 state it in part, CASE-B16 names only the gateway and the bot. Findable
- G5 spec update: words stay out of the log. `docs/specs/question-cases.spec.md` states it. Covered by CASE-B24 and CASE-AC21
- G6 spec update: a check's journal entry holds no words. `docs/specs/question-journal.spec.md` states it. Covered by JRN-B11 and JRN-AC12
- G7 spec update: the settings the `brain` service gets for noting, without the GitHub token. Owner `docs/specs/brain-service.spec.md`; searched `docs/specs/` for "SPEAKER_CASE_DAYS": no row for the brain's service. Findable
- G8 spec update: a Telegram service message is no case. Owner `docs/specs/question-cases.spec.md` (CASE-B5); searched `docs/specs/` for "service message", "pinned": nothing. Findable
- G9 spec update: an issue is found by a marker in its text made of closed-list words, whatever its title. Owner `docs/specs/ability-issues.spec.md` (ISS-B8, B9, B10); searched it for "marker" and "title": no rule of how an issue is found. Findable
- G10 spec update: the setup guide gives the commands for an installation with only the gateway. Owner `docs/specs/case-store.spec.md` (STORE-B10); searched it for "gateway": nothing on the guide's commands. Findable
- G11 spec update: the check counts an answer about another stop or line as `trams: stop not found` or `trams: line not served`, and a bus or unknown line as `trams: line not served`. Owner `docs/specs/question-cases.spec.md` (CASE-B12); searched `docs/specs/` for "bus", "another line": nothing. Findable

## Owner decisions

- U2: Is work that a stop or a crash cut short a case?
  - Options: a) no: only a failure or a checked answer makes a case, as for an interrupted spoken turn; b) yes, when it had begun, as a failure of the brain
  - Default: a
  - If wrong: questions that a restart left unanswered are missing from the cases
- U3: Which words does the case of a background task hold as its question?
  - Options: a) the request line that the chat is shown; b) the task text written for the worker
  - Default: a
  - If wrong: the case says less than the worker was asked, and the check judges against the shorter wording
- U5: A stop or a crash cuts off the check of an ended background task. What then?
  - Options: a) that task's case is lost, as a stop drops the checks of the gateway and the bot; b) the task is kept until its check is done and is checked again at the next start
  - Default: a
  - If wrong: some unanswered tasks are never noted
- U6: Is a late message answer that only says a background task was started checked?
  - Options: a) yes, like any late answer; b) no, a message that started a task is left to its task
  - Default: a
  - If wrong: the check may keep a case for the message beside the one for the task
- U7: Does a background task's question get a log line of its own?
  - Options: a) no, as for other late results; b) yes, one line with its outcome and tools
  - Default: a
  - If wrong: the log does not show what became of tasks
- U8: Does a Telegram service message still get the bot's hint sentence?
  - Options: a) yes, it only leaves no case; b) no, the bot says nothing to it
  - Default: a
  - If wrong: pinning a message keeps drawing an unwanted reply
- U9: How are issues opened before this change recognised?
  - Options: a) the fixed lines their text already holds (ability, or stage and kind) are the marker; b) a new marker, with the exact old title accepted for issues without it; c) a new marker only, and the owner adds it to old issues by hand
  - Default: a
  - If wrong: an old issue whose text was edited gets a second issue
- U10: Are the brain's stage and kinds of failure added to the closed lists that issues name?
  - Options: a) no, issues name them `other` as today; b) yes, `brain` and its own kinds are added
  - Default: a
  - If wrong: unlike failures of the brain share one issue that does not say where they happened

## Route

- Deliver: code
- Route: discovery
