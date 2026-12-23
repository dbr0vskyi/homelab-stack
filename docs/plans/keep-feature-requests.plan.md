---
task: keep-feature-requests
complexity: complex
status: in-progress
specs: [docs/specs/feature-requests.spec.md, docs/specs/ability-issues.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/case-check.spec.md, docs/specs/case-check-evaluation.spec.md, docs/specs/case-store.spec.md, docs/specs/settings.spec.md]
---

# Plan: keep feature requests and lead them to the owner and the issues

## 0. Hand-off

- Triage note: `docs/tasks/keep-feature-requests.triage.md`; discovery hand-off: `docs/tasks/keep-feature-requests.handoff.md`
- Specs read: the seven of the front matter and `docs/specs/overview.spec.md`
- Why this design: a feature request is not a case, so it gets a module and a folder of its own, where nothing that ages or deletes cases can reach it. The issue run and the daily message that exist take requests as a second input, so a question and a request of one ability meet in one place.
- Files opened beyond the reading list: `src/homespeaker/unanswered/text.py` (the listing can reuse it), `src/homespeaker/redaction.py` (masking), `docs/specs/case-store.spec.md` (STORE-B5 speaks of every form of the command), `docs/specs/overview.spec.md` (edited by discovery), `tests/test_unanswered_issues.py`, `tests/test_unanswered_notes.py`, `tests/test_telegram_bot.py` (what pins the code, and how an alert goes through the bot's own send), `tests/test_prompts.py` (whether the prompt's text is pinned; only its computed version is), `Makefile` and `tempergraph.commands.json` (commands), `docs/specs/settings.spec.md` (its log-level rule meets FREQ-B19), `tests/test_logs.py` (which tests carry CFG-AC8), the installed library's `telegram/_utils/logging.py` and `telegram/request/_baserequest.py` (logger names)
- Marks: rows 1.1 to 1.3 and 3.4 carry no mark because a later phase added tests to their files, and row 4.1 because it also proves CFG-AC8. What they ask for is in the files; the code step checks it and marks them, and adds the CFG-AC8 comment

### The module `src/homespeaker/unanswered/requests.py` (new)

- `keep(settings: Settings, *, title: str, what_it_should_do: str, ability: str, way_in: str, now: Callable[[], datetime] = utc_now) -> Result`. `Ability` and `WayIn` are `StrEnum`, so a caller may pass a member or its word; `Ability(ability)` and `WayIn(way_in)` raise `ValueError` for a value on no list.
- `State(StrEnum)`: `NOTED = "noted"`, `KNOWN = "known"`, `FAILED = "failed"`. `Result` is a frozen dataclass with the one field `state: State`.
- `FeatureRequest` is a frozen pydantic model with the fields, in this order: `id: str`, `at: AwareDatetime`, `way_in: WayIn`, `ability: Ability`, `title: str`, `what_it_should_do: str`; the last two with `Field(repr=False)`.
- `RequestStore(settings)` has `add(request)`, `kept()` (oldest first, a file that cannot be read is skipped without a log line), `delete(request_id) -> bool` (only a text of the id's form names a file) and `delete_all() -> int` (every `*.json`, and the `*.tmp` that an interrupted write left, as for cases).
- The folder is `settings.data_dir / "feature-requests"`, one `<id>.json` for each, the id from `new_case_id`. It lies beside `unanswered/`, so `tidy` and `delete_all` of cases never see it. Nothing ages it; a missing data folder is made (U7).
- `keep` in this order: refuse a given title or text that is empty or white space only; mask with `redact`, then cut to 100 and 1000 characters (masking first, so no part of a key survives the cut); decide `known` from the requests still kept, never for `other` (U6); write. One `try` around it all catches `OSError` and `ValueError` (pydantic's errors and unwritable characters are kinds of `ValueError`), logs one warning `A feature request cannot be kept: <type name>` for every failed call, with no message and no traceback, and returns `failed`.
- Two requests of one ability kept at the same moment may both be `noted`: neither was kept before the other looked. No lock.

### Changes to `store.py`

- The whole-file write of `CaseStore._write` becomes a function `write_whole(file: Path, text: str) -> None` (makes the folder, `mkstemp` with `.tmp`, rename, unlink what is left), used by both stores. `_ID` is renamed `ID_PATTERN` so that `requests.py` can use it. Cases behave as before; no test reaches either name.

### The command (U8)

- `homespeaker unanswered requests` lists, `... requests delete <id>` and `... requests delete --all` delete, in the same parser form as for cases, with the nested destination `request_action`. The help line of `unanswered` names feature requests too.
- `_unanswered` still tidies the cases first for every form (STORE-B5); no case form touches requests.
- The listing is `in_full` of `text.py`, its parameter widened to `Sequence[Case | FeatureRequest]`: it prints `id`, `at` (in `SPEAKER_TIMEZONE`), `way in`, `ability`, `title`, `what it should do`, with an empty line between requests.
- As for cases: none kept prints `No feature requests.`; an unknown id prints `No feature request has the id <id>.` to standard error and exits `EXIT_UNKNOWN_CASE`.

### The issue run (U9)

- `issues.run(cases, github, requests: Sequence[FeatureRequest] = ())`: the new parameter is last and optional, so the test helper that calls `run` with two arguments holds.
- One loop over the abilities of cases and of requests together, `other` left out; `_open_or_reopen` takes the times (`at`) of both instead of the list of cases.
- Where cases miss the ability, the text is today's. Where only requests do, it is `The home was asked for something it cannot do yet.`, an empty line and `Ability: <ability>`, with no `Causes:` line. The title is `Missing ability: <ability>` in both.
- `Watch._check_issues`: return without a token; after the time check, save `issues_on`; take no cases when `SPEAKER_CASE_DAYS` is 0; read the requests; with 0 days and no request, return before GitHub is asked.

### The daily message

- `_State` gains `told_requests: tuple[str, ...] = ()`, saved like `told_cases` as the ids of all kept requests. An old state file loads with the default. A lost or damaged state file lists every kept request again, as it does young cases.
- `Watch._check_cases`: 0 days no longer returns early; it only makes the cases an empty list. Nothing new in both means saving `cases_on` alone, so the links wait. A request deleted before the message is not listed; deleting one leaves its issue as it is.
- `case_message` is renamed `day_message(cases, links, requests)`; no test names it. The questions' count line, groups and causes are written only when there are new cases, so today's messages stay as they are. Order: questions, `Issues:`, `Missing, as other:`, and last the requests.
- The requests' part is the line `Feature requests since the last message: <n>`, then for each `• <title>` with its white space joined to single spaces, then each line of what it should do indented by two spaces, so that no line of a request looks like a heading. A long message is divided as today (TGB-B23).
- ALR-B13 is what the code does already (a failed part saves nothing): it needs a test and no code.

### Keeping the words out of the send (FREQ-B19)

- `logs.py` gains a context manager `withheld(*logger_names: str)`: it adds to each named logger one filter function (adding it again does nothing) and sets a `ContextVar` for the block; the filter drops every record of any level while the variable is set. A filter on the logger works for every handler, and the variable leaves other chats' tasks untouched.
- `bot.py` wraps the loop of `send` in `build` (every alert) in `withheld("telegram.ext.ExtBot", "telegram.Bot", "telegram.request.BaseRequest")`. The first two names are the research note's (F3). The third, for the line of an unreadable reply (F5), is what the installed library's `get_logger` makes of `telegram/request/_baserequest.py`.
- Its test goes through the bot's own send with `alerting` of `tests/test_telegram_bot.py`, at `SPEAKER_LOG_LEVEL=DEBUG` with `caplog` at DEBUG: once taken, once refused, once with a reply that is no JSON.
- CFG-B8 and CFG-AC8 say that every library line at `SPEAKER_LOG_LEVEL` or higher is written, so both gain this exception (row 4.5). It covers every alert, the spending ones too, and only the lines about the requests that send it: the outbox, the answers and other chats write as before. CFG-B8 keeps its three scenarios; FREQ-B19 gives the case.

### The check (U10)

- `instructions.md` gains a section `## Feature requests` after `## Asking back`: `The assistant can note what it cannot do as a feature request, for somebody to build later. An answer that says that the assistant cannot do what was asked and offers to note it as a feature request does not answer the question.` and `A reply that says that a feature request was noted, and that no tool result contradicts, answers a person who asked or agreed to have it noted. It is answered even where it also says that the assistant still cannot do what the feature request is for.`
- The bullet `the assistant says that it could not help or could not finish` ends `, save as "Feature requests" says`.
- `evals/case-checks.yaml` gains four made-up cases, ids `feature-…`, each giving `spoken`: two refusals with an offer (kind `refusal`; `timers` spoken, `music` written; no cause named) and the two noted replies to them (kind `answered`, the offer as `earlier`, a question that agrees; one spoken, one written). No `tools`, as no such tool exists yet. No existing case changes.
- The measurement with the real model (`uv run homespeaker case-eval`) is the operator's; no test shows it, and the pull request says so.

### The setup guide

- A `### Feature requests` part at the end of `## The Telegram bot`: what one is; kept in the data folder under `feature-requests/`, readable by the services' user only; no number of days deletes it, only the owner; with `SPEAKER_CASE_DAYS=0` still kept, told and given issues; the issue names the missing ability only; the three commands through `telegram` and through `gateway`; a home without the bot is told of none and gets no issue; build and start the services together, as an older bot does neither.
- The line on `SPEAKER_CASE_DAYS` says that `0` turns the keeping off and deletes for questions, keeping the words `` `0` turns the keeping off `` that a test asserts, and that feature requests stay. The paragraph on the message and the issues names feature requests.

### Left as they are

- `.env.example`, `settings.py`: their comment on `SPEAKER_CASE_DAYS` speaks of unanswered questions and stays true. `docker-compose.yml`: the three services already share the data volume. `gateway/service.py`, `redaction.py`, `evaluation.py`, `evals/README.md`: nothing they do or say changes.
- The brain's traces and replies of the coming tool are that tool's task (U4).
- Notes of the discovery review: they ask no other code. The prompt follows CHK-B16 and CHK-B17, which CEV-B14 and CASE-B8 point to.
- Test notes for the rows: `test_with_no_kept_days_nothing_goes_to_github` (cases only) keeps holding and is the other side of ISS-AC12; tests of ALR-B13 and of unchanged behaviour pass at the base commit and are guards.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | `keep` writes title, what it should do, ability, way in and time into the data folder, masked, cut to 100 and 1000 characters, readable by the writer's user only, whole or not at all | FREQ-B1, FREQ-B8, FREQ-B9, FREQ-B10, FREQ-B11 |
| R2 | AC 2 | `keep` returns `noted`, `known` or `failed` without a network request, never raises for what cannot be written, refuses blank and unknown values, and logs a failure by its type only | FREQ-B2, FREQ-B3, FREQ-B4, FREQ-B5, FREQ-B6, FREQ-B7 |
| R3 | AC 6 | A feature request stays until the owner deletes it, whatever `SPEAKER_CASE_DAYS` says and whatever the case commands delete | FREQ-B12, STORE-B5 |
| R4 | AC 6 | `homespeaker unanswered requests` lists every kept feature request and deletes one or all | FREQ-B13, FREQ-B14, FREQ-B15 |
| R5 | AC 6 | The setup guide says how long a feature request stays and gives the commands for both services | FREQ-B16, FREQ-B17 |
| R6 | AC 3 | The day's run, with a token, opens and reopens the issue of a request's ability by the rules for cases, one for a question and a request together, none for `other`, with 0 days too | ISS-B1, ISS-B2, ISS-B3, ISS-B4, ISS-B5, ISS-B18, ISS-B19 |
| R7 | AC 5 | The one daily message lists each new request once, with title and what it should do, apart from the questions, is sent for requests alone too, holds the issue links, and is sent again whole after a partial send | ALR-B3, ALR-B5, ALR-B6, ALR-B7, ALR-B11, ALR-B12, ALR-B13 |
| R8 | AC 4 | No word of a request's title or text reaches GitHub, the journal, a trace or a log line of any level, the library's lines of the send included, which the log-level rule names as an exception | ISS-B8, FREQ-B18, FREQ-B19, CFG-B8, CFG-AC8 |
| R9 | AC 7 | The check is told that a refusal with an offer to note a request does not answer and that the reply that it was noted does | CASE-B8, CHK-B16, CHK-B17 |
| R10 | AC 7 | The check cases hold at least 4 about a feature request, and no existing expected verdict changes | CEV-B14 |

## 2. Phases

### Phase 1: Keeping a feature request

Goal: `keep` stores a feature request and says `noted`, `known` or `failed`, with no word of it in a log line (R1, R2, R3, R8).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_unanswered_requests.py` | FREQ-AC1, FREQ-AC8, FREQ-AC9, FREQ-AC10, FREQ-AC11, AC 1 | New file: tests of `keep`, read back with `RequestStore(settings).kept()` under `SPEAKER_DATA_DIR`, with a fake `now`. Title, text, ability (`other` included), way in and time are kept, with `Ability` and `WayIn` given as members and as words; titles of 100 and 101 and texts of 1000 and 1001 characters; a set `ANTHROPIC_API_KEY` is masked as `**********`, also a key that crosses the cut; the file has mode `0o600`; a write cut before its rename (the rename replaced to raise) leaves no `*.json`, and a leftover or half-written file is skipped while the others are listed | ✓ 2026-12-23 |
| 1.2 | test | R2, R8 | `tests/test_unanswered_requests.py` | FREQ-AC2, FREQ-AC3, FREQ-AC4, FREQ-AC5, FREQ-AC6, FREQ-AC7, FREQ-AC18, AC 2 | `keep` makes no network request (`pytest-socket` blocks it); first of an ability and every `other` are `noted`, a further one `known` and both kept, a case of the ability does not make one `known`, a deleted request no longer counts, `SPEAKER_CASE_DAYS=0` still gives `noted`; a missing data folder is made; a file where the data folder should be and a write that raises `OSError` for a full disk give `failed` and raise nothing; blank title or text, ability `gardening` and an unknown way in give `failed` and keep nothing; each failed call logs exactly one warning with the type name and no message, path or word of the request; with `SPEAKER_LOG_LEVEL=DEBUG` and `caplog` at DEBUG no line of a kept or a failed call holds a word of title or text, and with `PHOENIX_API_KEY` set nothing is sent | ✓ 2026-12-23 |
| 1.3 | test | R3 | `tests/test_unanswered_requests.py` | FREQ-AC12, AC 6 | A request kept 31 days ago with `SPEAKER_CASE_DAYS=30`, and one kept before the days are set to 0, are still in `kept()` after `CaseStore(settings).tidy()`, inside `tidied(settings)` and after `CaseStore.delete_all()` | ✓ 2026-12-23 |
| 1.4 | code | R1, R2 | `src/homespeaker/unanswered/store.py` | | Move the body of `CaseStore._write` into `write_whole(file: Path, text: str) -> None` (makes the folder, `mkstemp` with `.tmp`, rename, unlinks what is left) and call it from `add` with `case.model_dump_json(exclude_none=True)`; rename `_ID` to `ID_PATTERN`. No test reaches either name | ✓ 2026-12-23 |
| 1.5 | code | R1, R2, R3, R8 | `src/homespeaker/unanswered/requests.py` | | New module as section 0 designs it: `State`, the frozen dataclass `Result`, the frozen model `FeatureRequest` (fields `id`, `at`, `way_in`, `ability`, `title`, `what_it_should_do` in this order, the last two `Field(repr=False)`), `RequestStore` (`add`, `kept`, `delete`, `delete_all`) on the folder `data_dir / "feature-requests"` using `write_whole`, `new_case_id` and `ID_PATTERN`, and `keep(settings, *, title, what_it_should_do, ability, way_in, now=utc_now) -> Result`: refuses blank, masks with `redact` then cuts to 100 and 1000, decides `known` from the kept requests (never for `other`), writes, and on `OSError` or `ValueError` logs `A feature request cannot be kept: <type name>` once and returns `failed` | ✓ 2026-12-23 |

### Phase 2: The command and the setup guide

Goal: the owner lists and deletes feature requests with `homespeaker unanswered requests`, and the setup guide says what is kept (R3, R4, R5, R8).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R4, R8 | `tests/test_unanswered_requests.py` | FREQ-AC13, FREQ-AC14, FREQ-AC15, FREQ-AC19, AC 6 | Through `cli.main`: `unanswered requests` prints every kept request with id, title, what it should do, ability, way in and local time (`SPEAKER_TIMEZONE`), an empty line between them, and nothing of a case; `No feature requests.` with none; `requests delete <id>` leaves the others; `requests delete --all` leaves none and keeps the cases; an unknown id and `../x` print `No feature request has the id <id>.` to standard error, exit 2 and delete nothing; the `unanswered` help line names feature requests; with `SPEAKER_LOG_LEVEL=DEBUG` the listing puts no word of a request into a log line | ✓ 2026-12-23 |
| 2.2 | test | R3 | `tests/test_unanswered_requests.py` | STORE-AC5, FREQ-AC12, AC 6 | With `SPEAKER_CASE_DAYS=0`, `unanswered requests` deletes every kept case and still lists the requests; `unanswered delete --all` leaves the requests listed | ✓ 2026-12-23 |
| 2.3 | test | R5 | `tests/test_unanswered_requests.py` | FREQ-AC16, FREQ-AC17, AC 6 | Read the `### Feature requests` part of `## The Telegram bot` in `docs/setup-guide.md`: it names the data folder and `feature-requests/`, says no number of days deletes them and that with `SPEAKER_CASE_DAYS=0` they are still kept, told and given issues; it holds the list, delete-one and delete-all commands through `docker compose --profile telegram exec telegram` and through `--profile gateway exec gateway`, matched as typed lines without their comments | ✓ 2026-12-23 |
| 2.4 | code | R4 | `src/homespeaker/unanswered/text.py` | | Widen the parameter of `in_full` to `Sequence[Case \| FeatureRequest]`; its output for cases is unchanged and no test pins the signature | ✓ 2026-12-23 |
| 2.5 | code | R3, R4, R8 | `src/homespeaker/cli.py` | | Add `unanswered requests` with the nested destination `request_action` and `delete <id> \| --all` in the form of the case parser; the help line of `unanswered` names feature requests; `_unanswered` tidies the cases first for every form, then handles requests with `RequestStore` and `in_full`, printing `No feature requests.`, or `No feature request has the id <id>.` to standard error with `EXIT_UNKNOWN_CASE` | ✓ 2026-12-23 |
| 2.6 | docs | R3, R5 | `docs/setup-guide.md` | | Add `### Feature requests` at the end of `## The Telegram bot` as section 0 lists it (what one is, `feature-requests/` in the data folder, readable by the services' user only, deleted by the owner only and by no number of days, with `SPEAKER_CASE_DAYS=0` still kept, told and given issues, the issue names the missing ability only, the three commands through `telegram` and `gateway`, no message and no issue without the bot, build and start the services together); the `SPEAKER_CASE_DAYS` line keeps the words `` `0` turns the keeping off ``, says it makes no issue for and deletes questions, and that feature requests stay; the paragraph on the message and issues names feature requests and no longer contradicts that | ✓ 2026-12-23 |

### Phase 3: The issues and the daily message

Goal: the bot's day opens and reopens the issues that feature requests call for and lists each new one to the owner once (R6, R7, R8).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R6, R8 | `tests/test_unanswered_issues.py` | ISS-AC1, ISS-AC2, ISS-AC3, ISS-AC4, ISS-AC7, ISS-AC12, ISS-AC20, ISS-AC21, ISS-AC23, AC 3, AC 4 | Add a helper that makes a `FeatureRequest` and pass it to `issues.run` as the third argument, and keep requests in `Bot` with `keep`: a request opens the issue of its ability with the text `The home was asked for something it cannot do yet.`, an empty line and `Ability: <ability>`, no `Causes:`; a case and a request of one ability give one issue with today's text; an open issue gets no second one; a request after the closing reopens, one before does not; `other` does nothing; a later case leaves a request's issue unedited; marker words in a request reach no request to GitHub; with 0 days and a request the issue opens and reopens. `test_with_no_kept_days_nothing_goes_to_github` stays as it is | ✓ 2026-12-23 | |
| 3.2 | test | R7, R8 | `tests/test_telegram_watch.py` | ALR-AC4, ALR-AC8, ALR-AC9, ALR-AC14, ALR-AC15, ALR-AC16, FREQ-AC19, AC 5 | Keep requests with `keep` at the home's time: nothing before 9:00; one message with the line `Feature requests since the last message: <n>`, `• <title>` with its white space joined and each line of the text indented by two spaces, after questions, `Issues:` and `Missing, as other:`; a `known` one is listed; a listed one is never listed again, also after a restart; with `SPEAKER_CASE_DAYS=0` it is sent; a request after that day's message or after an empty 9:00 waits a day; a deleted one is not listed; the message of requests alone holds the waiting links; a state file without `told_requests` loads; a failed send and the run for its issue put no word of a request into a log line at DEBUG. The existing message texts stay unchanged | ✓ 2026-12-23 | |
| 3.3 | test | R7 | `tests/test_telegram_watch.py` | ALR-AC17 | An alert sent in two parts whose second is not taken saves nothing: at the next try, and after a restart, the whole alert is given to `send` again and only then is it marked as told | ✓ 2026-12-23 | A message is marked as told only after all of it was sent |
| 3.4 | test | R7 | `tests/test_telegram_bot.py` | ALR-AC17 | Through the bot's own send (`alerting`, `FakeTelegram.failing_sends`) with a text of two parts and a second refused send: the next try sends every part from the first. `alerting` stands in for `Watch`, so the stand-in calls `send` again after the failure | ✓ 2026-12-23 | The bot's send raises for a part that Telegram does not take |
| 3.5 | code | R6, R8 | `src/homespeaker/unanswered/issues.py` | | `run(cases, github, requests: Sequence[FeatureRequest] = ())`: one loop over the abilities of cases and requests, `other` left out; `_open_or_reopen` takes the `at` times of both instead of the cases; where cases miss the ability the text is today's, where only requests do it is the new opening, an empty line and `Ability: <ability>`; the title is `Missing ability: <ability>` in both; no title or text of a request is read into a title or body. The existing test helper calls `run` with two arguments and holds | ✓ 2026-12-23 | |
| 3.6 | code | R6, R7, R8 | `src/homespeaker/telegram/watch.py` | | `_State.told_requests: tuple[str, ...] = ()`; `_check_issues` returns without a token, saves `issues_on` after the time check, takes no cases when the days are 0, reads the requests and returns before GitHub with 0 days and no request; `_check_cases` no longer returns for 0 days, takes no cases then, reads the requests, saves only `cases_on` when nothing is new, else sends and saves `told_cases`, `told_requests` (all kept ids) and clears the links; rename `case_message` to `day_message(cases, links, requests)` with the questions' lines only when there are new cases and the requests' part last. No test names `case_message` | ✓ 2026-12-23 | |

### Phase 4: The send keeps the words out of the log

Goal: sending an alert writes no line of the Telegram library that quotes it, at any level (R8).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R8 | `tests/test_logs.py` | FREQ-AC19, CFG-AC8 | `withheld("a.library")`: inside the block no record of any level of the named logger reaches a handler, other loggers and another context (a task started outside) still write, after the block the logger writes again, and entering twice adds one filter; the comment on the test names CFG-AC8 (CFG-B8) beside FREQ-AC19 | ✓ 2026-12-23 |
| 4.2 | test | R8 | `tests/test_telegram_bot.py` | FREQ-AC19, AC 4 | With `alerting`, `SPEAKER_LOG_LEVEL=DEBUG` and `caplog` at DEBUG, send a text with marker words three times over: taken, refused, and answered with a reply that is no JSON (`FakeTelegram` returns such bytes for the send); no captured line holds a marker word | ✓ 2026-12-23 |
| 4.3 | code | R8 | `src/homespeaker/logs.py` | | Add the context manager `withheld(*logger_names: str) -> Iterator[None]`: it adds to each named logger one shared filter (adding it again does nothing) and sets a `ContextVar` for the block; the filter drops every record while the variable is set | ✓ 2026-12-23 |
| 4.4 | code | R8 | `src/homespeaker/telegram/bot.py` | | Wrap the loop of `send` in `build` in `withheld("telegram.ext.ExtBot", "telegram.Bot", "telegram.request.BaseRequest")`; read the installed `telegram/request/_baserequest.py` for the name of the logger that writes the line of an unreadable reply and use that name as the third | ✓ 2026-12-23 |
| 4.5 | docs | R8 | `docs/specs/settings.spec.md` | | End the sentence of CFG-B8 with `(FUP-B13), and that no line the Telegram library logs about the requests that send an alert is written, at any level (FREQ-B19).`; end CFG-AC8 with `(FUP-B13), and that no line the Telegram library logs about the requests that send an alert is written at any level (FREQ-B19)`; add to `## Depends on` the row ``- `feature-requests.spec.md`: the lines of the Telegram library that are not written while an alert is sent``. No scenario and no other line changes | ✓ 2026-12-23 |

### Phase 5: The check of unanswered questions

Goal: the check judges an offer to note a feature request and the reply that it was noted, and the check cases cover both (R9, R10).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | test | R9 | `tests/test_unanswered_notes.py` | CASE-AC8, CHK-AC16, CHK-AC17, AC 7 | The instructions of a check's call hold the section `## Feature requests` with the sentence on a refusal that offers to note one, the sentence on a noted reply that no tool result contradicts (also where it says it still cannot), and the `could not help` bullet ends `save as "Feature requests" says` | ✓ 2026-12-23 |
| 5.2 | test | R10 | `tests/test_unanswered_eval.py` | CEV-AC14, AC 7 | The repository's cases with ids `feature-…` are at least 4, all with `spoken` given and no `tools`: refusals with an offer (kind `refusal`, `answered` false, one spoken `timers` and one written `music`, no cause) and noted replies (kind `answered`, with `earlier` holding the offer, expected answered, one spoken and one written). The other tests of the file, which pin the kinds, the ids and the counts of existing cases, hold with these cases | ✓ 2026-12-23 |
| 5.3 | code | R9 | `src/homespeaker/unanswered/instructions.md` | | Add `## Feature requests` after `## Asking back` with the two sentences of section 0, and end the bullet on `could not help or could not finish` with `, save as "Feature requests" says`. No test pins the text's version, which is computed | ✓ 2026-12-23 |
| 5.4 | code | R10 | `evals/case-checks.yaml` | | Add the four made-up `feature-…` cases of section 0 (two refusals with an offer, two noted replies with `earlier` and an agreeing question, one spoken and one written each, no `tools`); change no existing case | ✓ 2026-12-23 |

## 3. Verification

- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_unanswered_requests.py` | `uv run pytest` |
| AC 2 | `tests/test_unanswered_requests.py` | `uv run pytest` |
| AC 3 | `tests/test_unanswered_issues.py` | `uv run pytest` |
| AC 4 | `tests/test_telegram_bot.py` | `uv run pytest` |
| AC 5 | `tests/test_telegram_watch.py` | `uv run pytest` |
| AC 6 | `tests/test_unanswered_requests.py` | `uv run pytest` |
| AC 7 | `tests/test_unanswered_eval.py` | `uv run pytest` |

## 4. Docs to update

- `docs/setup-guide.md`: it says that `0` in `SPEAKER_CASE_DAYS` makes no issue and deletes what is kept, and that the bot's message and issues are about cases only, and it says nothing of feature requests
- `docs/specs/settings.spec.md`: CFG-B8 and CFG-AC8 say that every library line at `SPEAKER_LOG_LEVEL` or higher is written, and the Telegram library's lines about an alert's send are not (FREQ-B19)
