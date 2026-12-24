# Hand-off: telegram-thumbs-fixes

## Problem

The reviews of the thumbs under an answer left faults in the deletion at a start, in the change of buttons at a rate limit and in what is kept after a failed send; the task also asks for one test through the bot, three true texts, the earlier wording of CFG-B8 and an outbox behaviour for a warning. The code and tests are built, and BTN-B5 now says what they do when Telegram refuses a later try of an answer that an earlier try may have delivered: the answer stays kept.

## Gaps closed

- G1: `docs/specs/marked-answers.spec.md` (MARK-B35, MARK-B36, a scenario of MARK-B21)
- G2: `docs/specs/answer-buttons.spec.md` (BTN-B19, BTN-AC12), with the order and its limit in MARK-B35 and MARK-B36 of `docs/specs/marked-answers.spec.md`
- G3: `docs/specs/answer-buttons.spec.md` (BTN-B28 to BTN-B31)
- G4: `docs/specs/answer-buttons.spec.md` (BTN-B25 to BTN-B27)
- G5: `docs/specs/answer-buttons.spec.md` (BTN-B5, BTN-B32)
- G6: `docs/specs/marked-answers.spec.md` (MARK-B34, MARK-AC21)
- G7: `docs/specs/outbox.spec.md` (OUT-B18, OUT-AC20)
- G8: `docs/specs/settings.spec.md` (CFG-B8)
- G9: `docs/specs/marked-answers.spec.md` (MARK-B12, MARK-B13, MARK-AC7) already states it; no edit, only the test through the bot was missing
- G10: `docs/specs/telegram-bot.spec.md` (TGB-B37, TGB-AC39) already states it; no edit, only the printed words were wrong

## Uncertainties closed

- U1: Assumed: the note's default a). With `SPEAKER_CASE_DAYS=0` a start deletes the unmarked answers at once, and a press that waited on one is told that it is too old (MARK-B21, BTN-B19). If wrong: such a press is lost, and the deletion has to move behind the presses.
- U2: Answered: neither the library nor the Bot API reports it, and it can be derived. Updates come oldest first and the library marks an update done when its handlers have ended (`docs/research/telegram-polling-across-restarts.rsrch.md`, F7 to F9, conclusion 7). The bot counts the updates that `getWebhookInfo` says wait (F8) and then waits for the presses (`src/homespeaker/telegram/bot.py`, lines 100-116, 349-358, 395-404).
- U3: Answered: refused are the answers 400, 401, 403, 404, 409 and 429, for which the library has classes of their own. After a time-out, a server error, a lost or refused connection or a cancel the error does not say whether Telegram took the message, and the task's rule then keeps (`docs/research/telegram-send-refusals.rsrch.md`, F5, F7, F8, conclusions 5 and 6; BTN-B5, BTN-B32).

## Changed documents

- `docs/specs/answer-buttons.spec.md`: BTN-B5 and BTN-B19 rewritten; BTN-B25 to BTN-B32 new; BTN-AC4 and BTN-AC12 rewritten; BTN-AC16 to BTN-AC21 new; the words of two `Depends on` rows. In this visit: BTN-B5, BTN-B32, BTN-AC4 and BTN-AC16
- `docs/specs/marked-answers.spec.md`: MARK-B34 rewritten; a scenario in MARK-B21; MARK-B35 and MARK-B36 new; MARK-AC14 and MARK-AC21 rewritten; MARK-AC22 and MARK-AC23 new; a `Depends on` row. In this visit: MARK-B34 and MARK-AC21
- `docs/specs/outbox.spec.md`: OUT-B18 and OUT-AC20 new
- `docs/specs/settings.spec.md`: CFG-B8 reworded, no behaviour changed
- `docs/research/telegram-polling-across-restarts.rsrch.md`: F7 to F10, two conclusions, one open question
- `docs/research/telegram-send-refusals.rsrch.md`: F7 to F9, two conclusions
- `docs/research/telegram-button-presses.rsrch.md`: the heading of F1 is true (criterion 5); nothing is left to do for it

## Decisions

- U1: default taken a)
- The assumptions A1 to A5 of the triage note are written into BTN-B28 to BTN-B32 as the note states them; A6 changes no spec
- A refusal of a later try discards nothing that an earlier try may have delivered. The task's `Decided` section ends the old rule for an answer of which nobody knows whether it arrived (BTN-B5, BTN-B32)

## Inferred behaviours

- BTN-B5 (its condition on earlier tries) and BTN-B32 (its later refusal): follow from the task's `Decided` section; read in `src/homespeaker/telegram/buttons.py` (lines 116-147), tested in `tests/test_answer_buttons.py` (lines 428-441)
- BTN-B25: tested in `tests/test_answer_buttons.py` (lines 638-664); the waits of 1, 2 and 5 seconds read in `src/homespeaker/telegram/buttons.py` (lines 50-51, 246-286)
- BTN-B26: tested in `tests/test_answer_buttons.py` (lines 638-664); read in `src/homespeaker/telegram/buttons.py` (lines 277-283)
- BTN-B27: tested in `tests/test_answer_buttons.py` (lines 667-681); read in `src/homespeaker/telegram/buttons.py` (lines 273-274)
- MARK-B34 (a mark made between two tries stays): read in `src/homespeaker/marked/store.py` (lines 67-72), tested in `tests/test_marked_answers.py` (lines 297-326)
- MARK-B36: the limit that the task's `Decided` section asks the spec to state; the hourly deletion read in `src/homespeaker/marked/store.py` (lines 260-283)
- OUT-B18: extracted (criterion 7 asks for it); tested in `tests/test_outbox.py` (lines 88-115), read in `src/homespeaker/outbox.py` (lines 55-82)

## Open questions

- None

## Left to the plan

- The spec changes of this visit (BTN-B5, BTN-B32, BTN-AC4, BTN-AC16, MARK-B34, MARK-AC21) describe what the code does and the tests assert; the tests carry these criterion ids, BTN-AC16 and BTN-AC4 included.
- U4: how soon "soon" is. The specs ask for the same run of the bot (MARK-AC22 says before it has run for an hour); the bot deletes right after the waiting presses.
- U5: CFG-B8 holds the sentence from before the first task with only the BTN-B24 lines added; it was taken from the history of the file (`docs/tasks/telegram-thumbs-fixes.report.md`, Row 4.5). Its sentence is longer than the 500 characters of the spec rule, as criterion 6 outranks that rule.
- The start's deletion waits for as many updates as were counted (`src/homespeaker/telegram/bot.py`, lines 100-116). If one expires at Telegram between the count and the first fetch, it waits for a newer one, and only the hourly deletion (MARK-B36) runs meanwhile (review, finding 3). The polling note (conclusion 7) describes another way, a request that gives fewer than 100 updates.
- A restart between a try that ended with no word and the next try keeps the answer a second time under a new id, as the ids of the tries live in memory (`src/homespeaker/telegram/bot.py`, lines 303 and 338; review, finding 2).
- A late answer marked between a try that timed out and the next one: the next message shows the two thumbs (BTN-B1) although the mark is kept (report, "A case left as it is").
- A bot that restarts more often than hourly while Telegram is out of reach reaches neither deletion (MARK-B35, MARK-B36) until Telegram answers.
- Buttons stay as they were after a crash or a kill during a wait, until a press under that answer (BTN-B31 covers SIGTERM only).
- A discard that fails leaves the answer of a refused send to the deletion of old ones (`src/homespeaker/marked/store.py`, lines 86-92), and a later try of the same outbox message takes it for one that may have arrived.
- The design notes of the earlier visit are settled in the plan (`docs/plans/telegram-thumbs-fixes.plan.md`, "Left to the plan and notes of the review").

## Reach

- `src/homespeaker/logs.py` (lines 160-175): `withheld`, which the change of buttons runs inside
- `src/homespeaker/marked/answers.py` (lines 89-111): `details_of`, which the bot calls with the reply's model calls
- `src/homespeaker/cli.py` (lines 603-612): starts the bot and the listing
- `tests/test_answer_buttons.py` (lines 298-441, 638-912, 1131-1360): tests of the send, the change of buttons and the start
- `tests/test_marked_answers.py` (lines 297-326, 533-600): tests of a keep under a given id and of the deletions
- `tests/test_telegram_bot.py` (lines 126-275, 674-734, 923-936): the fake Telegram, the listing's line and a timed-out last part

## Reading list

- `docs/specs/answer-buttons.spec.md` (BTN-B5, BTN-B19, BTN-B25 to BTN-B32, BTN-AC4, BTN-AC12, BTN-AC16 to BTN-AC21): the behaviours of the send, the retries, the wait and the waiting press
- `docs/specs/marked-answers.spec.md` (MARK-B12, MARK-B13, MARK-B18, MARK-B19, MARK-B21, MARK-B34 to MARK-B36, MARK-AC7, MARK-AC14, MARK-AC21 to MARK-AC23): what is kept and when it is deleted
- `docs/specs/outbox.spec.md` (OUT-B17, OUT-B18, OUT-AC20): the warning
- `docs/specs/settings.spec.md` (CFG-B8, CFG-AC8): the log-level sentence
- `docs/specs/telegram-bot.spec.md` (TGB-B37, TGB-AC39, TGB-B39, TGB-B40): the listing's line, and what a stop still does
- `docs/research/telegram-polling-across-restarts.rsrch.md` (F6 to F10): what a start and a stop can observe
- `docs/research/telegram-send-refusals.rsrch.md` (F5, F7 to F9): the library's errors and `retry_after`
- `docs/plans/telegram-thumbs-fixes.plan.md` (Design: the send; rows of R6 and R7): the plan that already builds the rule of BTN-B5 and BTN-B32
- `docs/tasks/telegram-thumbs-fixes.review.md` (findings 1 to 3): what the code review saw
- `docs/tasks/telegram-thumbs-fixes.report.md` (Row 4.5, "A case left as it is"): what the code step found
- `src/homespeaker/telegram/buttons.py` (lines 50-56, 116-147, 180-286, 289-359): the send, the presses and the change of buttons
- `src/homespeaker/marked/store.py` (lines 25-29, 46-92, 181-203, 260-283): keeping, discarding and the deletion
- `src/homespeaker/telegram/bot.py` (lines 100-116, 173-234, 276-358, 387-440, 493-499): both ways of sending, the start and stop hooks, and the listing's line
- `src/homespeaker/logs.py` (lines 160-175): how library lines are kept out of the log
- `src/homespeaker/outbox.py` (lines 55-82): the warning
- `tests/test_answer_buttons.py` (lines 65-135, 298-441, 638-912, 1131-1360): the helpers and the tests of this task
- `tests/test_telegram_bot.py` (lines 126-275, 674-734, 923-936): the fake Telegram and its use
- `tests/test_marked_answers.py` (lines 297-326, 533-600): a keep under a given id and the deletions
- `tests/test_outbox.py` (lines 88-115): the test of the warning
- `docs/setup-guide.md` (lines 170-194): what the guide says is kept
