# Hand-off: telegram-bot

## Problem

The branch holds a hand-written draft of the Telegram bot to be checked against 13 criteria, and its single spec left most of the bot's rules unstated. The rules are now in four specs (bot, owner alerts, outbox, question journal) and in changes to four others. As far as it was read, the code follows them except for the journal's age bound (TGB-B14) and, by a few seconds, the retry time of an alert (TGB-B11); see Left to the plan.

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
- G14: `docs/specs/telegram-bot.spec.md` (TGB-B1, TGB-B15, TGB-B32, TGB-B33, TGB-B34, TGB-B36)
- G15: `docs/specs/telegram-bot.spec.md` (TGB-B27)
- G16: `docs/specs/telegram-bot.spec.md` (TGB-B21), resting on the research note
- G17: `docs/specs/telegram-bot.spec.md` (TGB-B26)
- G18: `docs/specs/owner-alerts.spec.md` (ALR-B3)
- G19: `docs/specs/owner-alerts.spec.md` (ALR-B4)

## Uncertainties closed

- U1: Assumed: default a). `--list-accounts` lists only accounts whose message no running bot has fetched, and the owner runs it while the bot is stopped (TGB-B15, TGB-B35). If wrong: the owner stops the bot and has the account write again, and criterion 12 holds only for messages no bot has fetched
- U2: Assumed: default a). A refused outbox message is kept, tried again and holds back the later ones (OUT-B6). If wrong: one blocked chat stops every later message of the home until the owner removes the file
- U3: Assumed: default a). An answer that did not arrive is not sent later (TGB-B30); only a bot that dies between fetching a question and its next request to Telegram gets the question once more (research note, conclusion 3). If wrong: an answer is silently lost when the network drops or the bot restarts while answering
- U4: Assumed: default a). A partly sent outbox message is sent whole again (OUT-B7). If wrong: the reader sees parts of a long message twice
- U5: Assumed: default a). The 3 minutes are counted from what the running bot has seen, so a restart starts them over (TGB-B7). If wrong: the alert comes later than 3 minutes after the outage began, and never while the bot restarts more often than that

## Changed documents

- `docs/specs/telegram-bot.spec.md`: TGB-B1, TGB-B2, TGB-B5, TGB-B11, TGB-B12 and TGB-B15 rewritten or given new scenarios; TGB-B20 to TGB-B36 new; TGB-AC19 to TGB-AC37 new. Split for its size limit: TGB-B7 to TGB-B10 (TGB-AC7 to TGB-AC9), TGB-B13, TGB-B14 (TGB-AC12, TGB-AC13, TGB-AC15) and TGB-B18 (TGB-AC16) moved out with their ids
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

## Inferred behaviours

- TGB-B5 (widened from a failed model call to any failure of the turn): read `src/homespeaker/voice/stages.py` (52-71), `src/homespeaker/telegram/brain.py` (65-68)
- TGB-B11 (an alert that stops being due is not sent): read `src/homespeaker/telegram/watch.py` (92-136)
- TGB-B20: tested `tests/test_telegram_bot.py` (208-215); the `--list-accounts` path read in `src/homespeaker/telegram/bot.py` (223-225)
- TGB-B21: read `src/homespeaker/telegram/bot.py` (200-203); research note F2
- TGB-B22: read `src/homespeaker/telegram/bot.py` (201-203, 216-219); research note F1
- TGB-B23 (the outbox part): read `src/homespeaker/telegram/bot.py` (108-111, 139-141); answers tested `tests/test_telegram_bot.py` (145-159)
- TGB-B24: tested in part `tests/test_telegram_bot.py` (256-273); read `src/homespeaker/telegram/bot.py` (82-84, 103-105)
- TGB-B25: read `src/homespeaker/telegram/bot.py` (85-96), `src/homespeaker/telegram/brain.py` (39-45)
- TGB-B26: read `src/homespeaker/telegram/brain.py` (52-58), `src/homespeaker/agent.py` (86)
- TGB-B27: read `src/homespeaker/telegram/bot.py` (81, 114-128)
- TGB-B28: read `src/homespeaker/telegram/brain.py` (57-64); AGT-B15
- TGB-B29: read `src/homespeaker/telegram/brain.py` (59-64)
- TGB-B30: read `src/homespeaker/telegram/bot.py` (85-96); research note F3
- TGB-B31: read `src/homespeaker/telegram/bot.py` (37-38, 201-203); research note F4
- TGB-B32: tested `tests/test_telegram_bot.py` (218-227); read `src/homespeaker/cli.py` (215-229)
- TGB-B33, TGB-B34: read `src/homespeaker/telegram/bot.py` (221-234)
- TGB-B36: read `src/homespeaker/cli.py` (187-224)
- OUT-B1: read `src/homespeaker/outbox.py` (35-49); passed by name is triage A1
- OUT-B2: tested `tests/test_outbox.py` (30-32)
- OUT-B3, OUT-B4: read `src/homespeaker/outbox.py` (36-49)
- OUT-B5: tested `tests/test_outbox.py` (23-27); read `src/homespeaker/outbox.py` (54-60)
- OUT-B7: read `src/homespeaker/telegram/bot.py` (139-144)
- ALR-B1: read `src/homespeaker/telegram/watch.py` (167-174)
- ALR-B2: read `src/homespeaker/telegram/bot.py` (195-196)
- ALR-B4: read `src/homespeaker/telegram/watch.py` (83-90)
- JRN-B2: tested `tests/test_journal.py` (106-132); read `src/homespeaker/gateway/turn.py` (157-171)
- JRN-B3: tested in part `tests/test_telegram_bot.py` (188-202); read `src/homespeaker/telegram/bot.py` (77-96)
- JRN-B4: read: only `src/homespeaker/gateway/service.py` (84) and `src/homespeaker/telegram/bot.py` (171) make a journal
- JRN-B6: read `src/homespeaker/journal.py` (28-29, 121-123)
- CFG-B9, CFG-B10: read `src/homespeaker/settings.py` (80-90), `src/homespeaker/cli.py` (27-40)
- SYS-B8, SYS-B9, SYS-B10: read `scripts/lib/services.sh` (24-26, 46-72, 124-127), `scripts/setup.sh` (34-35, 54-59)

## Open questions

- None. No owner answer reached discovery, so each owner decision took its default

## Left to the plan

- TGB-B14 needs a code change: the draft keeps 3 files by name (`src/homespeaker/journal.py`, 132-135), so after months with no entry older months stay
- TGB-B11: an alert is tried again 60 seconds after the check ends, so slow sends make the retry later than one minute (`src/homespeaker/telegram/watch.py`, 79-90)
- TGB-B12: no test reads the lines of the libraries at INFO for account numbers or texts
- The log line of ALR-B2 also says "no spending alerts", though earlier priced entries of the month can still raise one (`src/homespeaker/telegram/bot.py`, 196)
- The comment in `src/homespeaker/journal.py` (7) cites TGB-B12; the journal's content rule is JRN-B1
- U6: criterion 13 and the failed-download record: it is written in place, and an unreadable one holds nothing back (`src/homespeaker/trams/timetable.py`, 204-205, 222-230)
- One departures answer makes several reads and may mix the old and the new timetable (`src/homespeaker/trams/board.py`, 76-91); two processes can both download it
- Alerts are not split, so one longer than a Telegram message would be refused at every check (`src/homespeaker/telegram/bot.py`, 175-177)
- A long message is cut every 4096 characters, also inside a word (`src/homespeaker/telegram/bot.py`, 108-111)
- An outbox message or alert is sent twice if the bot stops after sending and before it removes the file or saves its state; a missing or damaged state file repeats alerts
- A file in the outbox that the bot may not open, such as another user's (triage A2), is not dropped and holds back all later ones
- Messages left while the bot is switched off pile up without limit; `ENABLE_TELEGRAM=false` does not stop a running container
- Two bots on one data folder would both send the outbox and the alerts
- An agent that raises instead of replying leaves the chat with nothing and the journal with no entry (`src/homespeaker/telegram/bot.py`, 77-96)
- On a stop, a trace under way is not awaited and a question under way adds no journal entry; the `telegram` service has no `stop_grace_period`
- A spoken turn that a wake word ended is journalled without a failure even if its model call failed (`src/homespeaker/gateway/turn.py`, 208-216)
- A token revoked while the bot runs was not read; a rejected one under `restart: unless-stopped` restarts over and over
- `--list-accounts` reads at most the library's first batch of waiting messages; beside a running bot its result was not verified
- The guide's Telegram part does not say that `ANTHROPIC_API_KEY` is needed; `scripts/manage.sh start` does not start the bot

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

- `docs/specs/telegram-bot.spec.md` (TGB-B1 to TGB-B36): the bot's behaviours and criteria
- `docs/specs/owner-alerts.spec.md` (TGB-B7 to TGB-B10, ALR-B1 to ALR-B4): the alerts
- `docs/specs/outbox.spec.md` (TGB-B18, OUT-B1 to OUT-B9): the outbox contract
- `docs/specs/question-journal.spec.md` (JRN-B1 to JRN-B7, TGB-B13, TGB-B14): the journal
- `docs/specs/overview.spec.md` (SYS-B8 to SYS-B10): setup of an enabled bot
- `docs/specs/settings.spec.md` (CFG-B9, CFG-B10): the list settings
- `docs/specs/tram-departures.spec.md` (TRAM-B38): the replaced timetable
- `docs/research/telegram-polling-across-restarts.rsrch.md` (F1 to F3): what the library does, which a fake Telegram does not show
- `docs/tasks/telegram-bot.triage.md` (criteria, A1 to A5): the task's criteria and assumptions
- `src/homespeaker/telegram/bot.py` (49-235): handlers, delivery, start and listing
- `src/homespeaker/telegram/brain.py` (19-72): the agent contract and the trace
- `src/homespeaker/telegram/watch.py` (54-174): the alerts and their state
- `src/homespeaker/outbox.py` (25-61): leaving and reading messages
- `src/homespeaker/journal.py` (25-143): the size and age bounds
- `src/homespeaker/gateway/turn.py` (157-216): where a spoken turn is journalled
- `src/homespeaker/cli.py` (187-230, 325-331): the telegram command and its needed settings
- `src/homespeaker/settings.py` (80-90, 152-185): the list settings
- `src/homespeaker/trams/timetable.py` (166-232, 263-273): download and replacement
- `tests/test_telegram_bot.py` (52-128, 145-273): the fake Telegram, which ignores what it is asked to drop, and the bot's tests
- `tests/test_telegram_watch.py` (21-66, 68-170): the alerts' tests with a moved clock
- `tests/test_journal.py` (60-132): age, two writers, failure and spoken entries; its age test has no gap between months
- `tests/test_outbox.py` (13-32): the outbox tests
- `tests/test_trams_timetable.py` (626-660): two refreshes at once, with no criterion id yet
- `tests/test_gateway_compose.py` (136-207): the Compose and setup tests, which try `ENABLE_GATEWAY` only
- `scripts/lib/services.sh` (24-72, 124-127): storage and start of the bot
- `scripts/setup.sh` (27-60): which commands prepare and start
- `docker-compose.yml` (295-331): the `telegram` service
- `docs/setup-guide.md` (122-142): the Telegram part of the guide
