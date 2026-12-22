# Hand-off: telegram-bot

## Problem

The branch holds a hand-written draft of the Telegram bot to be checked against 13 criteria, and its single spec left most of the bot's rules unstated. The rules are now in four specs (bot, owner alerts, outbox, question journal) and in changes to four others. Telegram gives at most 100 waiting updates without taking them from the bot, so `--list-accounts` cannot list every account that wrote: TGB-B15 stops at 100, TGB-B37 has the command say so and TGB-B38 has it leave the messages waiting. The code does not yet print that line, and no test holds these three at the limit; see Left to the plan.

## Gaps closed

- G1: `docs/specs/telegram-bot.spec.md` (TGB-B24, TGB-B25, TGB-B2, TGB-B5)
- G2: `docs/specs/outbox.spec.md` (TGB-B18, OUT-B1 to OUT-B9) and `docs/specs/telegram-bot.spec.md` (TGB-B23)
- G3: `docs/specs/question-journal.spec.md` (JRN-B5, JRN-B6, JRN-B7, TGB-B13, TGB-B14)
- G4: `docs/specs/question-journal.spec.md` (JRN-B2, JRN-B3, JRN-B4)
- G5: `docs/specs/telegram-bot.spec.md` (TGB-B12)
- G6: `docs/specs/telegram-bot.spec.md` (TGB-B35)
- G7: `docs/specs/telegram-bot.spec.md` (TGB-B22, TGB-B31), resting on `docs/research/telegram-polling-across-restarts.rsrch.md`
- G8: `docs/specs/owner-alerts.spec.md` (TGB-B10, ALR-B1, ALR-B2)
- G9: `docs/specs/tram-departures.spec.md` (TRAM-B38)
- G10: `docs/specs/overview.spec.md` (SYS-B8, SYS-B9, SYS-B10)
- G11: `docs/specs/settings.spec.md` (CFG-B9, CFG-B10), with the comma rule taken out of TURN-B16's scenario in `docs/specs/voice-turn.spec.md`
- G12: `docs/specs/telegram-bot.spec.md` (TGB-B28, TGB-B29)
- G13: `docs/specs/telegram-bot.spec.md` (TGB-B20)
- G14: `docs/specs/telegram-bot.spec.md` (TGB-B1, TGB-B15, TGB-B32, TGB-B33, TGB-B34, TGB-B36, TGB-B37, TGB-B38), resting on the research note
- G15: `docs/specs/telegram-bot.spec.md` (TGB-B27)
- G16: `docs/specs/telegram-bot.spec.md` (TGB-B21), resting on the research note
- G17: `docs/specs/telegram-bot.spec.md` (TGB-B26)
- G18: `docs/specs/owner-alerts.spec.md` (ALR-B3)
- G19: `docs/specs/owner-alerts.spec.md` (ALR-B4)

## Uncertainties closed

- U1: Assumed: default a). `--list-accounts` lists only accounts whose message no running bot has fetched, among the 100 oldest waiting updates (TGB-B15, TGB-B37), and the owner runs it while the bot is stopped (TGB-B35). If wrong: the owner stops the bot and has the account write again, and criterion 12 holds only for messages no bot has fetched
- U2: Assumed: default a). A refused outbox message is kept, tried again and holds back the later ones (OUT-B6). If wrong: one blocked chat stops every later message of the home until the owner removes the file
- U3: Assumed: default a). An answer that did not arrive is not sent later (TGB-B30); only a bot that dies between fetching a question and its next request to Telegram gets the question once more (research note, conclusion 3). If wrong: an answer is silently lost when the network drops or the bot restarts while answering
- U4: Assumed: default a). A partly sent outbox message is sent whole again (OUT-B7). If wrong: the reader sees parts of a long message twice
- U5: Assumed: default a). The 3 minutes are counted from what the running bot has seen, so a restart starts them over (TGB-B7). If wrong: the alert comes later than 3 minutes after the outage began, and never while the bot restarts more often than that

## Changed documents

- `docs/specs/telegram-bot.spec.md`: TGB-B1, TGB-B2, TGB-B5, TGB-B11, TGB-B12 and TGB-B15 rewritten or given new scenarios; TGB-B20 to TGB-B38 new; TGB-AC19 to TGB-AC40 new. Split for its size limit: TGB-B7 to TGB-B10 (TGB-AC7 to TGB-AC9), TGB-B13, TGB-B14 (TGB-AC12, TGB-AC13, TGB-AC15) and TGB-B18 (TGB-AC16) moved out with their ids
- `docs/specs/owner-alerts.spec.md`: new, prefix ALR; TGB-B7, TGB-B9 and TGB-B10 (rewritten), TGB-B8, ALR-B1 to ALR-B4
- `docs/specs/outbox.spec.md`: new, prefix OUT; TGB-B18 (rewritten), OUT-B1 to OUT-B9
- `docs/specs/question-journal.spec.md`: new, prefix JRN; TGB-B13, TGB-B14 (rewritten), JRN-B1 to JRN-B7
- `docs/specs/overview.spec.md`: SYS-B8 to SYS-B10, SYS-AC8 to SYS-AC10 and the three new specs in the Purpose
- `docs/specs/settings.spec.md`: CFG-B9, CFG-B10, CFG-AC10, CFG-AC11
- `docs/specs/voice-turn.spec.md`: a scenario of TURN-B16 links CFG-B9 instead of restating it, and the `settings.spec.md` row under Depends on says so
- `docs/specs/tram-departures.spec.md`: TRAM-B38, TRAM-AC47
- `docs/research/telegram-polling-across-restarts.rsrch.md`: new

## Decisions

- U1: default taken a
- U2: default taken a
- U3: default taken a
- U4: default taken a
- U5: default taken a
- The listing leaves every waiting message for the bot, so it reads at most 100 updates and says when its list may be cut short (TGB-B15, TGB-B37, TGB-B38; the code step sent the task back for this)

## Inferred behaviours

- TGB-B5 (widened from a failed model call to any failure of the turn): read `src/homespeaker/voice/stages.py` (52-71), `src/homespeaker/telegram/brain.py` (65-68)
- TGB-B11 (an alert that stops being due is not sent): read `src/homespeaker/telegram/watch.py` (96-140)
- TGB-B15 (the stop at 100 updates): research note F5; read `src/homespeaker/telegram/bot.py` (222-240)
- TGB-B20: tested `tests/test_telegram_bot.py` (303-315); read `src/homespeaker/telegram/bot.py` (210-212, 229-231)
- TGB-B21: read `src/homespeaker/telegram/bot.py` (206-209); research note F2
- TGB-B22: read `src/homespeaker/telegram/bot.py` (207-209); research note F1
- TGB-B23 (the outbox part): tested `tests/test_telegram_bot.py` (436-455); read `src/homespeaker/telegram/bot.py` (108-115, 144-145)
- TGB-B24: tested `tests/test_telegram_bot.py` (494-512); read `src/homespeaker/telegram/bot.py` (82-84, 103-105)
- TGB-B25: read `src/homespeaker/telegram/bot.py` (85-96), `src/homespeaker/telegram/brain.py` (39-45)
- TGB-B26: read `src/homespeaker/telegram/brain.py` (52-58), `src/homespeaker/agent.py` (86)
- TGB-B27: read `src/homespeaker/telegram/bot.py` (81, 118-132)
- TGB-B28: read `src/homespeaker/telegram/brain.py` (57-64); AGT-B15
- TGB-B29: read `src/homespeaker/telegram/brain.py` (59-64)
- TGB-B30: read `src/homespeaker/telegram/bot.py` (85-96); research note F3
- TGB-B31: read `src/homespeaker/telegram/bot.py` (37-38, 207-209); research note F4
- TGB-B32: tested `tests/test_telegram_bot.py` (335-345); read `src/homespeaker/cli.py` (215-229)
- TGB-B33, TGB-B34: read `src/homespeaker/telegram/bot.py` (227-240)
- TGB-B36: read `src/homespeaker/cli.py` (187-224)
- TGB-B37: research note F5; not in the code yet (`src/homespeaker/telegram/bot.py`, 235-240)
- TGB-B38: read `src/homespeaker/telegram/bot.py` (222-225); research note F3, F5
- OUT-B1: read `src/homespeaker/outbox.py` (35-49); passed by name is triage A1
- OUT-B2: tested `tests/test_outbox.py` (47-53)
- OUT-B3, OUT-B4: read `src/homespeaker/outbox.py` (36-49)
- OUT-B5: tested `tests/test_outbox.py` (36-45); read `src/homespeaker/outbox.py` (54-60)
- OUT-B7: read `src/homespeaker/telegram/bot.py` (138-148)
- ALR-B1: read `src/homespeaker/telegram/watch.py` (171-178)
- ALR-B2: read `src/homespeaker/telegram/bot.py` (199-202)
- ALR-B4: read `src/homespeaker/telegram/watch.py` (87-94)
- JRN-B2: tested `tests/test_journal.py` (140-220); read `src/homespeaker/gateway/turn.py` (163-180)
- JRN-B3: tested in part `tests/test_telegram_bot.py` (257-301); read `src/homespeaker/telegram/bot.py` (77-96)
- JRN-B4: read: only `src/homespeaker/gateway/service.py` (84) and `src/homespeaker/telegram/bot.py` (175) make a journal
- JRN-B6: read `src/homespeaker/journal.py` (28-30, 123-125)
- CFG-B9, CFG-B10: read `src/homespeaker/settings.py` (80-90), `src/homespeaker/cli.py` (27-40)
- SYS-B8, SYS-B9, SYS-B10: read `scripts/lib/services.sh` (24-26, 46-72, 124-127), `scripts/setup.sh` (34-35, 54-59)

## Open questions

- More than 100 waiting updates: criterion 12 asks for each account that wrote in the last day, and Telegram gives the later ones only by taking the first from the bot. Options: a) list the accounts of the 100 oldest and say the list may be cut short, so the bot still answers every waiting text; b) read them all, so every account is listed, and the bot never answers the texts read. Until answered: a

## Left to the plan

- TGB-B37 needs a code change: `list_accounts` prints no line when Telegram gives 100 updates (`src/homespeaker/telegram/bot.py`, 227-240). It counts what Telegram returns, not the accounts found or the messages with a sender
- TGB-AC38 to TGB-AC40 need tests, and the fake Telegram hands out every waiting update at once whatever it is asked (`tests/test_telegram_bot.py`, 112-119): it has to give at most 100 and drop those below an `offset`, or these tests cannot fail
- The words of the TGB-B37 line, and whether it or the setup guide says how to reach an account behind 100 updates: they leave Telegram when a running bot fetches them or after a day, and the account then writes again
- U6: criterion 13 and the failed-download record: it is written in place, and an unreadable one holds nothing back (`src/homespeaker/trams/timetable.py`, 204-205, 222-230)
- One departures answer makes several reads and may mix the old and the new timetable (`src/homespeaker/trams/board.py`, 76-91); two processes can both download it
- Alerts are not split, so one longer than a Telegram message would be refused at every check (`src/homespeaker/telegram/bot.py`, 175-177)
- A long message is cut every 4096 characters, also inside a word (`src/homespeaker/telegram/bot.py`, 108-115)
- An outbox message or alert is sent twice if the bot stops after sending and before it removes the file or saves its state; a missing or damaged state file repeats alerts
- A file in the outbox that the bot may not open, such as another user's (triage A2), is not dropped and holds back all later ones
- Messages left while the bot is switched off pile up without limit; `ENABLE_TELEGRAM=false` does not stop a running container
- Two bots on one data folder would both send the outbox and the alerts
- An agent that raises instead of replying leaves the chat with nothing and the journal with no entry (`src/homespeaker/telegram/bot.py`, 77-96)
- On a stop, a trace under way is not awaited and a question under way adds no journal entry; the `telegram` service has no `stop_grace_period`
- A token revoked while the bot runs was not read; a rejected one under `restart: unless-stopped` restarts over and over
- `scripts/manage.sh start` does not start the bot

## Reach

- `src/homespeaker/voice/stages.py` (41-71): the turn that the stand-in agent runs, shared with the gateway
- `src/homespeaker/agent.py` (168-200): the failure causes that become the journal's kind
- `src/homespeaker/records.py` (13, 80): the model calls and failed turns the journal is made from
- `src/homespeaker/tracing.py` (51-90): sends the bot's traces
- `src/homespeaker/agent_evaluation.py` (28): the prices the cost uses
- `src/homespeaker/redaction.py` (30-55): masks the token around both telegram commands
- `src/homespeaker/gateway/control.py` (83-100): the status request of the speaker alert
- `src/homespeaker/trams/board.py` (75-91): the queries over the replaced timetable

## Reading list

- `docs/specs/telegram-bot.spec.md` (TGB-B1 to TGB-B38, TGB-AC38 to TGB-AC40): the bot's behaviours and criteria; TGB-B15, TGB-B37 and TGB-B38 are the listing at Telegram's limit
- `docs/specs/owner-alerts.spec.md` (TGB-B7 to TGB-B10, ALR-B1 to ALR-B4): the alerts
- `docs/specs/outbox.spec.md` (TGB-B18, OUT-B1 to OUT-B9): the outbox contract
- `docs/specs/question-journal.spec.md` (JRN-B1 to JRN-B7, TGB-B13, TGB-B14): the journal
- `docs/specs/overview.spec.md` (SYS-B8 to SYS-B10): setup of an enabled bot
- `docs/specs/settings.spec.md` (CFG-B9, CFG-B10): the list settings
- `docs/specs/tram-departures.spec.md` (TRAM-B38): the replaced timetable
- `docs/research/telegram-polling-across-restarts.rsrch.md` (F1 to F5): what Telegram and the library do, which a fake Telegram does not show; F5 is the limit of 100
- `docs/tasks/telegram-bot.triage.md` (criteria, A1 to A5): the task's criteria and assumptions
- `docs/plans/telegram-bot.plan.md` (R16, rows 5.x, its "Left to the plan"): the rows to extend; its line on the first batch gave the limit no row
- `docs/tasks/telegram-bot.report.md` (AC 12, Deviations): why AC 12 is open
- `src/homespeaker/telegram/bot.py` (49-240): handlers, delivery, start and, at 216-240, the listing to change
- `src/homespeaker/telegram/brain.py` (19-71): the agent contract and the trace
- `src/homespeaker/telegram/watch.py` (55-178): the alerts and their state
- `src/homespeaker/outbox.py` (25-61): leaving and reading messages
- `src/homespeaker/journal.py` (26-149): the size and age bounds
- `src/homespeaker/gateway/turn.py` (103-107, 163-193): where a spoken turn is journalled
- `src/homespeaker/cli.py` (187-230, 325-331): the telegram command and its needed settings
- `src/homespeaker/settings.py` (80-90, 152-185): the list settings
- `src/homespeaker/trams/timetable.py` (166-232, 263-273): download and replacement
- `tests/test_telegram_bot.py` (62-153, 335-385): the fake Telegram, which gives every update at once, and the listing tests
- `tests/test_telegram_watch.py` (71-294): the alerts' tests with a moved clock
- `tests/test_journal.py` (62-232): age, two writers, failure and spoken entries
- `tests/test_outbox.py` (17-71): the outbox tests
- `tests/test_trams_timetable.py` (626-660): two refreshes at once
- `tests/test_gateway_compose.py` (131-255): the Compose, setup-guide and setup tests
- `scripts/lib/services.sh` (24-72, 124-127): storage and start of the bot
- `scripts/setup.sh` (27-60): which commands prepare and start
- `docker-compose.yml` (295-331): the `telegram` service
- `docs/setup-guide.md` (122-142): the Telegram part of the guide
