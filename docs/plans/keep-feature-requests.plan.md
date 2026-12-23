---
task: keep-feature-requests
complexity: complex
status: planned
specs: [docs/specs/feature-requests.spec.md, docs/specs/ability-issues.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/case-check.spec.md, docs/specs/case-check-evaluation.spec.md, docs/specs/case-store.spec.md]
---

# Plan: keep feature requests and lead them to the owner and the issues

## 0. Hand-off

- Triage note: `docs/tasks/keep-feature-requests.triage.md`; discovery hand-off: `docs/tasks/keep-feature-requests.handoff.md`
- Specs read: the six of the front matter and `docs/specs/overview.spec.md`
- Why this design: a feature request is not a case, so it gets a module and a folder of its own, where nothing that ages or deletes cases can reach it. The issue run and the daily message that exist take requests as a second input, so a question and a request of one ability meet in one place.
- Files opened beyond the reading list: `src/homespeaker/unanswered/text.py` (the listing can reuse it), `src/homespeaker/redaction.py` (masking), `docs/specs/case-store.spec.md` (STORE-B5 speaks of every form of the command), `docs/specs/overview.spec.md` (edited by discovery), `tests/test_unanswered_issues.py`, `tests/test_unanswered_notes.py`, `tests/test_telegram_bot.py` (what pins the code, and how an alert goes through the bot's own send), `tests/test_prompts.py` (whether the prompt's text is pinned; only its computed version is), `Makefile` and `tempergraph.commands.json` (commands)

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
- `bot.py` wraps the loop of `send` in `build` (every alert) in `withheld("telegram.ext.ExtBot", "telegram.Bot", "telegram.request.BaseRequest")`. The first two names are the research note's (F3). The third, for the line of an unreadable reply (F5), is inferred from the library's naming: the library is not installed in this worktree, so read it in `telegram/request/_baserequest.py` and use the name found there.
- Its test goes through the bot's own send with `alerting` of `tests/test_telegram_bot.py`, at `SPEAKER_LOG_LEVEL=DEBUG` with `caplog` at DEBUG: once taken, once refused, once with a reply that is no JSON.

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
| R8 | AC 4 | No word of a request's title or text reaches GitHub, the journal, a trace or a log line of any level, the library's lines of the send included | ISS-B8, FREQ-B18, FREQ-B19 |
| R9 | AC 7 | The check is told that a refusal with an offer to note a request does not answer and that the reply that it was noted does | CASE-B8, CHK-B16, CHK-B17 |
| R10 | AC 7 | The check cases hold at least 4 about a feature request, and no existing expected verdict changes | CEV-B14 |

## 2. Phases

### Phase 1: Keeping a feature request

Goal: `keep` stores a feature request and says `noted`, `known` or `failed`, with no word of it in a log line (R1, R2, R3, R8).
Weight: light

### Phase 2: The command and the setup guide

Goal: the owner lists and deletes feature requests with `homespeaker unanswered requests`, and the setup guide says what is kept (R3, R4, R5, R8).
Weight: light

### Phase 3: The issues and the daily message

Goal: the bot's day opens and reopens the issues that feature requests call for and lists each new one to the owner once (R6, R7, R8).
Weight: light

### Phase 4: The send keeps the words out of the log

Goal: sending an alert writes no line of the Telegram library that quotes it, at any level (R8).
Weight: light

### Phase 5: The check of unanswered questions

Goal: the check judges an offer to note a feature request and the reply that it was noted, and the check cases cover both (R9, R10).
Weight: light

## 3. Verification

- `uv run pytest`
- `make check`

## 4. Docs to update

- `docs/setup-guide.md`: it says that `0` in `SPEAKER_CASE_DAYS` makes no issue and deletes what is kept, and that the bot's message and issues are about cases only, and it says nothing of feature requests
