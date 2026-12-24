# Hand-off: telegram-thumbs

## Problem

The owner has no way to say from a chat whether an answer of the smart agent was good or bad. The Telegram bot is to show a thumbs-up and a thumbs-down button under each answer and keep the marked answers on the Pi, delete the unmarked ones after 2 days, and never lose or delay an answer because of the buttons.

## Gaps closed

- G1: `docs/specs/answer-buttons.spec.md` (BTN-B1 to BTN-B23)
- G2: `docs/specs/marked-answers.spec.md` (MARK-B1 to MARK-B25, MARK-B34)
- G3: `docs/specs/marked-answers.spec.md` (MARK-B26 to MARK-B33)
- G4: `docs/specs/answer-buttons.spec.md` (BTN-B16, BTN-B17) and `docs/specs/telegram-bot.spec.md` (TGB-B12)
- G5: `docs/research/telegram-button-presses.rsrch.md`; the rules that rest on it are BTN-B18, BTN-B19 and TGB-B48
- G6: `docs/specs/telegram-bot.spec.md` (TGB-B33, TGB-B37, TGB-B38, TGB-B48, TGB-AC51, TGB-AC52)
- G7: `docs/specs/outbox.spec.md` (OUT-B1, OUT-B15, OUT-B16, OUT-B17)
- G8: `docs/specs/brain-client.spec.md` (BASK-B25) and `docs/specs/brain-tasks.spec.md` (BTASK-B32, BTASK-B33)
- G9: `docs/specs/answer-buttons.spec.md` (BTN-B24), `docs/specs/telegram-bot.spec.md` (TGB-B12), `docs/specs/settings.spec.md` (CFG-B8) and `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md` (F7 to F10)

## Uncertainties closed

- U1: Assumed: a kept file holds the fields of criterion 7 and need not load as a run of a report; a field that both have takes the report's name and kind (MARK-B17). If wrong: the work that later rates marked answers must convert them, or the files gain fields that older ones lack
- U2: Assumed: after a take-back the answer is kept until 2 days after it was sent, and never less than a day after the take-back (MARK-B19). If wrong: a correction of a wrong tap finds the answer gone, or unmarked words stay longer than wanted
- U3: Assumed: with `SPEAKER_CASE_DAYS=0` the reasons and the take-back still work, and an answer taken back is deleted and loses its buttons (BTN-B9, BTN-B11, MARK-B23). If wrong: the buttons still change what is kept in a home that turned them off, or a wrong mark can only be removed by the command
- U4: Assumed: `question` of a task's answer is the whole request the task was started for, `asked_at` is when the task's run began and `answer` keeps the request line, as it was sent. The kept tasks hold the request and the start, and no chat message (`src/homespeaker/brain/tasks.py`, lines 31-59; `src/homespeaker/brain/service.py`, lines 214-216). If wrong: the brain must also keep the chat message and its time for each task
- U5: Answered: a late message leaves from the run itself, which holds its tool calls, earlier exchanges and model calls with their prompts (`src/homespeaker/brain/service.py`, lines 678-758). A task's end holds tool calls in memory alone (lines 180-181, 509-515), and the kept tasks keep its model calls without their prompts (`src/homespeaker/brain/tasks.py`, lines 213-217). So after a restart (`service.py`, lines 544-566) `tool_calls` is null and `prompts` is empty (BTASK-B33), while `models` holds those of the model calls that could be kept (`service.py`, lines 426-431)

## Changed documents

- `docs/specs/answer-buttons.spec.md`: new
- `docs/specs/marked-answers.spec.md`: new
- `docs/specs/telegram-bot.spec.md`
- `docs/specs/outbox.spec.md`
- `docs/specs/brain-client.spec.md`
- `docs/specs/brain-tasks.spec.md`
- `docs/specs/settings.spec.md`
- `docs/specs/overview.spec.md`
- `docs/research/telegram-button-presses.rsrch.md`: new
- `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md`

## Decisions

- U1: default taken a (a kept file holds the fields of criterion 7, not all of a `RunResult`)
- U2: default taken a (2 days from the sending, at least a day from the take-back)
- U3: default taken a (reasons and take-back work with zero days)
- The chat side and the store are two specs: the store knows nothing of Telegram (stated by the task), and `telegram-bot.spec.md` has no room for the buttons' rules
- `--list-accounts` asks Telegram for presses too (TGB-B48): a request for messages alone would stop later presses from being kept (research note, F3, inferred there)

## Inferred behaviours

- TGB-B48: research note `docs/research/telegram-button-presses.rsrch.md` (F3)
- OUT-B16: read in `src/homespeaker/outbox.py` (lines 60-69), where a file that does not validate is dropped; follows the task's rule that no answer is lost because of the buttons
- OUT-B17: follows the task's rule that an answer whose words cannot be kept is sent without buttons; read in `src/homespeaker/outbox.py` (lines 36-57)
- BTASK-B33: read in `src/homespeaker/brain/service.py` (lines 180-181, 544-566) and `src/homespeaker/brain/tasks.py` (lines 213-217); the same limit as CASE-B35
- MARK-B7: a written question's `earlier` is the previous exchange that a reply holds (BRAIN-B35, `src/homespeaker/brain/reply_parts.py`, lines 53-76), and a task's model is sent nothing of its chat (BTASK-B7). Holding every exchange that a spoken question brought is discovery's choice: a case of one takes the last only (`src/homespeaker/brain/service.py`, lines 714-723)
- MARK-B12: TRACE-B19 names prompts and versions; `prompts` is empty where the requests are not known (`src/homespeaker/brain/tasks.py`, lines 213-217)
- MARK-B13: each model call names its model (`src/homespeaker/records.py`, lines 40-55); listing each once is discovery's choice
- MARK-B26: the listing's time is `asked_at`, as the listing of cases shows when a question was asked (`src/homespeaker/unanswered/text.py`, lines 13-38)

## Open questions

- None

## Left to the plan

- U6: how `result_cut` is told for a result of exactly the length at which a reply cuts, without a new field of the socket (`src/homespeaker/brain/reply_parts.py`, lines 25-50)
- Whether the texts of `earlier` are kept cut as a reply cuts them (BREC-B35), which nothing marks as `result_cut` does a result (`src/homespeaker/brain/reply_parts.py`, lines 53-76)
- U7: in what form the person is told that a press or a take-back cannot be kept, and that an answer is too old, also where Telegram takes no reply to the press (research note F6)
- U8: what an older bot does with a message that holds details; the outbox's model sets no rule on unknown fields (`src/homespeaker/outbox.py`, lines 26-33), and the library's default is to ignore them
- U9: the form of a marked answer's `id`
- Answering each press so that Telegram ends its progress sign, a refused press included, and whether that counts as sending to the chat (criterion 4)
- The level and the words of the line about a refused press (BTN-B17)
- A reason tapped under an answer that is not marked bad, from buttons not yet changed
- Errors of Telegram when buttons are changed: buttons that are already as asked, after a double tap, and a message that is deleted or cannot be changed (research note F7, F8)
- A refusal by Telegram of the buttons themselves must not lose the answer
- Whether an answer is written before it is sent or after, and what a crash between the two leaves behind
- How large the details in an outbox message and in a kept file may be, with many tool results (`src/homespeaker/brain/reply_parts.py`, lines 79-91)
- `show --all` without `--json`, `--json` with one id, the output where nothing is marked and the order of the listing
- Whether `delete --all` also clears unmarked answers and files left by a failed write, and whether `homespeaker marked` tidies before it reads, as `unanswered` does (`src/homespeaker/cli.py`, lines 659-660)
- A step back to an older bot, or an older `--list-accounts`, asks Telegram for messages only, so presses made meanwhile are not kept (research note F3)
- The name of the store's folder in the data folder, which the `telegram` service already mounts (`docker-compose.yml`, line 393)
- `--list-accounts` must leave out the account of a press: it takes the user of every update it gets (`src/homespeaker/telegram/bot.py`, line 378)

## Reach

- `src/homespeaker/cli.py` (lines 597-611, 647-693, 843-871): starts the bot and `--list-accounts`, and holds the command `unanswered` that `marked` sits beside
- `src/homespeaker/brain/tasks.py` (lines 31-84, 213-225): what of a task's run is kept for a restart
- `src/homespeaker/brain/reply_parts.py` (lines 25-104): masks and cuts the tool results of a reply and takes the previous exchange
- `src/homespeaker/brain/recorder.py` (lines 108-131, 247-331): collects a run's tool calls and model calls
- `src/homespeaker/records.py` (lines 30-84): the model call with the prompts it carried, and the tool call
- `src/homespeaker/logs.py` (lines 161-175): keeps a library's lines about a send out of the log
- `src/homespeaker/unanswered/cases.py` (lines 10-15): the two values of `way_in`
- `docker-compose.yml` (lines 297-440): the data folder and `SPEAKER_CASE_DAYS` of the gateway, the bot and the brain
- `tests/test_telegram_bot.py` (lines 74-176, 333, 1096): the fake Telegram ignores the kinds of update asked for, and two tests expect `["message"]`
- `tests/test_outbox.py` (lines 31-101): the tests of leaving and keeping a message
- `tests/test_brain_tasks.py` (lines 192-195): reads the outbox as texts and conversations only

## Reading list

- `docs/specs/answer-buttons.spec.md` (BTN-B1 to BTN-B24): the chat side that the plan implements
- `docs/specs/marked-answers.spec.md` (MARK-B1 to MARK-B34): the store and the command
- `docs/specs/telegram-bot.spec.md` (TGB-B12, TGB-B15, TGB-B33, TGB-B37, TGB-B38, TGB-B48): the log rule and `--list-accounts`
- `docs/specs/outbox.spec.md` (OUT-B1, OUT-B15 to OUT-B17): the optional details of a message
- `docs/specs/brain-client.spec.md` (BASK-B25): the details of a late answer
- `docs/specs/brain-tasks.spec.md` (BTASK-B32, BTASK-B33): the details of a task's answer
- `docs/specs/settings.spec.md` (CFG-B8): the library's lines that are not written
- `docs/research/telegram-button-presses.rsrch.md` (F1 to F9): how presses reach the bot and what limits a reply to one
- `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md` (F7 to F10): the library's lines that would quote a pressed message
- `src/homespeaker/telegram/bot.py` (lines 49-66, 97-105, 125-169, 216-253, 269-285, 294-389): updates asked for, handlers, sending, the outbox, the log filter and `--list-accounts`
- `src/homespeaker/outbox.py` (lines 26-69): the message's model and how waiting files are read
- `src/homespeaker/brain/service.py` (lines 160-182, 471-519, 544-566, 606-665, 678-758, 796-812): where late answers, ends of tasks and reminders are left, and what is known there
- `src/homespeaker/brain/messages.py` (lines 83-100): what a reply holds of tool calls, the earlier exchange and model calls
- `src/homespeaker/evaluation/report.py` (lines 100-143): the names and kinds of a run in a report
- `src/homespeaker/unanswered/store.py` (lines 86-92, 127-189): writing a file whole, the warning by type and tidying while the bot runs
- `src/homespeaker/unanswered/requests.py` (lines 61-100): a store that only the owner empties
- `src/homespeaker/cli.py` (lines 647-693, 843-871): the pattern for `homespeaker marked`
- `docs/setup-guide.md` (lines 146-229): the part of the guide that gains the buttons
- `tests/test_telegram_bot.py` (lines 58-176, 801-879, 1252-1290): the fake Telegram that presses must be added to, and the log tests
