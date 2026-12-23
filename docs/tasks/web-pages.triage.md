# Triage: web-pages

## Task

`docs/tasks/web-pages.task.md`: the smart agent's researcher really reads official pages, and two faults are mended: a background task whose store fails, and a spoken question counted twice after a stop. All in `src/homespeaker/brain/`.

## Acceptance criteria

1. The instructions of a chat message's model and of a background task's model say to give the researcher the complete address, beginning with `https://`, of an official page that should hold the answer, where the model knows it. The text that the model writes for a research task reaches the researcher's request as a user message, unchanged.
2. The researcher's page reading is limited to 25,000 tokens a page, and is still called directly. That of a spoken question stays at 2,500.
3. With every request billed at the most it can cost, a text message and a background task each stay at most at 1.06 dollars and are still answered, with the researcher on either model that has a held price. With Haiku 5.5 as the researcher, a message's first research request is sent as an ordinary request, not as a closing one.
4. With the real models, the answers to the Django/PostgreSQL question and to the ECB question each rest on an official page that was read and that holds the fact. The operator checks this after the run; no test of the repository does.
5. When the store fails at the beginning, during or at the end of a background task's run, the place of the task is free for another task as soon as its run has ended, without a restart: it counts neither among the running nor among the waiting tasks.
6. The chat of such a task gets one message about it as soon as the disk takes files again, while the service still runs: the answer if the run had one, else that the task could not be done. No failure of the store or the journal leaves the end of a task unsent until a restart.
7. The journal holds one entry of such a task once it can be written, with those of its model calls that are known.
8. When a stop of the service cuts short a spoken question whose caller still waits, the journal ends up with one entry of the question, with the brain's model calls in it. The same holds for a text message whose caller waits.
9. A crash, a cancelled question, a pending one and one whose caller has gone are journalled as they are today.

## Intent

- Goal: research answers rest on official pages that were really read; a full disk loses no background task's place, result or cost until a restart; each question cut short by a stop is counted once
- In scope: the instructions on complete addresses; the researcher's page limit of 25,000 tokens; the spending bounds at that limit; a background task whose store or journal fails; the reply to a caller who still waits when a stop cuts the run short
- Out of scope: the page limits of a spoken question; the numbers of searches, page reads and requests; the models; filtering pages by code the model writes; fetching pages with our own code; any change in `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/` or `telegram/`; a test with the real models
- Assumptions:
  - A1: criteria 5 to 7 speak of background tasks only; the late result of a message and a reminder are kept or dropped as today. If wrong: BASK-B16 changes for messages too and more of the service holds results to try again
  - A2: "the store fails" means any error of reading or writing the task store, not only a full disk. If wrong: behaviours and tests are wider than asked
  - A3: a cancelled task still sends nothing when the store fails (BTASK-B13). If wrong: a chat hears of a task it cancelled
  - A4: what the service keeps to try again lives in its memory only; no second store is added. If wrong: a restart while the disk is full loses an answer the owner expected to keep
  - A5: a text message whose caller waits is any request of source `telegram` that a program sends with the client; the bot asks the text agent today, not the brain (`src/homespeaker/telegram/brain.py`). If wrong: criterion 8 asks for a change in `telegram/`, which is out of scope
  - A6: part 3 needs no change in `gateway/`: the gateway already journals a reply that arrived and is not pending, with its model calls (`src/homespeaker/gateway/turn.py`, lines 307-323). If wrong: part 3 is reported as not solvable within the scope
  - A7: the instructions of a spoken question's model are not changed; criterion 1 names chat messages and background tasks only. If wrong: the voice instructions and their behaviour change too
  - A8: the 1.06 dollars of criterion 3 hold where no PDF is read, as in BLIM-AC9 and BLIM-AC21. If wrong: no page limit can meet the criterion, because a PDF is not cut to it

## Existing documents

- `docs/specs/brain.spec.md`: the researcher and what it is given (BRAIN-B9, BRAIN-B10), addresses in the researcher's instructions (BRAIN-B29 to BRAIN-B32); says nothing of the answering model giving an address
- `docs/specs/brain-limits.spec.md`: page limits (BLIM-B18, BLIM-B19, BLIM-AC12), spending (BLIM-B12, BLIM-B30, BLIM-B37, BLIM-B38, BLIM-AC9, BLIM-AC21), the places of background tasks (BLIM-B27, BLIM-B28)
- `docs/specs/brain-tasks.spec.md`: the end of a task, its message, memory and crash recovery (BTASK-B11 to BTASK-B23); says nothing of a failing store while the service runs
- `docs/specs/brain-client.spec.md`: `pending`, stop, crash, a dropped result (BASK-B3 to BASK-B16) and the failed reply (BASK-B9)
- `docs/specs/brain-records.spec.md`: which runs the brain journals, a stopped one among them (BREC-B4, BREC-AC3, BREC-B10)
- `docs/specs/question-journal.spec.md`: the gateway's entry and when it leaves it to the brain (JRN-B2, JRN-B14, JRN-B15), a journal that cannot be written (TGB-B13, JRN-B6)
- `docs/specs/voice-hand-over.spec.md`: what the speaker says of a reply and of an unreachable brain (HAND-B13, HAND-B15, by the capability list)
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: direct calls of the web tools, the page caps by id, the bound of about 1 dollar; its cost table counts pages of 5,000 tokens. No criterion contradicts it
- `docs/adr/brain-runs-background-tasks-itself.adr.md`: a task is a run in the service's process. No criterion contradicts it

## Uncertainties

- U1 actors: does "a text message whose caller waits" include `homespeaker think`, whose only journal entry is the brain's (BREC-B4)? Shapes whether a stop changes what `think` gets and who records it. Route: docs
- U2 side effects: what does a person at the speaker hear when a stop cuts short the handed-over question? Today the closed connection counts as an absent brain and the text agent answers in its place (HAND-B15). Shapes the reply on a stop, and whether the question counts as failed. Route: owner
- U3 failures: what does the failed reply on a stop say, which stage and kind does it name, and does it name the reminders and tasks the run changed? Shapes the behaviour of that reply. Route: docs
- U4 scope: when the task store works and only the outbox cannot be written, is a task's message tried again too, or dropped as BASK-B16 says? Shapes how much of BASK-B16 and BASK-AC13 changes. Route: docs
- U5 existing behaviour: a full disk also stops the write to the chat's memory; is a sent message added to memory while the service still runs, or only at the next start as today (BTASK-B17)? Shapes whether memory is tried again. Route: docs
- U6 life cycle: a stop or restart before the disk takes files finds the task still kept as running, so its chat is told it was not finished (BASK-B14) although its run had ended, against BTASK-B21. Is that accepted, and does a stop try once more first? Shapes BTASK-B21 and what a stop does. Route: docs
- U7 limits: is an entry that the journal refuses because the month's file is full (JRN-B6) tried again? Shapes what "once it can be written" covers. Route: docs
- U8 limits: how often does the service try again, so that "as soon as the disk takes files again" can be checked? Detail of the interval. Route: plan
- U9 limits: with which answering model, memory size and earlier spending is "a message's first research request" of criterion 3 measured? Detail of the test's setup. Route: plan
- U10 data: how are the figures of the harness decision record, counted at 5,000 tokens a page, brought up to date? Detail of the documents' upkeep. Route: plan
- U11 names: which failure kind do the journal entry of a task with a failing store and the warnings name? Detail. Route: plan

## Gaps

- G1 spec gap: the answering model of a chat message and of a background task gives the researcher the complete address of an official page. Owner: `docs/specs/brain.spec.md`. Searched `docs/specs/` for "address", "https": only the researcher's own instructions (BRAIN-B29, BRAIN-B30). Findable
- G2 existing behaviour: the text written for a research task reaches the researcher as a user message, unchanged. Owner: `docs/specs/brain.spec.md`. BRAIN-B10 gives the researcher the task, and states neither "user message" nor "unchanged". Findable
- G3 spec update: the researcher's page limit. `docs/specs/brain-limits.spec.md` states 5,000 tokens (BLIM-B18, BLIM-AC12). Findable
- G4 existing behaviour: page reading is called directly (`src/homespeaker/brain/assistant.py`, lines 129-140). Owner: `docs/specs/brain-limits.spec.md`. Searched `docs/specs/` for "allowed_callers", "direct": no behaviour. Findable
- G5 spec update: the spending bound of a text message at the larger page. `docs/specs/brain-limits.spec.md` states it. Covered by BLIM-B12 and BLIM-AC9
- G6 spec update: the spending bound of a background task at the larger page. `docs/specs/brain-limits.spec.md` states it. Covered by BLIM-B30 and BLIM-AC21
- G7 spec gap: a message's first research request on Haiku 5.5 fits the money as an ordinary request. Owner: `docs/specs/brain-limits.spec.md`. BLIM-B9, BLIM-B12 and BLIM-B38 say how it is checked, none that it fits. Findable
- G8 spec gap: a task whose store fails frees its place, and is neither listed nor cancellable, once its run has ended. Owner: `docs/specs/brain-tasks.spec.md`. Searched `docs/specs/` for "store fails", "full", "disk", "cannot be written": nothing on the task store. Findable
- G9 spec update: the end of a task is kept and its message tried again until the disk takes it, once only. Owner: `docs/specs/brain-tasks.spec.md` (BTASK-B15); BASK-B16 and BASK-AC13 of `docs/specs/brain-client.spec.md` drop it today. Findable
- G10 spec gap: the journal entry of a task is tried again until it is written, once only. Owner: `docs/specs/brain-records.spec.md`. BREC-B4 and BREC-B10 cover no failing journal; TGB-B13 only warns. Findable
- G11 existing behaviour: a task's model call that the store cannot keep is still held by its run (`src/homespeaker/brain/recorder.py`, lines 166-168), so it is a known call. Owner: `docs/specs/brain-records.spec.md`. Searched it for "store", "cannot": nothing. Findable
- G12 spec update: a caller that still waits when a stop cuts its run short gets a failed reply with the model calls; today the connection closes (`src/homespeaker/brain/service.py`, lines 194-196). Owner: `docs/specs/brain-client.spec.md` (BASK-B9 and BASK-B15 state it only in part). Findable
- G13 spec update: the brain adds no journal entry for a stopped run whose caller got that reply. `docs/specs/brain-records.spec.md` states that it adds one (BREC-B4, BREC-AC3). Findable

## Owner decisions

- U2: When the service stops while the speaker still waits for the brain, what should the person hear?
  - Options: a) the brain's short sentence that the work was not finished, spoken as any reply of the brain; b) as today, the text agent's own answer, with the brain's model calls still counted once
  - Default: a
  - If wrong: after a stop the person hears an apology instead of an answer and the question is noted as failed; moving to b) changes the reply's contract again

## Route

- Deliver: code
- Route: discovery
