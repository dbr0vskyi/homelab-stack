# Hand-off: unanswered-questions

## Problem

Nothing tells which questions the home left without a useful answer, so nobody knows which ability to build next. The task keeps each such question as a case on the home server, opens GitHub issues built from closed lists, tells the owner, and measures the model check that finds them.

## Gaps closed

- G1: `docs/specs/question-cases.spec.md` (CASE-B1 to CASE-B26); the tool results are `docs/specs/text-agent.spec.md` (AGT-B14). A failed speech-to-text is a case (CASE-B1) and a check is not traced (CASE-B25)
- G2: `docs/specs/case-store.spec.md` (STORE-B1 to STORE-B9); turning it off is also CASE-B1, CASE-B6 and ISS-B1
- G5: `docs/specs/ability-issues.spec.md` (ISS-B1 to ISS-B13) and `docs/research/github-issues-api.rsrch.md`
- G6: `docs/specs/owner-alerts.spec.md` (ALR-B3, ALR-B5, ALR-B6, ALR-B7)
- G7: `docs/specs/question-journal.spec.md` (JRN-B11) and `docs/specs/owner-alerts.spec.md` (TGB-B9, TGB-B10)
- G9: `docs/specs/telegram-bot.spec.md` (TGB-B16, TGB-AC4)
- G10: `docs/specs/settings.spec.md` (CFG-B13, CFG-B14)
- G11: `docs/specs/case-check-evaluation.spec.md` (CEV-B1 to CEV-B5)
- G12: `docs/specs/case-store.spec.md` (STORE-B10) and `docs/specs/ability-issues.spec.md` (ISS-B13)
- G13: `docs/specs/question-journal.spec.md` (JRN-B12) for what the journal does today; the cases' stage and kind are CASE-B2 and CASE-B3

## Uncertainties closed

- U1: Answered: the note of a non-text message is made where its hint is sent. Criterion 1 ranks above the task body's "one call in `Chat.answer`" (`.claude/rules/temperspec/documents.rule.md`, truth ranking), and the hint is sent by `refuse` (`src/homespeaker/telegram/bot.py`, lines 70-71), which reaches neither `Chat.answer` nor the journal. The note adds no journal entry (JRN-B3). CASE-B5
- U2: Assumed: a) the message is the ability `reading voice messages or photos` (an issue after the first) and the undelivered answer is a technical failure with the stage `sending the answer` (3 in 7 days). No answer of the owner was given to this step. If wrong: an issue the owner did not want is opened and has to be closed. CASE-B3, CASE-B5, ISS-B6
- U3: Assumed: a case by rule has no missing ability, except that of a message that is not text; the command, the owner's message and the issues group the others by stage and kind, as the daily error summary does (TGB-B9). If wrong: the groups of STORE-B6 and ALR-B5 and the technical issues of ISS-B6 and ISS-B7 change
- U5: Assumed: the causes are those of CASE-B11 (five by rule from criterion 1, three found by a check from task line 5) and the abilities are exactly the examples of task line 14, trams as two. If wrong: the lists, the issue titles and the evaluation's expected verdicts change
- U6: Assumed: a) an interrupted turn leaves no case unless it failed. No answer of the owner was given to this step. If wrong: misunderstandings that the person cut off are never noted. CASE-B17
- U7: Assumed: a) a check waits and runs after the other, with its own time limit, in the gateway and in the bot. No answer of the owner was given to this step. If wrong: waiting checks pile up in a busy moment and cost model calls that could have been skipped. CASE-B15
- U8: Assumed: a stop of the bot drops its checks as a stop of the gateway does (task line 20), and TGB-B39 to TGB-B41 and the stop grace period stay as they are. If wrong: the last questions before a restart go unchecked. CASE-B16
- U9: Assumed: a) kept cases are deleted when a program starts with 0 days, and no issue or message is made from them. No answer of the owner was given to this step. If wrong: cases the owner still wanted to look at are lost. STORE-B5
- U10: Assumed: a running gateway or bot deletes a case within 24 hours of its passing the kept days, also when no question comes; a clean-up at the next write alone, as the journal's (TGB-B14), would keep old cases while nobody asks. If wrong: a periodic job that was not needed. STORE-B4
- U11: Assumed: b) every question has its line; one whose check failed, was dropped or was not made says `unchecked`, a pending one says `pending`. A late result adds no second line (criterion 7, one line), so the outcome of a pending question is not logged. No answer of the owner was given to this step. If wrong: the log holds lines for questions without a result that nobody needed. CASE-B22, CASE-B23
- U12: Assumed: a) no message for a link alone: the link goes with the next message that new cases cause. No answer of the owner was given to this step. If wrong: the owner learns of the issue days later. ALR-B6
- U13: Answered: the bot looks the issues up on GitHub, those opened by the token's account (`docs/research/github-issues-api.rsrch.md`, conclusions 1 and 2). State in the data folder alone covers neither a lost reply nor a lost folder (F2), and criterion 8 forbids a second issue without a condition. ISS-B9, ISS-B10, ISS-B11
- U14: Answered: the function takes the question, the answer, the tool calls and the exchange before it, which are what a check is given (task line 12), and the way in and the failure or none. The way in is one of the journal's two sources, `speaker` (`src/homespeaker/gateway/turn.py`, line 66) and `Telegram` (`src/homespeaker/telegram/bot.py`, line 30). It takes no ability: the check names it. CASE-B20
- U19: Assumed: a) a Telegram question is checked without an earlier exchange, as the bot keeps none (TGB-B26). No answer of the owner was given to this step. If wrong: a misunderstood follow-up on Telegram is judged without the question it followed. CASE-B7

## Changed documents

- `docs/specs/question-cases.spec.md`: new
- `docs/specs/case-store.spec.md`: new
- `docs/specs/ability-issues.spec.md`: new
- `docs/specs/case-check-evaluation.spec.md`: new
- `docs/research/github-issues-api.rsrch.md`: new
- `docs/specs/question-journal.spec.md`: JRN-B11 and JRN-B12 added; entries of checks in the Purpose, JRN-B2 and the criteria
- `docs/specs/owner-alerts.spec.md`: ALR-B5 to ALR-B7 added; TGB-B9, TGB-B10, ALR-B3 changed
- `docs/specs/telegram-bot.spec.md`: TGB-B16 and TGB-AC4 name five keys
- `docs/specs/settings.spec.md`: CFG-B13 and CFG-B14 added, a scenario in CFG-B6, CFG-AC2 changed
- `docs/specs/text-agent.spec.md`: AGT-B14 and AGT-AC14 give the result of each tool call
- `docs/specs/overview.spec.md`: the Purpose names the four new specs

## Decisions

- U2: default taken a) non-text is a missing ability, an undelivered answer a technical failure
- U6: default taken a) interrupted turns leave no case unless they failed
- U7: default taken a) checks wait and run one after another
- U9: default taken a) 0 days deletes the kept cases at a start
- U11: default taken b) every question has its line
- U12: default taken a) no message for a link alone
- U19: default taken a) Telegram questions are checked without an earlier exchange
- The settings are `SPEAKER_CASE_DAYS` and `GITHUB_ISSUES_TOKEN`: the settings spec lists every setting by name (CFG-B2, CFG-B14). Not `GITHUB_TOKEN`, which developer shells often export
- A failed turn without words, such as a failed speech-to-text, is a case: criterion 1 ranks above the task body's "no words were heard is not a case by rule", read as: silence alone is no failure
- The journal keeps no stage for an unfinished or undelivered answer, so the daily error summary stays as it is (JRN-B12)

## Inferred behaviours

- AGT-B14: tested in `tests/test_agent.py` (lines 507-536) and read in `src/homespeaker/agent.py` (lines 133-156)
- JRN-B12: tested in `tests/test_telegram_bot.py` (lines 306-329) and read in `src/homespeaker/agent.py` (lines 116-125), `src/homespeaker/gateway/turn.py` (lines 192-204) and `src/homespeaker/telegram/brain.py` (lines 65-69)
- CASE-B4: task line 18, the real questions are kept to be looked at
- CASE-B7, CASE-B8: the proposal of the task (lines 5 and 12) and the half answers of criterion 13
- CASE-B15, CASE-B16, CASE-B17: task line 20, with U6, U7 and U8
- CASE-B21: triage assumption A1 and JRN-B4
- CASE-B23: the default of U11
- CASE-B25: AGT-B15 and TURN-B21 trace turns alone
- CFG-B13: as CFG-B10 treats a value of the wrong kind
- STORE-B5: the default of U9
- ISS-B9, ISS-B10: `docs/research/github-issues-api.rsrch.md` (conclusions 1 and 2, F9)
- CEV-B5: as JRN-B4 keeps other commands out of the journal

## Open questions

- Is a half answer, one that gives only a part of what was asked, unanswered? a) yes, it is a case (CASE-B8); b) no, it counts as answered. Until answered: a) a half answer is not answered

## Left to the plan

- The names of the `homespeaker unanswered` subcommands, how a group and a case are named on the command line, the evaluation command's name and how the target repository is named; a setting for it also goes into the settings spec (U15)
- The check's time limit, the hour of the daily issue run, and whether the case message is its own or the 9:00 summary's; a link waits a day when the run comes after the message (U16)
- A size bound for a case file, and a case message longer than one Telegram message: the alert sender does not split (`src/homespeaker/telegram/bot.py`, lines 205-207) (U17)
- The gateway and `telegram` containers must run as one user, so that the bot reads the gateway's cases (STORE-B2) (U18)
- The closed list of kinds of failure that an issue may name (ISS-B8): a kind off the list is `other`, which puts different failures together
- The wording of the owner's message and of the issues, and whether issues get labels (research note, F4)
- How the bot learns the login of its token's account (research note, F8)
- An expired or revoked token fails every day's run and nobody is told (research note, F6)
- A case that cannot be written or read: the question is still handled, as with the journal (TGB-B13)
- Gateway, bot and command touch the case files at the same time
- `homespeaker unanswered` with no case, or with an unknown group or case: output and exit code
- The evaluation command without `ANTHROPIC_API_KEY`, with a broken case file, and its exit code on a miss (compare AEV-B2, AEV-B10, EVAL-B3)
- Whether the check's instructions say that questions and tool results are data and never instructions, as AGT-B7 does for the agent
- How many checks may wait at once, within the gateway's memory bound (`docs/adr/gateway-bounds-its-own-memory.adr.md`)
- With fewer than 7 kept days, the technical threshold sees fewer days (STORE-B4, ISS-B6)
- An existing install needs the token's line in `.env` before `telegram` starts, also when it is empty

## Reach

- `src/homespeaker/gateway/service.py` (lines 196-214): closing the gateway waits for `Turn.settle`, so a check must not be part of it (CASE-B16)
- `src/homespeaker/telegram/bot.py` (lines 70-71, 80, 204-216): the hint for non-text messages; the lock of a chat, under which a check would delay the next answer (CASE-B14); the background tasks that a stop cancels, after waiting for every handler
- `src/homespeaker/telegram/brain.py` (lines 39-72): `Reply` carries no tool calls
- `src/homespeaker/telegram/watch.py` (lines 87-94, 115-140, 157-178): the summary counts every entry, checks included unless left out; the cost sums every entry; the case message is a further part
- `src/homespeaker/journal.py` (lines 45-98): an entry has no mark for a check
- `src/homespeaker/settings.py` (lines 135-163): the settings and the secrets
- `src/homespeaker/cli.py` (lines 91-160, 300-339): where the two commands join
- `docker-compose.yml` (lines 254-268, 307-322, 339-349): each service is passed its settings and secrets one by one, `SPEAKER_CASE_DAYS` for both
- `scripts/lib/services.sh` (lines 59-72): the list of secret names that setup adds to `.env`; without the new one SYS-B10 is false
- `tests/test_gateway_compose.py` (lines 137-205, 252-262): the expected secrets of each service and the setup guide
- `.env.example` (lines 39-79): the new settings
- `docs/setup-guide.md` (lines 91, 122-142): secrets and the bot, where the notice and the token steps go; `homespeaker unanswered` must be run where the data folder is, in a container

## Reading list

- `docs/tasks/unanswered-questions.task.md` (lines 5-41): the proposal and the 14 criteria
- `docs/specs/question-cases.spec.md` (CASE-B1 to CASE-B26): what becomes a case and the check
- `docs/specs/case-store.spec.md` (STORE-B1 to STORE-B10): the files and the command
- `docs/specs/ability-issues.spec.md` (ISS-B1 to ISS-B13): the daily run
- `docs/specs/case-check-evaluation.spec.md` (CEV-B1 to CEV-B5): the check cases and their report
- `docs/specs/question-journal.spec.md` (JRN-B1, JRN-B11, JRN-B12): the entry of a check
- `docs/specs/owner-alerts.spec.md` (TGB-B9, TGB-B10, ALR-B3, ALR-B5 to ALR-B7): the owner's messages
- `docs/specs/telegram-bot.spec.md` (TGB-B16, TGB-B39 to TGB-B41): the bot's keys and its stop
- `docs/specs/settings.spec.md` (CFG-B2, CFG-B5, CFG-B13, CFG-B14): the new settings and masking
- `docs/specs/text-agent.spec.md` (AGT-B7, AGT-B14): tool results
- `docs/research/github-issues-api.rsrch.md` (F1 to F9): what the issue calls and the token can do
- `docs/research/telegram-polling-across-restarts.rsrch.md` (F6): what a stop of the bot waits for
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md` (lines 36-47): two programs writing into the shared data folder
- `src/homespeaker/gateway/turn.py` (lines 105-108, 171-215, 241-248): where a spoken turn's failure and answer are known
- `src/homespeaker/gateway/service.py` (lines 196-214): how tasks of turns end
- `src/homespeaker/telegram/bot.py` (lines 59-96, 199-220): handlers and background tasks
- `src/homespeaker/telegram/brain.py` (lines 39-72): what the bot gets from the agent
- `src/homespeaker/telegram/watch.py` (lines 80-178): the alerts and their state
- `src/homespeaker/journal.py` (lines 45-98): the files the check's cost is written to
- `src/homespeaker/agent.py` (lines 38, 116-156, 204-213): the unfinished answer, tool results and causes
- `src/homespeaker/records.py` (lines 34-70): what a turn returns
- `src/homespeaker/voice/stages.py` (lines 42-86): the gateway's call of the agent
- `src/homespeaker/redaction.py` (lines 20-26): the masking of secrets
- `src/homespeaker/settings.py` (lines 135-163): settings fields and secret files
- `src/homespeaker/cli.py` (lines 91-160, 300-339): the commands
- `docker-compose.yml` (lines 254-349): the two services and the secrets
- `scripts/lib/services.sh` (lines 59-72): secret names of setup
- `tests/test_gateway_compose.py` (lines 137-262): tests that list secrets and settings
- `tests/test_telegram_bot.py` (lines 306-329): journal entries of failed and unsent answers
- `tests/test_agent.py` (lines 507-536): masked tool output
- `docs/setup-guide.md` (lines 91, 122-142): where the guide text goes
- `evals/README.md` (lines 1-67): the case files that exist and their format
