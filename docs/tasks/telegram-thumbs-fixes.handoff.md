# Hand-off: telegram-thumbs-fixes

## Problem

The reviews of the thumbs under an answer left faults: old unmarked answers stay while the bot restarts often, the buttons do not wait as long as Telegram asks, and an answer whose sending timed out is thrown away although it may have arrived. The task also asks for one test through the bot, three true texts, the earlier wording of CFG-B8 and an outbox behaviour for a warning.

## Gaps closed

- G1: `docs/specs/marked-answers.spec.md` (MARK-B35, MARK-B36, a scenario of MARK-B21)
- G2: `docs/specs/answer-buttons.spec.md` (BTN-B19, BTN-AC12), with the order and its limit in MARK-B35 and MARK-B36 of `docs/specs/marked-answers.spec.md`
- G3: `docs/specs/answer-buttons.spec.md` (BTN-B28 to BTN-B31)
- G4: `docs/specs/answer-buttons.spec.md` (BTN-B25 to BTN-B27)
- G5: `docs/specs/answer-buttons.spec.md` (BTN-B5, BTN-B32)
- G6: `docs/specs/marked-answers.spec.md` (MARK-B34, MARK-AC21)
- G7: `docs/specs/outbox.spec.md` (OUT-B18, OUT-AC20)
- G8: `docs/specs/settings.spec.md` (CFG-B8)
- G9: `docs/specs/marked-answers.spec.md` (MARK-B12, MARK-B13, MARK-AC7) already states it; no edit, only the test through the bot is missing
- G10: `docs/specs/telegram-bot.spec.md` (TGB-B37, TGB-AC39) already states it; no edit, only the printed words are wrong

## Uncertainties closed

- U1: Assumed: the note's default a). With `SPEAKER_CASE_DAYS=0` a start deletes the unmarked answers at once, and a press that waited on one is told that it is too old (MARK-B21, BTN-B19). If wrong: such a press is lost, and the deletion has to move behind the presses.
- U2: Answered: neither the library nor the Bot API reports it, and it can be derived. Updates come oldest first, at most 100 a request, so once a request gives fewer, every waiting press is in that answer or an earlier one, and the library marks an update done when its handlers have ended (`docs/research/telegram-polling-across-restarts.rsrch.md`, F7 to F9, conclusion 7). The first of these is `inferred`.
- U3: Answered: refused are the answers 400, 401, 403, 404, 409 and 429, for which the library has classes of their own. After a time-out, a server error, a lost or refused connection or a cancel the error does not say whether Telegram took the message, and the task's rule then keeps (`docs/research/telegram-send-refusals.rsrch.md`, F5, F7, F8, conclusions 5 and 6; BTN-B5, BTN-B32).

## Changed documents

- `docs/specs/answer-buttons.spec.md`: BTN-B5 and BTN-B19 rewritten; BTN-B25 to BTN-B32 new; BTN-AC4 and BTN-AC12 rewritten; BTN-AC16 to BTN-AC21 new; the words of two `Depends on` rows
- `docs/specs/marked-answers.spec.md`: MARK-B34 rewritten; a scenario in MARK-B21; MARK-B35 and MARK-B36 new; MARK-AC14 and MARK-AC21 rewritten; MARK-AC22 and MARK-AC23 new; a `Depends on` row
- `docs/specs/outbox.spec.md`: OUT-B18 and OUT-AC20 new
- `docs/specs/settings.spec.md`: CFG-B8 reworded, no behaviour changed
- `docs/research/telegram-polling-across-restarts.rsrch.md`: F7 to F10, two conclusions, one open question
- `docs/research/telegram-send-refusals.rsrch.md`: F7 to F9, two conclusions
- `docs/research/telegram-button-presses.rsrch.md`: the heading of F1 is true (criterion 5); nothing is left to do for it

## Decisions

- U1: default taken a)
- The assumptions A1 to A5 of the triage note are written into BTN-B28 to BTN-B32 as the note states them; A6 changes no spec

## Inferred behaviours

- BTN-B25: tested in `tests/test_answer_buttons.py` (lines 427-454); the waits of 1, 2 and 5 seconds read in `src/homespeaker/telegram/buttons.py` (lines 39-40, 227-248)
- BTN-B26: read in `src/homespeaker/telegram/buttons.py` (lines 240-245); no test asserts the warning
- BTN-B27: one try tested in `tests/test_answer_buttons.py` (lines 427-454); that no warning is logged read in `src/homespeaker/telegram/buttons.py` (lines 238-239)
- MARK-B36: the limit that the task's `Decided` section asks the spec to state; the hourly deletion read in `src/homespeaker/marked/store.py` (lines 245-268)
- OUT-B18: extracted (criterion 7 asks for it); tested in `tests/test_outbox.py` (lines 88-115), read in `src/homespeaker/outbox.py` (lines 74-82)

## Open questions

- None

## Left to the plan

- U4: how soon "soon" is. The specs ask for the same run of the bot: MARK-AC22 says before it has run for an hour, and no shorter time is stated.
- U5: CFG-B8 has the two wordings back that finding 7 of `docs/tasks/telegram-thumbs.review.md` names. This step could not read git, so where "whatever it holds" stood is inferred (it follows CFG-AC8's aside) and no other word was compared. A step with a shell takes the sentence from the history of `docs/specs/settings.spec.md` ahead of the first task and adds the BTN-B24 lines only.
- CFG-B8's sentence is now longer than the 500 characters of the spec rule: criterion 6 asks for the earlier wording plus the BTN-B24 lines, and a criterion outranks that rule.
- How a start learns that the waiting presses are done (U2): a wait for the whole update queue also waits for the questions under way (polling note, F9), and with nothing waiting the first answer can come 50 seconds after the request (F10), so a bot stopped sooner deletes nothing in that run. `getWebhookInfo` gives a count of waiting updates (F8).
- A bot that restarts more often than hourly while Telegram is out of reach reaches neither deletion (MARK-B35, MARK-B36) until Telegram answers.
- `_redraw` runs under the lock of the chat's presses and inside the handler of the press, which a stop waits for without limit (polling note, F6). BTN-B30 and BTN-B31 need the wait in neither place.
- A change sent after a wait must be made from what is kept then, never from buttons computed before, and an older change must not land after a newer one (BTN-B14, BTN-B29).
- A change sent from a task of its own must still be inside `withheld` (BTN-B24), which holds only for its block and the tasks started in it.
- Whether a wait restarts or continues the 1, 2 and 5 seconds of other failures (BTN-B25, BTN-B28). Telegram's requests to wait have no bound (A2).
- Buttons stay as they were after a crash or a kill during a wait, until a press under that answer (BTN-B31 covers SIGTERM only).
- `retry_after` is a number or a `timedelta`, and reading it warns unless `PTB_TIMEDELTA` is set (send-refusals note, F9).
- Each try of an outbox message keeps its answer anew (`src/homespeaker/telegram/bot.py`, lines 265-285). Tries that end without word, every 30 seconds in an outage, then leave one kept answer each for 2 days, unless the plan uses one for the message.
- A discard that fails leaves the answer of a refused send to the deletion of old ones, as today (`src/homespeaker/marked/store.py`, lines 71-77).
- `docs/setup-guide.md` (line 179) speaks of sent answers: whether it should say that one which may not have arrived is kept too.
- Criterion 4: the fake replies of the bot's tests need model calls that carry prompts, so that the test fails when the bot hands on none.
- Criterion 5: the comment at `_message` and the printed line are code; the listing's test asserts only "may miss accounts", so it does not pin the new words.
- Existing tests that the new behaviours make wrong or incomplete: the two of BTN-AC4 whose "refusal" is a server error, and the cancelled send (`tests/test_answer_buttons.py`, lines 274-310); the fake Telegram gives `retry_after` to sends only, not to changes of buttons; `tests/test_marked_answers.py` (lines 534-567) asserts no deletion at a start where no press is fetched; the retry test carries BTN-AC5, and BTN-AC17 and BTN-AC18 are what it proves.

## Reach

- `src/homespeaker/logs.py` (lines 153-175): `withheld`, which the change of buttons runs inside
- `src/homespeaker/marked/answers.py` (lines 89-111): `details_of`, which the bot calls with the reply's model calls
- `src/homespeaker/cli.py` (lines 603-612): starts the bot and the listing
- `tests/test_answer_buttons.py` (lines 274-310, 427-484, 681-713): tests of the send, the retries and the start
- `tests/test_marked_answers.py` (lines 534-567): tests the deletion that runs while the program runs
- `tests/test_telegram_bot.py` (lines 123-257, 638-652): the fake Telegram and the listing's line

## Reading list

- `docs/specs/answer-buttons.spec.md` (BTN-B5, BTN-B19, BTN-B25 to BTN-B32, BTN-AC4, BTN-AC12, BTN-AC16 to BTN-AC21): the behaviours of the send, the retries, the wait and the waiting press
- `docs/specs/marked-answers.spec.md` (MARK-B12, MARK-B13, MARK-B18, MARK-B19, MARK-B21, MARK-B34 to MARK-B36, MARK-AC7, MARK-AC14, MARK-AC21 to MARK-AC23): what is kept and when it is deleted
- `docs/specs/outbox.spec.md` (OUT-B17, OUT-B18, OUT-AC20): the warning, which needs its test tag
- `docs/specs/settings.spec.md` (CFG-B8, CFG-AC8): the sentence to compare with git (U5)
- `docs/specs/telegram-bot.spec.md` (TGB-B37, TGB-AC39, TGB-B39, TGB-B40): the listing's line, and what a stop still does
- `docs/research/telegram-polling-across-restarts.rsrch.md` (F6 to F10): what a start and a stop can observe
- `docs/research/telegram-send-refusals.rsrch.md` (F5, F7 to F9): the library's errors and `retry_after`
- `src/homespeaker/telegram/buttons.py` (lines 39-40, 100-118, 137-248): the send, the presses and the change of buttons
- `src/homespeaker/marked/store.py` (lines 25-36, 46-82, 166-188, 245-268): keeping, discarding and the deletion
- `src/homespeaker/telegram/bot.py` (lines 61-66, 139-200, 242-303, 306-308, 331-393, 396-432): both ways of sending, the start and stop hooks, and the two texts
- `src/homespeaker/logs.py` (lines 153-175): how library lines are kept out of the log
- `src/homespeaker/outbox.py` (lines 55-82): the warning that exists
- `tests/test_answer_buttons.py` (lines 61-131, 133-195, 274-310, 427-484, 664-713): the helpers and the tests to change
- `tests/test_telegram_bot.py` (lines 123-257, 260-322, 638-652): the fake Telegram, the fake brain and how the bot is run
- `tests/test_marked_answers.py` (lines 65-86, 534-567): a model call with prompts, and the deletion test
- `tests/test_outbox.py` (lines 88-115): the test of the warning
- `docs/setup-guide.md` (lines 170-194): what the guide says is kept
