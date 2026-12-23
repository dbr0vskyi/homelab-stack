# Review: keep-feature-requests

## Findings

1. `src/homespeaker/unanswered/instructions.md:35` not blocking: only the "could not help" bullet defers to "Feature requests". The bullet "lacked a tool or data" still matches a noted reply such as "I noted it. I still can't set timers.", so the model gets two rules that disagree and only the later section settles them
2. `src/homespeaker/telegram/bot.py:63` not blocking: the pattern looks for reply, pin and quote fields only. An alert that the owner forwards back to the bot arrives as ordinary `text`, so at DEBUG the library writes the words of its feature requests, and the bot asks the brain about them
3. `src/homespeaker/telegram/bot.py:63` not blocking: `quote[:=]` also matches a person's or the model's own words, such as "Here is a quote: ...", so library lines about a message that quotes nothing are dropped, against CFG-B8
4. `src/homespeaker/unanswered/requests.py:133` not blocking: blankness is tested before the cut. A title that starts with 100 or more spaces passes the test and is kept as spaces only, and the text of what it should do behaves the same way at 1000
5. `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md:53` not blocking: the line ranges cited for `logs.py` (151-167) and `bot.py` (276-280) are those from before this change and now point at other code. "So the library's debug lines are written" no longer holds for the sending of an alert

## Examined


1. `src/homespeaker/unanswered/requests.py:127` the record holds id, time, way in, ability, title and text, keys masked and then cut to 100 and 1000 characters; it is written by `write_whole` (`store.py:149`, `mkstemp` then rename, so owner-only and whole or absent); tests in `tests/test_unanswered_requests.py` cover the fields, the cut, the mode and a cut write
2. `src/homespeaker/unanswered/requests.py:138` `known` is set only for an ability other than `other` that a kept request names; `OSError` and `ValueError` give `failed` with a warning that holds the type only; tests cover a full disk, a file in place of the data folder and refused values
3. `src/homespeaker/unanswered/issues.py:163` cases and requests are joined per ability so that one issue results, `other` is left out, and a closed issue is reopened for a case or request noted after the closing; `watch.py:185` still makes the run with 0 kept days when a request is kept
4. `src/homespeaker/unanswered/issues.py:157` only the ability and time of a request reach the issue code; the send of an alert is withheld from the three library loggers that quote it (`bot.py:306`), and the library's other lines that write updates were checked against the filter at `bot.py:283`; nothing in the change calls `keep`, so no trace path exists in it
5. `src/homespeaker/telegram/watch.py:203` new requests are those whose id is not yet told, the message lists title and text after the questions, is sent with no new case too, and `cases_on` and `told_requests` are saved after the send; tests are in `tests/test_telegram_watch.py`
6. `src/homespeaker/cli.py:373` the command lists, deletes one by a checked id and deletes all; the store has its own folder, which case tidying and `delete --all` do not reach; `docs/setup-guide.md:210` says that requests stay until deleted
7. `evals/case-checks.yaml:536` four made-up cases are appended, two offers expected not answered and two noted replies expected answered, and no existing case is changed; no measurement with the real model was seen or could be run here, as it is the operator's step

## Earlier review

1. `src/homespeaker/telegram/bot.py:284` blocking: a wrong result against criterion 4. At `SPEAKER_LOG_LEVEL=DEBUG` a request's words still reach a log line when the owner replies to, or pins, the day's message that lists it. `withheld` covers only the sending. The incoming update then holds the sent message (`reply_to_message` or `pinned_message`), and the Telegram library logs it outside that block: `telegram.ext.ExtBot` writes the return value of `getUpdates` (`telegram/_bot.py:749`), and `telegram.ext.Application` writes `Processing update %s` (`telegram/ext/_application.py:1219`). The research note of this change lists the lines about arriving updates as not read, and no test feeds back an update that quotes the alert. Visit: built
2. `src/homespeaker/unanswered/requests.py:69` not blocking: a process killed during `write_whole` leaves a `.tmp` file in `feature-requests/` with the words of the request. It is never listed, and nothing removes it except `requests delete --all`; `delete <id>` cannot name it, and `CaseStore.tidy` cleans such files only in the cases' folder.
3. `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md:53` not blocking: the line references of F6 (`logs.py` 151-167, `bot.py` 276-280) no longer point at the named code after this change.
