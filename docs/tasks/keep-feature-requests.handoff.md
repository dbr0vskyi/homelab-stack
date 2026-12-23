# Hand-off: keep-feature-requests

## Problem

The home must keep a feature request that a person agreed to, tell the owner of it and let it open the issue of its missing ability, while no word of it leaves the data folder except to the owner by Telegram. No spec spoke of feature requests, and the issues, the daily message, the command, the setup guide and the check spoke of cases only.

## Gaps closed

- G1: `docs/specs/feature-requests.spec.md` (FREQ-B1 to FREQ-B12, FREQ-B18), new
- G2: `docs/specs/ability-issues.spec.md` (ISS-B1 to ISS-B5, ISS-B8, ISS-B18, ISS-B19)
- G3: `docs/specs/owner-alerts.spec.md` (ALR-B3, ALR-B5, ALR-B6, ALR-B7, ALR-B11, ALR-B12)
- G4: `docs/specs/feature-requests.spec.md` (FREQ-B13 to FREQ-B17, FREQ-B19). The command's `requests` forms and the guide's words sit with the capability; `docs/specs/case-store.spec.md` is unchanged, as every behaviour there is about cases and none changes
- G5: `docs/specs/case-check.spec.md` (CASE-B8, CHK-B16, CHK-B17)
- G6: `docs/specs/case-check-evaluation.spec.md` (CEV-B14)
- G7: `docs/specs/owner-alerts.spec.md` (ALR-B13)

## Uncertainties closed

- U1: Assumed: the default, a): the title is cut to 100 characters and what it should do to 1000 (FREQ-B8). If wrong: words are lost from longer feature requests, or the daily message grows longer than the owner wants
- U2: Assumed: the default, a): with `SPEAKER_CASE_DAYS=0` feature requests still reach the daily message and GitHub (ALR-B11, ISS-B1, FREQ-B16). If wrong: a home that set 0 gets messages and issues for them, and the behaviours and the guide change
- U3: Assumed: the default, a): a blank title or text, or a value on no closed list, gives `failed`, keeps nothing and logs the type only (FREQ-B6, FREQ-B7). If wrong: the caller's author learns of a mistake from no error, or a feature request that could have been kept is lost
- U4: Assumed: the default, a): the rules on words cover what this task builds, and the brain's traces and replies are the later tool's task (FREQ-B18, FREQ-B19). If wrong: the later task sends the words of feature requests to the trace store on the home server unless it prevents that itself
- U5: Answered: criterion 4 names no level for "a log line" (`docs/tasks/keep-feature-requests.task.md`, line 14), while the rules that stop above DEBUG say so (CASE-B24, TGB-B12), so every level counts, the lines of libraries included (FREQ-B18, FREQ-B19). The Telegram library writes a sent message's text at DEBUG (`docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md`, F1 to F3), so those lines have to be kept out of the send

## Changed documents

- `docs/specs/feature-requests.spec.md`: new (FREQ-B1 to FREQ-B19, FREQ-AC1 to FREQ-AC19)
- `docs/specs/ability-issues.spec.md`: Purpose, Depends on, Does not own; ISS-B1 to ISS-B5, ISS-B8, ISS-B18, ISS-B19; ISS-AC1 to ISS-AC4, AC7, AC12, AC20, AC21 and new AC23
- `docs/specs/owner-alerts.spec.md`: Purpose, Depends on, Does not own; ALR-B3, B5, B6, B7; new ALR-B11 to ALR-B13; ALR-AC4, AC8 to AC10, AC14 and new AC15 to AC17
- `docs/specs/case-check.spec.md`: Depends on; CASE-B8; new CHK-B16, CHK-B17, CHK-AC16, CHK-AC17
- `docs/specs/case-check-evaluation.spec.md`: new CEV-B14 and CEV-AC14
- `docs/specs/overview.spec.md`: the Purpose names the new spec
- `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md`: new

## Decisions

- U1: default taken a) title 100, text 1000
- U2: default taken a) yes, both
- U3: default taken a) return `failed`, keep nothing and log the type only
- U4: default taken a) only what this task builds
- No owner answer reached this step, which is why each of the four is on its default
- Feature requests have one owning spec, their `requests` forms of the command and their guide words included

## Inferred behaviours

- FREQ-B2: from the task's description, not a criterion: the call may block on the disk, never on the network (`docs/tasks/keep-feature-requests.task.md`, line 7)
- FREQ-B9: assumption A2 of the triage note; masking read in `src/homespeaker/redaction.py` (lines 20-26), STORE-B3
- FREQ-B13 (the id, way in and time it prints): criterion 6 says only that the command lists them; from STORE-B7 and `src/homespeaker/unanswered/text.py` (lines 12-33)
- FREQ-B17: from STORE-B11, so that a home without the bot can read them too
- ALR-B13: read in `src/homespeaker/telegram/bot.py` (lines 276-280) and `src/homespeaker/telegram/watch.py` (lines 115-120, 185-197); no test pins a partly sent alert
- CHK-B17 (a person who asked, besides one who agreed, and no contradicting tool result): wider than criterion 7; CASE-B8 and CHK-B14

## Open questions

- None

## Left to the plan

- The call's name, arguments and `state` are the task's (line 7); the specs name no function or module
- What types `ability` and `way_in` take, so that FREQ-B6 can refuse an unknown one (`src/homespeaker/unanswered/cases.py`, lines 10-55)
- U6: `known` counts feature requests that are still kept, so a deleted one no longer makes the next `known`
- U7: a missing data folder is made and the request noted, as the case store does; `failed` only when that cannot be done
- U8: the forms under `homespeaker unanswered requests` that delete one or all
- U9: the fixed words that open an issue that only feature requests call for; today's opening says a question could not be answered and lists causes
- U10: how the check cases are split between refusals with an offer and noted replies, and whether each is spoken or written
- Where feature requests lie: `tidy` and `delete_all` of cases take every `*.json` and `*.tmp` directly in `unanswered/`, age a file that is no case by its modification time and delete all with 0 days; nothing of that may reach them
- What an interrupted write leaves holds words of a feature request and nothing ages it: whether delete-all, or a start, removes it
- Mask before cutting: a key that lies across the 100th or 1000th character would else stay in part
- Two feature requests for one ability kept at the same moment may both be `noted`
- An earlier feature request that cannot be read when `known` is decided, or a damaged file in the listing, the message or the issue run
- A feature request deleted before the day's message is not listed; deleting one leaves its issue as it is
- What tells which feature requests were listed: the bot's state file does it for cases; feature requests never age, so the marks grow with them, and a lost or damaged state file lists every kept one again
- A message with no new case needs its own shape: the case heading would read "Questions without a useful answer since the last message: 0"
- The early returns for 0 days in the bot's issue run and case message must not stop feature requests; with 0 days and none kept, whether the day's run asks GitHub at all
- A title or text with line breaks can look like the message's own headings; a long message is divided at fixed positions, within a word too
- `unanswered requests` with none kept, and delete of an id that does not exist (cases print `No cases.` and exit 2)
- Times in the listing in `SPEAKER_TIMEZONE`, as for cases
- An older bot does not list feature requests or open their issues: build and start the services together
- A home without the bot is told of no feature request and gets no issue; the guide could say so
- The guide's line that `0` "turns the keeping off, makes no check and no issue, and deletes what is kept" (`docs/setup-guide.md`, line 175) holds for questions only and must say so
- At DEBUG, how the library's lines are kept out of the send; an unreadable reply of Telegram is written in full at ERROR (research F5)
- Not of this task (U4): the Claude client writes every request in full at DEBUG, the later tool's arguments among them (`docs/research/library-log-lines-that-quote-a-transcript.rsrch.md`, F2)
- Criterion 7 also asks that no existing verdict changes and that the operator measures with the real model; no test can show the second

## Reach

- `src/homespeaker/unanswered/store.py` (lines 94-101, 120-184): cases listed by age, `tidy`, `delete_all`, the whole-file write and `tidied`
- `src/homespeaker/unanswered/issues.py` (lines 127-204): the day's run takes cases only and writes the issue texts
- `src/homespeaker/telegram/watch.py` (lines 47-58, 105-120, 170-252): state, order of the day's parts, issue run, case message, send and save
- `src/homespeaker/telegram/bot.py` (lines 178-185, 269-283, 320): divides a long message, builds the watcher and tidies cases
- `src/homespeaker/gateway/service.py` (line 344): tidies cases while the gateway runs
- `src/homespeaker/cli.py` (lines 357-390, 480-490): every `unanswered` form tidies cases first
- `src/homespeaker/redaction.py` (lines 20-26): the masking a feature request needs
- `src/homespeaker/unanswered/evaluation.py` (lines 66-87): the shape and the closed `kind` list of a check case
- `docker-compose.yml` (lines 321-438): the services' settings and the one data volume of gateway, bot and brain

## Reading list

- `docs/specs/feature-requests.spec.md` (FREQ-B1 to FREQ-B19): the new capability
- `docs/specs/ability-issues.spec.md` (ISS-B1 to ISS-B5, B8, B18, B19): what changes in the issues
- `docs/specs/owner-alerts.spec.md` (ALR-B3, B5 to B7, B11 to B13): what changes in the daily message
- `docs/specs/case-check.spec.md` (CASE-B8, CHK-B16, CHK-B17): what the check's prompt must say
- `docs/specs/case-check-evaluation.spec.md` (CEV-B14): what the check cases must hold
- `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md` (F1 to F3, F5): which library lines quote a message
- `src/homespeaker/unanswered/store.py` (lines 41-184): the pattern for keeping files, and what would delete them
- `src/homespeaker/unanswered/cases.py` (lines 10-55, 136-157): the closed lists and fields hidden from `repr`
- `src/homespeaker/unanswered/issues.py` (lines 29-50, 127-204): run, bodies, markers, reopening
- `src/homespeaker/telegram/watch.py` (lines 47-58, 105-120, 170-252): where requests join the run and the message
- `src/homespeaker/telegram/bot.py` (lines 178-185, 269-283): the send that the message goes through
- `src/homespeaker/logs.py` (lines 75-167): levels, and `HeldLines` that can drop DEBUG lines of a block
- `src/homespeaker/cli.py` (lines 357-390, 480-490): the command that gains `requests`
- `src/homespeaker/unanswered/instructions.md` (lines 21-72): the check's prompt to change
- `src/homespeaker/unanswered/evaluation.py` (lines 30-100): the loader of the check cases
- `evals/case-checks.yaml` (lines 1-4): the file that gains the cases
- `evals/README.md` (lines 74-106): describes the check cases and their kinds
- `tests/test_unanswered_eval.py` (lines 27-77, 196-261): pins the set of kinds, spoken marks and causes of the case file
- `tests/test_telegram_watch.py` (lines 346-551): helpers and whole-message assertions of the case message
- `tests/test_unanswered_store.py` (lines 325-356): the guide's words are asserted inside its Telegram bot section
- `docs/setup-guide.md` (lines 170-203, 220): the words to add and to correct
- `.env.example` (lines 109-110): the comment on `SPEAKER_CASE_DAYS`
- `docker-compose.yml` (lines 321-438): the data volume and settings of the three services
