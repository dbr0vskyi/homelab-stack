# Review: keep-feature-requests

## Findings

1. `src/homespeaker/telegram/bot.py:284` blocking: a wrong result against criterion 4. At `SPEAKER_LOG_LEVEL=DEBUG` a request's words still reach a log line when the owner replies to, or pins, the day's message that lists it. `withheld` covers only the sending. The incoming update then holds the sent message (`reply_to_message` or `pinned_message`), and the Telegram library logs it outside that block: `telegram.ext.ExtBot` writes the return value of `getUpdates` (`telegram/_bot.py:749`), and `telegram.ext.Application` writes `Processing update %s` (`telegram/ext/_application.py:1219`). The research note of this change lists the lines about arriving updates as not read, and no test feeds back an update that quotes the alert.
2. `src/homespeaker/unanswered/requests.py:69` not blocking: a process killed during `write_whole` leaves a `.tmp` file in `feature-requests/` with the words of the request. It is never listed, and nothing removes it except `requests delete --all`; `delete <id>` cannot name it, and `CaseStore.tidy` cleans such files only in the cases' folder.
3. `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md:53` not blocking: the line references of F6 (`logs.py` 151-167, `bot.py` 276-280) no longer point at the named code after this change.

## Examined


1. `src/homespeaker/unanswered/requests.py:133` title and text are masked, then cut to 100 and 1000; the record holds the ability, way in and time, and `write_whole` (`store.py:149`) writes it through a `mkstemp` file and a rename; tests of the cut, the 0600 mode and a cut write are in `tests/test_unanswered_requests.py`
2. `src/homespeaker/unanswered/requests.py:138` `known` is decided from the kept requests of the same ability other than `other`, before the new one is added; `OSError` and `ValueError` become `failed` with a warning that names the type only; tests cover a full disk and a file in place of the data folder
3. `src/homespeaker/unanswered/issues.py:163` each ability of cases, requests or both is handled once, `other` is left out, and a later request reopens a closed issue; `watch.py:185` makes the run with 0 kept days when a request is kept; `tests/test_unanswered_issues.py:216` shows one issue for a case and a request
4. `src/homespeaker/unanswered/issues.py:157` only the ability and the time of a request go towards GitHub; keeping, listing and the watch log no words, and the send is withheld for three library loggers (`bot.py:284`); the incoming update path is finding 1
5. `src/homespeaker/telegram/watch.py:204` the message is sent for new cases or new requests, the told ids and the day are saved after the send, and `day_message` lists requests after the questions with title and text; `tests/test_telegram_watch.py:581` shows each listed once from 9:00
6. `src/homespeaker/cli.py:373` `unanswered requests` lists, deletes one or all; the requests have their own folder, which the tidying and deleting of cases do not touch; the setup guide's part on feature requests says they stay until deleted, and `tests/test_unanswered_requests.py:307` shows they outlive the cases
7. `evals/case-checks.yaml:536` four made-up cases are added, two offers expected not answered and two noted replies after agreement expected answered; the diff of the file only adds lines, so no earlier verdict changes; the measurement with the real model is the operator's and was not examined
