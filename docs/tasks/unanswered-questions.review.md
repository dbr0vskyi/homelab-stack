# Review: unanswered-questions

## Findings

1. `src/homespeaker/telegram/watch.py:187` not blocking: when the first check from 9:00 finds no new case, the day is marked as done, so a case kept at 9:05 is told only the next morning although no message went out that day; ALR-B5 and ISS-B1 do not mention 9:00 or a single look per day, so the specs and the code should be made to say the same
2. `src/homespeaker/telegram/bot.py:257` not blocking: a message about cases over 4096 characters goes out in parts, and when a later part fails nothing is saved, so the earlier parts are sent again at each 30-second check until all parts get through
3. `src/homespeaker/unanswered/issues.py:160` not blocking: an issue is found by its exact title only, so if the owner retitles an open one (for example to describe the work), the next run opens a second issue for the same ability, and a retitled closed one is not reopened
4. `src/homespeaker/telegram/bot.py:81` not blocking: the `approved` filter also passes service messages of the private chat (a pinned message, for one), and each is now kept as a `not text` case of `reading voice messages or photos`, told to the owner and given an issue, although nobody asked anything
5. `docs/setup-guide.md:155` not blocking: the commands to read and delete cases all go through the `telegram` service, so an installation that runs only the gateway, which also keeps cases, has no command here that works for it
6. `tests/test_unanswered_gateway.py:133` not blocking: the deadline case leaves about 0.2 seconds for the recording to reach the agent; on a loaded machine the deadline can pass before the question is set, and the expected question and answer are then missing
7. `src/homespeaker/unanswered/instructions.md:47` not blocking: `a tram stop the assistant did not find` does not say that answering for another, misheard stop counts as this ability, which the `misheard stop` check cases expect

## Examined


1. `src/homespeaker/unanswered/notes.py:236` the rules for a failed, out-of-time, undelivered and unfinished question, none of which calls the model; `refuse` in `bot.py` keeps only the kind of a message that is not text; proved in `tests/test_unanswered_notes.py:229` and `tests/test_unanswered_telegram.py:122`
2. `src/homespeaker/unanswered/notes.py:117` checks run in tasks of their own, one at a time, with the call in a daemon thread and one warning naming only the error type; proved in `tests/test_unanswered_notes.py:386` and `tests/test_unanswered_gateway.py:233`
3. `src/homespeaker/unanswered/notes.py:215` an answered verdict keeps nothing, and the other keeps way in, question, answer, cause, ability and explanation, the store adding the time; proved in `tests/test_unanswered_notes.py:359`
4. `src/homespeaker/unanswered/notes.py:61` a pending question only writes its `pending` line, and `note_late` notes the late result without a second line; no program of the change hands a question on yet; proved in `tests/test_unanswered_notes.py:507`
5. `src/homespeaker/unanswered/store.py:111` tidying by age, or of everything at 0 days, files made by `mkstemp` for their user only, and the 0-day guards in `notes.py` and `watch.py`; proved in `tests/test_unanswered_store.py:71` and `tests/test_unanswered_store.py:147`
6. `src/homespeaker/unanswered/store.py:61` every text of a case is masked, the journal entry of a check holds only tokens and the warnings name types only; proved in `tests/test_unanswered_telegram.py:223`
7. `src/homespeaker/unanswered/notes.py:228` the one line holds yes, no, unchecked or pending, the cause and tool names; `cli.py` lists, shows and deletes; proved in `tests/test_unanswered_notes.py:531` and `tests/test_unanswered_store.py:180`
8. `src/homespeaker/unanswered/issues.py:112` one issue for each ability but `other`, reopening for a later case, three within 7 days for failures, and one run a day in `watch.py`; proved in `tests/test_unanswered_issues.py:160` and `tests/test_unanswered_issues.py:227`
9. `src/homespeaker/unanswered/issues.py:133` title and body are built from the ability, cause, stage and kind only, unlisted stages and kinds becoming `other`; proved in `tests/test_unanswered_issues.py:356`
10. `docker-compose.yml:325` the token is a secret of `telegram` only, as TGB-B16 and `tests/test_gateway_compose.py` list it; a run that cannot reach GitHub waits for the next day; proved in `tests/test_unanswered_issues.py:285` and `tests/test_unanswered_issues.py:410`
11. `src/homespeaker/telegram/watch.py:178` one message a day, only with new cases, with counts, links and the explanations of `other`; proved by the tests of the message about cases in `tests/test_telegram_watch.py` (see findings 1 and 2)
12. `src/homespeaker/telegram/watch.py:209` the summary leaves out entries marked `check`, while `cost` counts every entry; `notes.py` journals the call with `check=True`; proved in `tests/test_telegram_watch.py` and `tests/test_journal.py`
13. `evals/case-checks.yaml:6` the check cases, 33 by my count, of all six kinds with misheard stop names; `homespeaker case-eval` reports misses, wrongly found, wrong abilities and no verdict; proved in `tests/test_unanswered_eval.py:27` and `tests/test_unanswered_eval.py:130`
14. `docs/setup-guide.md:148` says what is kept, guests' words included, where, for how long, how to delete and turn off, and how to make the fine-grained token for this repository's issues; proved in `tests/test_unanswered_store.py:306` and `tests/test_unanswered_issues.py:439`
