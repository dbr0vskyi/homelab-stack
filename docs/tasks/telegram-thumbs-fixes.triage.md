# Triage: telegram-thumbs-fixes

## Task

Source: `docs/tasks/telegram-thumbs-fixes.task.md`. Puts right the faults that the reviews of the thumbs under an answer left (`docs/tasks/telegram-thumbs.review.md`), without adding to what the buttons do. The task says to change the specs first.

The task's `## Decided` section binds the run: a waiting press comes before the deletion at the start; the hourly deletion may still come before a waiting press when Telegram cannot be reached for more than an hour after a start, and the spec states it; a time-out is not a refusal (changes BTN-B5 and BTN-AC4, and criterion 10 of `docs/tasks/telegram-thumbs.task.md` is read so), with the spec saying what holds now without a note about the change; a late answer sent again after a time-out may arrive twice.

The task also asks: no real token, account number, name, place or message text in any file or commit; made-up words in tests and examples; no network in tests; a test forces the order or the wait it asserts and does not really wait for long; English only; plain code with the unusual explained; `make check` passes.

## Acceptance criteria

1. An unmarked answer older than its 2 days is deleted at a start of the bot, soon after the presses that waited at Telegram are handled, and then regularly, so that a bot that restarts more often than once an hour deletes it too. A press that waited marks its answer all the same, and a marked answer stays.
2. When Telegram asks the bot to wait before it changes the buttons under an answer, the bot waits as long as Telegram says and then shows the state that is kept, once, as the last tap left it. During the wait further presses are kept, and no answer, no other chat and no stop of the bot is held up beyond the bot's stop grace period. When the bot stops in between, the kept mark is right.
3. When the sending of an answer times out, what its buttons need stays kept, because the message may have arrived, and is deleted after 2 days like that of any answer nobody marked. When Telegram refuses the answer, nothing of it stays kept for the buttons.
4. A test through the bot proves that a kept answer holds the prompts with their versions and the models of the reply's model calls, and it fails when the bot hands on none.
5. These texts are true: the comment at `_message` and the line about at most 100 waiting messages in `src/homespeaker/telegram/bot.py`, since presses now come and count too; and the heading of F1 in `docs/research/telegram-button-presses.rsrch.md`, since the bot now asks for presses.
6. CFG-B8 in `docs/specs/settings.spec.md` has the wording it had before the first task, with nothing added but the lines that would quote a pressed or changed message (BTN-B24).
7. The spec of the outbox has a behaviour for the warning that is logged when a message is kept without its details: one line that names the type of the error and holds no word of the message.

## Intent

- Goal: the buttons under an answer keep their promises in the cases the reviews found: old unmarked answers really go away, the buttons catch up after Telegram's flood limit, a press under an answer that did arrive is not told "too old", and the specs, tests and texts say what is true
- In scope: the deletion at a start of the bot; the wait that Telegram asks for before buttons change; what is kept of an answer whose sending has an unknown outcome; a test of `prompts` and `models` through the bot; the three untrue texts of criterion 5; the wording of CFG-B8; an outbox behaviour for the warning
- Out of scope: any new button, reason or command; a longer limit than the one without Telegram that the task accepts; a `RetryAfter` on sending an answer, a notice or a reply to a press; the hourly deletion of cases of unanswered questions; whether a timed-out answer is journalled or noted as a case; preventing a late answer from arriving twice; the comment on `SPEAKER_CASE_DAYS` in `.env.example` (finding 4 of the earlier review)
- Assumptions:
  - A1: a change of buttons that is still waiting when the bot is told to stop is given up, so the buttons may stay stale until a next press under that answer; only the kept mark has to be right. If wrong: the stop has to wait for the change within the grace period, or the change has to be kept for the next start
  - A2: each further request of Telegram to wait is obeyed in the same way, and "once" means one successful change after the waiting, not one for each press made meanwhile. If wrong: the rate-limit behaviour needs a bound on the tries
  - A3: the wait holds for every change of buttons, their removal after a take-back with 0 days or a "too old" press included. If wrong: the behaviour is narrowed to the buttons of a kept answer
  - A4: a time-out on an earlier part of a long answer keeps the answer too, although no button was sent; it goes after 2 days. If wrong: the answer is discarded when its last part was never tried
  - A5: a send that is cancelled, as at a stop, has an unknown outcome and keeps the answer. If wrong: a cancelled send still discards it
  - A6: a timed-out answer is journalled and noted as a case as it is today. If wrong: the specs of the journal and of question cases change too

## Existing documents

- `docs/specs/answer-buttons.spec.md`: BTN-B5 and BTN-AC4 (an answer Telegram does not take keeps nothing), BTN-B14 and BTN-B23 (the buttons show what is kept), BTN-B19 (a waiting press is done), BTN-B20 and BTN-B21 (too old); says nothing about retrying a change of buttons or about a rate limit
- `docs/specs/marked-answers.spec.md`: MARK-B18 (unmarked answers go within 24 hours after 48 while the bot runs), MARK-B19 (take-back), MARK-B21 (0 days deletes at the start), MARK-B34 (kept when sent), MARK-B12, MARK-B13 and MARK-AC7 (prompts and models); says nothing about the order of a start's deletion and the waiting presses
- `docs/specs/outbox.spec.md`: OUT-B12 (kept for the moment), OUT-B16, OUT-B17 and OUT-AC19 (kept without details); names no warning for OUT-B17
- `docs/specs/settings.spec.md`: CFG-B8 and CFG-AC8, the log level and the lines that are never written
- `docs/specs/telegram-bot.spec.md`: TGB-B22 (waiting texts are answered), TGB-B37 and TGB-AC39 (the listing's line at 100 updates), TGB-B39 and TGB-B40 (a stop and its grace period), TGB-B21 (a start waits for Telegram)
- `docs/research/telegram-button-presses.rsrch.md`: how presses wait and count among the 100 updates; its F1 heading is untrue now
- `docs/research/telegram-polling-across-restarts.rsrch.md`: a start fetches what waits (F1, F2), at most 100 per request (F5), and a stop waits for the handlers' tasks with no time limit of its own (F6)
- `docs/research/telegram-send-refusals.rsrch.md`: which error of the library each answer of Telegram raises (F5)
- `docs/adr/telegram-bot-with-python-telegram-bot.adr.md`: the library of the bot; no criterion contradicts it
- `docs/tasks/telegram-thumbs.task.md` and `docs/tasks/telegram-thumbs.review.md`: the first task and its findings
- `docs/plans/telegram-thumbs.plan.md`: the plan of the first task

## Uncertainties

- U1 life cycle: with `SPEAKER_CASE_DAYS=0` the start deletes every unmarked answer before any press is fetched (`src/homespeaker/marked/store.py`, `tidied`); does that deletion also wait for the waiting presses now? Shapes MARK-B21 and BTN-B19. Route: owner
- U2 dependencies: what tells the bot that the presses Telegram held have been fetched and handled, with more than 100 updates waiting too and while new ones keep arriving? Shapes the event that the start's deletion follows. Route: source
- U3 failures: which errors of the library mean that Telegram refused the answer and which that nobody knows whether it arrived (time-out, lost connection, a connection never made, 502, 429, a revoked token)? Shapes what BTN-B5 keeps and discards; the task's rule is refused discards, unknown keeps. Route: source
- U4 limits: how soon after the waiting presses is "soon" in criterion 1? Detail of how the criterion is shown; the deletion has to happen in the same run of the bot, not at the next hourly pass. Route: plan
- U5 terms: criterion 6 asks for the wording CFG-B8 had before the first task, which the current file does not show; what was it? Detail: it restores words and changes no behaviour; the history of `docs/specs/settings.spec.md` holds it, and finding 7 of the review names two of the rewordings. Route: plan

## Gaps

- G1 spec update: deleting old unmarked answers at a start, after the waiting presses. `docs/specs/marked-answers.spec.md` owns it; MARK-B18 gives only 24 hours while the bot runs. Searched its behaviours for "start": only MARK-B20 and MARK-B21 (0 days). Findable
- G2 spec update: the order of a waiting press and the deletion, with its limit when Telegram is away for more than an hour after a start. `docs/specs/answer-buttons.spec.md` owns it; BTN-B19 and BTN-AC12 promise a waiting press without that limit. Findable
- G3 spec update: waiting as long as Telegram says before buttons change, keeping presses meanwhile, holding up no answer, chat or stop. `docs/specs/answer-buttons.spec.md` owns it. Searched the specs of answer buttons, marked answers, the bot, the outbox and question cases for "retry", "flood", "RetryAfter", "too many", "429": nothing. Findable
- G4 existing behaviour: a change of buttons that fails is tried again after 1, 2 and 5 seconds, then given up with a warning that names the error's type; a `BadRequest` is ignored (`src/homespeaker/telegram/buttons.py`, `_redraw`). `docs/specs/answer-buttons.spec.md` owns it; the same search found no behaviour. Findable
- G5 spec update: an answer whose sending has an unknown outcome stays kept for the buttons, a refused one does not. `docs/specs/answer-buttons.spec.md` owns it; BTN-B5 and BTN-AC4 discard after every failed send. Findable
- G6 spec update: the store holds an answer that may or may not have arrived and deletes it after 2 days. `docs/specs/marked-answers.spec.md` owns it; MARK-B34 speaks only of an answer that "has been sent". Findable
- G7 existing behaviour: the warning when a message is kept without its details (`src/homespeaker/outbox.py`, `send`). `docs/specs/outbox.spec.md` owns it; OUT-B17 states the keeping and no warning. Searched the spec for "warning": OUT-B5, OUT-B8, OUT-B10 and OUT-B11 only. Findable
- G8 spec update: the wording of the log-level rule. `docs/specs/settings.spec.md` states the behaviour; only its words change. Covered by CFG-B8 and CFG-AC8
- G9 spec update: a kept answer holds the prompts and models of the reply's model calls; only a test through the bot is missing. `docs/specs/marked-answers.spec.md` states it. Covered by MARK-B12 and MARK-AC7
- G10 spec update: the listing's line that accounts may be missing counts presses too. `docs/specs/telegram-bot.spec.md` states it; only the printed words are untrue. Covered by TGB-B37 and TGB-AC39

## Owner decisions

- U1: With `SPEAKER_CASE_DAYS=0`, should the deletion of all unmarked answers at a start also wait until the presses made while the bot was stopped are done?
  - Options: a) no, it deletes them at once as today, and such a press is told that the answer is too old; b) yes, it waits too, so such a press still marks its answer
  - Default: a
  - If wrong: with 0 days a press made while the bot was stopped is lost, and the deletion has to be moved behind the presses later

## Route

- Deliver: code
- Route: discovery
