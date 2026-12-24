# Review: conversation-feedback

## Findings

1. `src/homespeaker/reading/held.py:116` blocking: wrong result against criterion 1, which ends a conversation after the quiet time "without a further turn" or "message". A turn or text that adds nothing (a failure, an apology, words of ending) is released without restarting the quiet time. For example, a chat answers at 9:00, a text at 9:29 fails and is sent again at 9:31: the conversation ends at 9:30, so the first exchange is alone and never read, and the retry begins a new one. At the speaker the same happens with 9:00, 9:04 and 9:06. `docs/specs/conversation-reading.spec.md` (READ-B5 and READ-B6, third scenarios) says what the code does, but the criterion ranks above it
2. `src/homespeaker/marked/store.py:242` not blocking: the gateway's pass reads `*.json` only, so in a home without the bot a `.tmp` file left by an interrupted write of a spoken finding (with its question and answer) is never deleted by age; the bot's `tidy` also takes `*.tmp`

## Examined


1. `src/homespeaker/reading/held.py:168` `check` ends a conversation after the quiet time since the last join or the start of a turn or text still under way; the speaker's time is 5 minutes (`gateway/service.py`) and a chat's 30 (`telegram/bot.py`); a released turn does not restart it, see finding 1
2. `src/homespeaker/reading/held.py:178` only a conversation of two or more exchanges is read; `telegram/bot.py` joins no reminder, no task message (by its lead) and no notice
3. `src/homespeaker/reading/held.py:210` the exchanges are sorted by the time asked and cut to the latest 20; `reading/call.py` sends them in one call, each with `spoken` and `interrupted`
4. `src/homespeaker/reading/call.py:48` the reply's schema holds verdict, kind, reasons, the number of the sign's exchange and one sentence, with the closed lists as enums
5. `src/homespeaker/reading/call.py:130` a word on no list, an exchange not given and a sign not after its answer drop the finding; `interrupted` must name its own, interrupted answer
6. `src/homespeaker/marked/store.py:72` a spoken answer is kept only through `keep_finding`, with no chat; `add_finding` changes only `finding`; `_write` leaves the key out when there is none, and `finding` defaults to none when an older file is read
7. `src/homespeaker/marked/store.py:229` both passes delete an unmarked answer 30 days after the reading (and 24 hours after a take-back), hourly; `cli.py` has `findings`, `show`, `delete` and `delete --all`, and `marked` still asks for a verdict
8. `src/homespeaker/reading/held.py:230` the call runs in a daemon thread with a 60 second limit, one reading at a time; `close` cancels those without a reply; a failure logs the error's type only and nothing tries it again
9. `src/homespeaker/reading/held.py:276` a call with a reply is journalled with `reading=True` and its tokens before the reply is parsed; `telegram/watch.py` leaves it out of the question count
10. `src/homespeaker/reading/held.py:228` the one warning holds the error's type; the listing of findings holds no words, and the reading code sends nothing to an issue, a message or a trace
11. `src/homespeaker/reading/held.py:201` with 0 days nothing is held; `marked/store.py` `tidied` and `findings_tidied` delete unmarked findings at a start of the bot and of the gateway
12. `evals/conversation-readings.yaml:9` 40 cases with the five named sorts; `reading/evaluation.py` lists wrong and missed `bad` apart, and only `homespeaker reading-eval` imports it
13. `docs/setup-guide.md:235` the guide says the whole conversation goes to Claude, guests included, what is kept, for 30 days, and names `SPEAKER_CASE_DAYS=0`
