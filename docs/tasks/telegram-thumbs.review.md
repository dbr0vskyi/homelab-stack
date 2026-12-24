# Review: telegram-thumbs

## Findings

1. `src/homespeaker/marked/store.py:249` blocking: a missing result (criterion 5). The bot tidies before it polls, so a press made while it was stopped, under an answer that was then younger than 48 hours, is lost if the answer is older than 48 hours at the start: the file is deleted first, the press is told "too old" and nothing is marked
2. `src/homespeaker/outbox.py:79` blocking: a missing result (criterion 10). When the disk takes a late or task answer's message only without its details, it is written so and nothing is logged; the answer then arrives without buttons and no warning names the type of the error
3. `src/homespeaker/telegram/buttons.py:240` not blocking: a rate-limit refusal is retried after 1, 2 and 5 seconds whatever wait Telegram asks for; if that wait is longer, for example after many quick taps, the buttons stay behind what is kept
4. `.env.example:109` not blocking: the comment on `SPEAKER_CASE_DAYS` speaks of unanswered questions only, and not that 0 also turns the buttons off and deletes unmarked answers at the bot's start

## Examined


1. `src/homespeaker/telegram/bot.py:152` only a reply with no failure that is not pending gets details, and so the thumbs
2. `src/homespeaker/telegram/buttons.py:166` a press applies the mark and redraws the buttons, with no new message on success and no model call
3. `src/homespeaker/marked/store.py:102` a reason is toggled on a bad mark only; marking good and taking back clear the reasons
4. `src/homespeaker/telegram/buttons.py:177` a kept answer of another chat is ignored here; account, group and unknown data are refused from line 154
5. `src/homespeaker/marked/store.py:249` the tidying at the start runs before a waiting press is handled (finding 1)
6. `src/homespeaker/telegram/buttons.py:195` an answer that is not held gets the notice and loses its buttons
7. `src/homespeaker/marked/answers.py:55` the kept fields, the fixed reason words and the cut of a result are as the criterion lists them
8. `src/homespeaker/marked/store.py:46` keys are masked and the file is written whole; the chat name is the one field that holds the account number
9. `src/homespeaker/marked/store.py:175` unmarked answers are due after 48 hours, or at once with 0 days, and marked ones never
10. `src/homespeaker/outbox.py:79` the retry without details logs no warning (finding 2); a refused send discards the kept answer
11. `src/homespeaker/telegram/buttons.py:145` presses take their own lock for each chat, not the one of the questions
12. `src/homespeaker/cli.py:697` list, show, show all, delete and delete all act on marked answers only, and an unknown id exits with 2
13. `src/homespeaker/telegram/bot.py:71` the filter drops lines that hold a press; a change of buttons is made with the quoting loggers withheld
14. `src/homespeaker/telegram/bot.py:417` accounts are taken from messages only, and the request names no offset
15. `docs/setup-guide.md:170` the part says what the buttons do, how long and where answers are kept, the commands and how to turn the buttons off
