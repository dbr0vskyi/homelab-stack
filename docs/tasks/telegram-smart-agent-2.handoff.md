# Hand-off: telegram-smart-agent-2

## Problem

The Telegram bot answers with the speaker's text agent, which keeps no memory and lacks the abilities of the smart agent. The task has the bot ask `homespeaker brain` through its socket client instead, while each question's cost is still counted once, a failure is still said to the person, and the bot sends a person's words nowhere new (`docs/tasks/telegram-smart-agent.task.md`).

## Gaps closed

- G1: `docs/specs/telegram-bot.spec.md` (TGB-B2, TGB-B3, TGB-B5, TGB-B6, TGB-B19, TGB-B24, TGB-B25, TGB-B26, TGB-B27, TGB-B30, TGB-B31, TGB-B39, TGB-B41; TGB-AC48)
- G2: `docs/specs/telegram-bot.spec.md` (TGB-B16, TGB-B40, TGB-B43, TGB-B44, TGB-B45; TGB-AC4, TGB-AC43, TGB-AC45, TGB-AC46, TGB-AC47); the bot's three trace behaviours and their criteria are removed, as the brain traces its own runs (BREC-B5, BREC-B8)
- G3: `docs/specs/brain-client.spec.md` (BASK-B17, BASK-AC14)
- G4: no edit, BASK-B4 and BASK-AC3 state it
- G5: no edit, OUT-B1 and OUT-AC1 state it
- G6: `docs/specs/trace-store.spec.md` (TRC-B12, TRC-AC11)
- G7: `docs/specs/question-journal.spec.md` (JRN-B3, JRN-B12, JRN-B18; JRN-AC3, JRN-AC20, JRN-AC21)
- G8: (a) no edit, BREC-B4 and BREC-AC3 state it; (b) `docs/specs/agent-traces.spec.md`: the pointer to the bot's spec for a bot question's trace is removed, and the row that names the brain's records stays
- G9: `docs/specs/owner-alerts.spec.md` (TGB-B10, ALR-B1, ALR-B10, ALR-AC12, ALR-AC13); the alert's two old price behaviours and their criterion are removed, and `docs/specs/question-journal.spec.md` no longer says that another spec chooses the alert's prices. ALR-B10 is what criterion 7 asks of the setup guide about the alerts
- G10: `docs/specs/question-cases.spec.md` (CASE-B1, CASE-B2, CASE-B3, CASE-B7, CASE-B22; CASE-AC7, CASE-AC19, CASE-AC33)
- G11: no edit, CASE-B19 and CASE-AC17 state that a pending question is not noted, and CASE-B23 and CASE-AC20 its log line
- G12: `docs/specs/voice-hand-over.spec.md` (HAND-B6, HAND-AC3)
- G13: `docs/specs/overview.spec.md`, its Purpose

## Uncertainties closed

- U1: Assumed: the bot sets no time limit of its own. The brain answers `pending` after the bot's 60 seconds from a timer that does not depend on the run (`src/homespeaker/brain/service.py`, lines 181-188; BASK-B3), a brain that is absent or stops closes the connection (BASK-B8, BASK-B17), and the criteria ask for no other limit (task lines 11, 12, 16). So only a brain process that hangs as a whole could hold a connection without a reply; the health check (BSVC-B4) reports it and nothing restarts it. If wrong: such a process holds its chat until the brain is restarted, and a behaviour that bounds the bot's wait is added, with its sentence, journal line and case.
- U2: Assumed: the bot promises an order only for the replies that it sends itself (answer, failure sentence, pending text), which its lock of one question per chat gives (`src/homespeaker/telegram/bot.py`, lines 73-75 and 99-111; task line 5; TGB-AC18). A late result arrives through the outbox when its run ends (BASK-B4), with no promised place among the replies sent after the pending text; the brain still works on one message of a conversation at a time (BRAIN-B7). If wrong: the bot has to hold a chat's later replies until the late result is delivered, which changes the lock and the delivery, and TGB-B19 and TGB-AC18 are rewritten.

## Changed documents

- `docs/specs/telegram-bot.spec.md`
- `docs/specs/brain-client.spec.md`
- `docs/specs/question-journal.spec.md`
- `docs/specs/owner-alerts.spec.md`
- `docs/specs/question-cases.spec.md`
- `docs/specs/voice-hand-over.spec.md`
- `docs/specs/trace-store.spec.md`
- `docs/specs/agent-traces.spec.md`
- `docs/specs/overview.spec.md`
- `docs/tasks/telegram-smart-agent-2.triage.md`: the gap rows G2, G8 and G9 now describe in words the behaviours and criteria that are removed, since their ids are defined by no spec; the criteria and the intent are as they were

## Decisions

- No decision record: the triage note lists no owner decision, and no gap chooses between designs
- For a failure the bot sends the reply's own sentence, as it sends any reply's text (TGB-B5, TGB-B25)
- The bot traces nothing, so its service gets no address and no key of Phoenix (criterion 5; TGB-B16)
- The stop grace period is stated against the wait, not as a number (TGB-B40)

## Inferred behaviours

- BASK-B17: read in `src/homespeaker/brain/service.py` (lines 194-196), `src/homespeaker/brain/server.py` (lines 72-75) and `src/homespeaker/brain/client.py` (lines 61-71)
- TGB-B19, its scenarios on the order of one chat's replies and on a second question after a pending one: read in `src/homespeaker/telegram/bot.py` (lines 73-75 and 99-111)
- TGB-B30, its scenario on a late result: from the neighbouring specs (BASK-B4, OUT-B12)
- ALR-B1, a web search of a model with no price counts: read in `src/homespeaker/costs.py` (lines 21-50), tested in `tests/test_costs.py` (lines 119-123)
- CASE-B7 and CASE-B22, a bot question has no tool calls: read in `src/homespeaker/brain/messages.py` (lines 47-57), whose reply holds none

## Open questions

- None

## Left to the plan

- The short message of criterion 2 (U3): TGB-B5 and TGB-B25 send the reply's own text, and the sentences are the brain's (`src/homespeaker/brain/service.py`, lines 55-59; `src/homespeaker/brain/messages.py`, line 17)
- The number of the stop grace period (U4): TGB-B40 asks for more than 60 seconds; sending and the journal line need time too, and each question queued behind one in a chat can wait 60 seconds more. A bot killed during a wait loses its connection, so the brain stops that run (BASK-B6)
- What the test of criterion 5 observes (U5): TGB-AC45
- Stages and kinds such as `brain`, `connection` and `limit` are on no closed list, so an issue says `other` (U6; `src/homespeaker/unanswered/cases.py`, lines 56-101)
- The bot passes no `pending` to the notes, unpacks a failure as a pair and reads `tool_calls` from the reply (`src/homespeaker/telegram/bot.py`, lines 117-136); the brain's reply has a `Failure` object and no tool calls
- The `telegram` program loads neither LangChain nor Deep Agents (BSVC-B9), so it takes only the client and its messages from the brain
- Texts to make true beside the specs: the setup guide (lines 139, 149, 157, 189, 222, and where it says to recreate the bot for the Phoenix key), `README.md` line 95, the comments of `docker-compose.yml` (lines 357, 386, 389-391) and of `.env.example` (lines 61-64)
- Tests that carry a removed criterion's id go or are rewritten (`tests/test_telegram_bot.py`, lines 750-820; `tests/test_telegram_watch.py`, lines 332-342)
- No Compose dependency ties `telegram` to `brain` (assumption A3), and the setup scripts start the brain only with `ENABLE_BRAIN` (A2, BSVC-B8): with the bot alone, each question gets the sentence that the brain cannot be reached
- A reply that the brain wrote and the bot could not read (a broken connection, a line over 4 MB) leaves that run's model calls in no entry
- A late result can be lost: a crash of the brain tells nobody (BASK-B13), and an outbox that cannot be written drops it (BASK-B16)
- A waited question that a stop cuts short can have two journal lines, which the daily message counts as two questions (`src/homespeaker/telegram/watch.py`, lines 207-219); criterion 3 allows the second line
- A question that the brain answers by starting a task or setting a reminder is checked with no tool calls, and the check may find it unanswered
- With `SPEAKER_CASE_DAYS=0` the bot asks Claude nothing, yet TGB-B1 still needs the key
- The bot's start warns only for an unpriced `SPEAKER_LLM_MODEL` (ALR-B2), not for the models of the brain, whose tokens then count nothing (ALR-B1); the warning's words say that such calls cost nothing, though their web searches now count (`src/homespeaker/telegram/bot.py`, lines 278-281)

## Reach

- `src/homespeaker/telegram/bot.py` (lines 99-136 and 247-281): asks, sends, journals, notes and builds the program
- `src/homespeaker/telegram/watch.py` (lines 147-161 and 239-246): the spending alert and the bot's own `cost`
- `src/homespeaker/brain/messages.py` (lines 17-57): the `Incoming` and `Reply` that replace the bot's own
- `src/homespeaker/brain/service.py` (lines 166-197 and 437-456): what the bot gets back, pending, failed or cut off
- `src/homespeaker/brain/server.py` (lines 61-80): writes no reply for a cancelled run
- `src/homespeaker/unanswered/notes.py` (lines 31-73 and 228-246): takes the bot's question with its failure and its pending mark
- `src/homespeaker/unanswered/cases.py` (lines 56-132): the lists that name a failure's stage and kind
- `config/gateway/Dockerfile` (lines 19-25): `telegram` and `brain` both run as its user 1000, and the brain's socket is open to its own user alone (`src/homespeaker/brain/server.py`, line 57)

## Reading list

- `docs/specs/telegram-bot.spec.md` (TGB-B2, TGB-B5, TGB-B16, TGB-B19, TGB-B24, TGB-B39, TGB-B40, TGB-B43, TGB-B44, TGB-B45; TGB-AC41, TGB-AC42, TGB-AC43, TGB-AC45, TGB-AC46, TGB-AC47, TGB-AC48): the bot's behaviour after the change
- `docs/specs/brain-client.spec.md` (BASK-B3, BASK-B4, BASK-B8, BASK-B9, BASK-B17): what the client gives the bot
- `docs/specs/question-journal.spec.md` (JRN-B3, JRN-B12, JRN-B18; JRN-AC3, JRN-AC20, JRN-AC21): which entries the bot adds
- `docs/specs/owner-alerts.spec.md` (TGB-B10, ALR-B1, ALR-B2, ALR-B10, ALR-AC12, ALR-AC13): the cost the alert takes and what the setup guide says of it
- `docs/specs/question-cases.spec.md` (CASE-B1, CASE-B2, CASE-B7, CASE-B22; CASE-AC33): what a bot question is noted with
- `src/homespeaker/telegram/bot.py` (lines 22-30, 66-83, 99-136, 247-281): the code that changes
- `src/homespeaker/telegram/brain.py` (lines 14-74): what is removed
- `src/homespeaker/brain/client.py` (lines 39-71): `ask` and what it returns when the brain is not there
- `src/homespeaker/brain/messages.py` (lines 17-57): the types the bot passes and reads
- `src/homespeaker/brain/service.py` (lines 55-63, 166-197, 410-466): the sentences, the wait and the journalled runs
- `src/homespeaker/unanswered/notes.py` (lines 31-73, 228-246): the question handed on and its `pending`
- `src/homespeaker/unanswered/cases.py` (lines 56-132): the closed lists of stages and kinds
- `src/homespeaker/telegram/watch.py` (lines 147-161, 207-246): where `cost` is replaced
- `src/homespeaker/costs.py` (lines 21-50): `entries_cost`
- `docker-compose.yml` (lines 357-450): the `telegram` service and the `brain` service's socket folder
- `.env.example` (lines 61-65): a comment that names the bot
- `docs/setup-guide.md` (lines 137-222, 238-243, 287-305): the bot and smart-agent steps to make true
- `README.md` (lines 6, 95): what the bot is said to do
- `tests/test_telegram_bot.py` (lines 33, 306-329, 637-820): tests that patch the text agent or check the bot's traces
- `tests/test_gateway_compose.py` (lines 81-92, 178-266): the services' secrets, mounts and grace period
- `tests/test_trace_store.py` (lines 200-218): expects a Phoenix address for `telegram`
- `tests/test_telegram_watch.py` (lines 19, 63-66, 145-205, 321-342): tests of `cost` and of the old price rules
- `tests/test_costs.py` (lines 119-153): the alert's sum with searches
- `tests/test_stages.py` (lines 93-118): runs the bot with a text agent and expects no brain request
- `tests/test_tracing.py` (lines 45, 927-964): imports `voice_agent` and uses it to prove that a bot question's trace says Telegram (TRACE-AC1), which the brain's trace now has to prove
