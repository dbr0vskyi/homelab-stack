# Triage: keep-feature-requests

## Task

Source: `docs/tasks/keep-feature-requests.task.md`. Build the part that keeps a feature request a person agreed to (`homespeaker.unanswered.requests.keep(settings, title=..., what_it_should_do=..., ability=..., way_in=...)`, with a result whose `state` is `noted`, `known` or `failed`; it may block on the disk, never on the network), and leads it to the owner and to the GitHub issues. The smart agent's offer and its tool follow in a task of their own.

## Acceptance criteria

1. A request is kept in the data folder with its title, what it should do, the missing ability from the closed list (`other` included), the way in and the time. Only the services' user can read it, and a stop in the middle of writing leaves no half request. Title and text are cut to a fixed length.
2. The result is `noted` for a kept request, `known` when a request for the same ability other than `other` was kept before (the new one is kept too), and `failed` when it cannot be written. The call never raises for a full disk or a missing folder, and a failure is logged by its type only.
3. With a GitHub token, the bot's daily run opens or reopens the issue of the request's ability by the same rules as for an unanswered question. A question and a request for the same ability lead to one issue. A request for `other` leads to no issue.
4. No word of a request's title or text reaches GitHub, the journal, a trace or a log line.
5. The bot's daily message to the owner lists each new request once, with its title and what it should do, apart from the questions without a useful answer. It is sent also on a day with requests and no such questions, and still at most once a day.
6. Requests are kept until the owner deletes them, whatever `SPEAKER_CASE_DAYS` says, because the person asked for them to be noted. `homespeaker unanswered requests` lists them, and one or all can be deleted there. The setup guide says so.
7. `evals/case-checks.yaml` has at least 4 more made-up cases: a refusal with an offer to note a request is not answered, and the reply that a request was noted, after the person agreed, is answered. No existing expected verdict changes, and the operator measures the set with the real model.

## Intent

- Goal: what a person asks the home to learn is not lost: the owner reads it in their own words, and the public repository learns only which ability is missing
- In scope: the `keep` function and its result; storing requests; the issues they call for; their listing in the bot's daily message; listing and deleting them with `homespeaker unanswered requests`; the setup guide; new check cases in `evals/case-checks.yaml`
- Out of scope: the smart agent's offer to note a request, its tool and its instructions; the voice gateway or the bot calling `keep`; editing or merging requests; finding requests that say the same thing in other words; any word of a request in an issue
- Assumptions:
  - A1: a request is not a case: the age limit, `SPEAKER_CASE_DAYS=0`, `homespeaker unanswered` with no action, `unanswered show` and `unanswered delete` (`--all` too) leave requests alone. If wrong: the case store's behaviours must include requests, and a delete of cases would delete them
  - A2: keys and secrets of the settings are masked in a request's title and text as in a case (STORE-B3). If wrong: one behaviour and its test are dropped
  - A3: a request kept after that day's message, or after the bot has looked at 9:00 or later and found nothing new, waits for the next day, as a case does (ALR-B5). If wrong: the timing of the message is rewritten
  - A4: the requests and the questions are parts of one message, and that message holds the day's issue links also when only requests are new. If wrong: the owner-alerts behaviours on the message and its links change
  - A5: a request noted as `known` is listed to the owner like any new one. If wrong: the message leaves repeats out

## Existing documents

- `docs/specs/case-store.spec.md`: cases in the data folder, their permissions, key masking, age limit, `homespeaker unanswered` and the setup guide's part on it. Nothing on requests
- `docs/specs/ability-issues.spec.md`: the daily run, one issue for each missing ability, reopening, `other`, what an issue holds, markers, the token. Issues come from cases only
- `docs/specs/owner-alerts.spec.md`: the daily message about cases, its links and its once-a-day rule
- `docs/specs/question-cases.spec.md`: the closed lists of abilities (CASE-B12) and ways in, what a case is, words kept out of the log (CASE-B24)
- `docs/specs/case-check.spec.md`: what the check's model is told counts as answered (CASE-B8, CHK-B6 to CHK-B15). Nothing on a noted request
- `docs/specs/case-check-evaluation.spec.md`: what `evals/case-checks.yaml` must hold
- `docs/specs/settings.spec.md`: the data folder, `SPEAKER_CASE_DAYS`, `GITHUB_ISSUES_TOKEN`
- `docs/specs/brain-records.spec.md` (read in the capability list only): traces and replies hold a run's tool calls
- `docs/research/library-log-lines-that-quote-a-transcript.rsrch.md` (named in the file list, not read): log lines of libraries that quote words

## Uncertainties

- U1 limits: to how many characters are the title and what it should do cut? Shapes the boundary the keeping behaviour states. Route: owner
- U2 life cycle: with `SPEAKER_CASE_DAYS=0`, do requests still get issues and appear in the daily message? Criteria 3 and 5 state no condition, while ISS-B1, ISS-AC12, ALR-B5 and the setup guide say that 0 means no issue, and the code skips both (`src/homespeaker/telegram/watch.py`, lines 173 and 188). Shapes the issue and message behaviours. Route: owner
- U3 failures: what does `keep` do with a blank title or text, or an ability or way in that is on no closed list? Criterion 2 names only a full disk and a missing folder. Shapes the failure behaviour. Route: owner
- U4 side effects: does "a trace" in criterion 4 reach beyond what this part writes? The later tool's arguments would be in the brain's traces and replies (BREC-B38 and the trace behaviours of `brain-records.spec.md`). Shapes whether this task changes what the brain records. Route: owner
- U5 side effects: does "a log line" in criterion 4 include DEBUG lines, such as a library's line that quotes the message sent to Telegram? Existing rules for words stop above DEBUG (CASE-B24). Shapes the log behaviour and what a test observes. Route: code
- U6 life cycle: does `known` count only requests that are still kept, so that one deleted by the owner no longer makes the next `known`? Detail of "kept before": read it as still kept. Route: plan
- U7 failures: is a missing data folder made and the request noted, as the case store does (`src/homespeaker/unanswered/store.py`, line 146), with `failed` only when that cannot be done? Detail. Route: plan
- U8 names: what are the forms that delete one request or all under `homespeaker unanswered requests`, and do they follow those of cases? Detail of the command. Route: plan
- U9 data: what fixed words open an ability issue that only requests call for? Today's opening says a question could not be answered and the text lists causes (`src/homespeaker/unanswered/issues.py`, lines 34 and 153 to 155), and a request has no cause. The task settles that nothing but the ability is named, so only the wording is open. Detail. Route: plan
- U10 limits: how are the at least 4 check cases split between refusals with an offer and noted replies, and how are they asked (spoken or written)? Detail: criterion 7 asks for both sorts. Route: plan

## Gaps

- G1 spec gap: keeping a feature request: what is stored, who can read it, whole writes, cutting, masking, the `keep` call and its three states, its failure log, and how long it stays. No spec owns it yet (a new capability, feature requests). Searched `docs/specs/`, `docs/adr/`, `docs/research/` for "feature request", "offer to note", "noted": nothing on requests. Findable
- G2 spec update: issues for a missing ability that a request names, alone or together with questions, reopening by a later request, what such an issue holds, and no word of a request sent. Owner: `docs/specs/ability-issues.spec.md` (ISS-B1, ISS-B2, ISS-B4, ISS-B5, ISS-B8, ISS-B19), which speaks of cases only. Findable
- G3 spec update: the daily message lists new requests once, apart from the questions, and is sent with requests alone. Owner: `docs/specs/owner-alerts.spec.md` (ALR-B3, ALR-B5, ALR-B6), which speaks of cases only. Findable
- G4 spec update: reading and deleting requests with `homespeaker unanswered requests`, and the setup guide's words on what is kept, for how long, and in a home without the bot. Owner of the command: `docs/specs/case-store.spec.md` (STORE-B6 to STORE-B11); whether these rules sit there or with G1's capability is one owner for each rule. Findable
- G5 spec gap: how the check judges an offer to note a request and the reply that it was noted. Owner: `docs/specs/case-check.spec.md`; CASE-B8 counts a refusal as not answered and says nothing of noting. Searched it for "note", "request", "offer": nothing on this. The check's prompt is `src/homespeaker/unanswered/instructions.md`. Findable
- G6 spec update: the check cases cover offers to note a request and noted replies. Owner: `docs/specs/case-check-evaluation.spec.md` (CEV-B1 to CEV-B12), which names neither. Findable
- G7 existing behaviour: a message to the owner longer than Telegram takes is sent in several parts, and is marked as told only after the last one, so a failed part sends it whole again (`src/homespeaker/telegram/bot.py`, lines 276 to 280; `src/homespeaker/telegram/watch.py`, lines 196 and 197). Requests' texts make it longer. Owner: `docs/specs/owner-alerts.spec.md`, whose behaviours do not state the parts. Findable

## Owner decisions

- U1: To how many characters are a request's title and "what it should do" cut?
  - Options: a) title 100, text 1000; b) title 200, text 2000; c) title 80, text 500
  - Default: a
  - If wrong: words the person said are lost from longer requests, or the daily message grows longer than the owner wants
- U2: With `SPEAKER_CASE_DAYS=0` (no questions kept), should requests, which are still kept, also reach the daily message and GitHub issues?
  - Options: a) yes, both, as criteria 3 and 5 state no condition; b) the daily message only, no issue; c) neither, they are only listed by the command
  - Default: a
  - If wrong: a home that set 0 gets issues or messages that its setup guide said it would not
- U3: What should `keep` do with a blank title or text, or with an ability or way in that is not on its closed list?
  - Options: a) return `failed`, keep nothing and log the type only; b) raise an error to the caller; c) keep it, with an unknown ability as `other` and a blank field as it is
  - Default: a
  - If wrong: the calling program's author does not learn of a mistake from an error, or a request that could have been kept is lost
- U4: Does "no word reaches a trace" (criterion 4) cover only what this task builds, or must the brain's traces and replies also leave these words out once its tool calls this part?
  - Options: a) only what this task builds; the tool's own task decides about its traces; b) this task also makes the brain leave out the arguments of the coming tool
  - Default: a
  - If wrong: the later task sends the words of requests to the trace store on the home server unless it prevents that itself

## Route

- Deliver: code
- Route: discovery
