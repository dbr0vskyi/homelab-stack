# Review: conversation-feedback

## Findings

1. `evals/conversation-readings.yaml:382` not blocking: the case `interrupted-last-answer` expects `bad` for a cut-off answer with nothing after it, but the prompt asks for an `interrupted` sign only when "what they did next shows that they did not want it" (`src/homespeaker/reading/instructions.md:40`) and says an answer the person did not come back to gets no finding (line 25). A model that follows the prompt gives no finding, so `reading-eval` counts a miss, and a cut-off last answer at the speaker is not recorded; whether the model does so was not run here.

## Examined


1. `src/homespeaker/reading/held.py:113` `check` reads conversations that have been quiet for the quiet time; the times are 5 minutes (`gateway/service.py:74`) and 30 minutes (`telegram/bot.py:64`), and the bot's message and answer handlers call `heard`.
2. `src/homespeaker/telegram/bot.py:386` a late answer whose text starts as a background task's is not joined; `check` in `reading/held.py` reads only conversations of two exchanges or more.
3. `src/homespeaker/reading/held.py:152` the exchanges are sorted by the time asked and cut to the latest 20 before the one call in `reading/call.py:84`, with no retry.
4. `src/homespeaker/reading/call.py:93` `findings_of` turns the structured reply into verdict, kind of sign, reasons and the sentence on the conversation, and refuses a reply that did not end normally.
5. `src/homespeaker/reading/call.py:130` `_holds` drops words on no list and exchanges that do not exist, requires a later sign, and for `interrupted` the answer's own interrupted exchange.
6. `src/homespeaker/marked/store.py:86` `add_finding` adds the finding beside the mark; `keep_finding` (line 72) keeps a speaker's answer with no chat; a file without a finding is written without one (`tests/test_marked_answers.py`).
7. `src/homespeaker/marked/store.py:265` `_finding_is_due` deletes after 30 days from the reading, leaving marked answers; the `findings` command is at `cli.py:765`.
8. `src/homespeaker/reading/held.py:158` the reading runs apart from turns, on a daemon thread with a time limit, and a failure logs one warning with the error's type only; `close` is at line 127.
9. `src/homespeaker/reading/held.py:207` the journal entry of a reading is recorded before the reply is parsed, marked as a reading's.
10. `src/homespeaker/reading/held.py:170` the warning holds the error's type only; `telegram/watch.py:239` leaves readings out of the summary's entries.
11. `src/homespeaker/reading/held.py:143` nothing is held when the case days are 0 or the holder is closed; the bot and the gateway delete unmarked findings at their start (`marked/store.py:417`).
12. `evals/conversation-readings.yaml:369` the file holds 40 made-up cases with the five required sorts; `reading/evaluation.py` reports wrong and missed `bad` verdicts apart and runs from the `reading-eval` command (`cli.py:484`).
13. `docs/setup-guide.md:235` the section on reading finished conversations says the whole conversation goes to Claude, guests' words included, what is kept and for how long, and how to turn it off.

## Earlier review

1. `src/homespeaker/reading/held.py:116` blocking: wrong result against criterion 1, which ends a conversation after the quiet time "without a further turn" or "message". A turn or text that adds nothing (a failure, an apology, words of ending) is released without restarting the quiet time. For example, a chat answers at 9:00, a text at 9:29 fails and is sent again at 9:31: the conversation ends at 9:30, so the first exchange is alone and never read, and the retry begins a new one. At the speaker the same happens with 9:00, 9:04 and 9:06. `docs/specs/conversation-reading.spec.md` (READ-B5 and READ-B6, third scenarios) says what the code does, but the criterion ranks above it Visit: built
2. `src/homespeaker/marked/store.py:242` not blocking: the gateway's pass reads `*.json` only, so in a home without the bot a `.tmp` file left by an interrupted write of a spoken finding (with its question and answer) is never deleted by age; the bot's `tidy` also takes `*.tmp`
