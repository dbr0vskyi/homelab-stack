# Review: conversation-feedback

## Findings

1. `evals/conversation-readings.yaml:369` not blocking: the case `interrupted-last-answer` expects `bad` for a cut-off last answer, but `src/homespeaker/reading/instructions.md:40` makes `interrupted` a sign only when what the person did next shows that they did not want the answer, and nothing follows here, so `reading-eval` can report a missed `bad` for a model that follows the prompt
2. `src/homespeaker/marked/store.py:245` not blocking: the gateway's pass looks at `*.json` only, so the `*.tmp` file that a killed write of a spoken finding leaves, words included, is removed by nothing in a home without the bot until someone runs `homespeaker marked delete --all` (`src/homespeaker/marked/store.py:202`)

## Examined


1. `src/homespeaker/reading/held.py:117` a conversation ends once its quiet time has passed; the times are 5 minutes (`src/homespeaker/gateway/service.py:74`) and 30 minutes (`src/homespeaker/telegram/bot.py:64`); tests at `tests/test_conversation_reading.py:330` and `tests/test_telegram_bot.py:1236`
2. `src/homespeaker/reading/held.py:120` fewer than two exchanges are not read; a background task's answer is kept out of a chat's conversation at `src/homespeaker/telegram/bot.py:386`; tests at `tests/test_conversation_reading.py:380` and `tests/test_telegram_bot.py:1494`
3. `src/homespeaker/reading/held.py:152` the latest 20 exchanges are taken in the order asked, and `src/homespeaker/reading/call.py:72` numbers them with spoken and interrupted; test at `tests/test_conversation_reading.py:398`
4. `src/homespeaker/reading/call.py:93` the reply is turned into verdict, kind, reasons and sentence by answer number, and `src/homespeaker/reading/call.py:55` holds the sign's number; test at `tests/test_conversation_reading.py:89`
5. `src/homespeaker/reading/call.py:130` words off the lists and exchanges that were not given are dropped, a sign must come after its answer, and `interrupted` names its own interrupted answer; test at `tests/test_conversation_reading.py:189`
6. `src/homespeaker/marked/store.py:86` a finding is written into a kept answer without touching its mark, and `src/homespeaker/marked/store.py:72` keeps a spoken answer with no chat; tests at `tests/test_answer_findings.py:119` and `tests/test_gateway_reading.py:254`
7. `src/homespeaker/marked/store.py:265` an unmarked finding is due after 30 days; the bot's pass starts at `src/homespeaker/telegram/bot.py:529` and the gateway's at `src/homespeaker/gateway/service.py:390`; the command is at `src/homespeaker/cli.py:765`; tests at `tests/test_answer_findings.py:244` and `tests/test_gateway_reading.py:403`
8. `src/homespeaker/reading/held.py:158` a reading runs in a task of its own and `src/homespeaker/reading/held.py:170` logs one warning with the error's type only; tests at `tests/test_conversation_reading.py:451` and `tests/test_conversation_reading.py:510`
9. `src/homespeaker/reading/held.py:218` the call's journal entry is marked as a reading's; test at `tests/test_conversation_reading.py:550`
10. `src/homespeaker/reading/held.py:170` the warning holds no words, and `src/homespeaker/telegram/watch.py:239` leaves readings out of the daily summary; tests at `tests/test_conversation_reading.py:583` and `tests/test_telegram_bot.py:1278`
11. `src/homespeaker/reading/held.py:143` no exchange is held with 0 days; the bot deletes unmarked findings at its start at `src/homespeaker/marked/store.py:411` (run from `src/homespeaker/telegram/bot.py:529`), and the gateway at `src/homespeaker/marked/store.py:417` (run from `src/homespeaker/gateway/service.py:390`); tests at `tests/test_answer_buttons.py:1205` and `tests/test_gateway_reading.py:418`
12. `evals/conversation-readings.yaml:6` the list of made-up cases starts here and the file holds 40; `src/homespeaker/reading/evaluation.py:142` reports wrong and missed `bad` apart, and `src/homespeaker/cli.py:484` is the command a person starts; tests at `tests/test_conversation_reading_evaluation.py:37` and `tests/test_conversation_reading_evaluation.py:161`
13. `docs/setup-guide.md:235` the section on reading finished conversations; what is kept is at `docs/setup-guide.md:239`, how long at `docs/setup-guide.md:240` and how to turn it off at `docs/setup-guide.md:252`; test at `tests/test_conversation_reading.py:665`

## Earlier review

1. `evals/conversation-readings.yaml:382` not blocking: the case `interrupted-last-answer` expects `bad` for a cut-off answer with nothing after it, but the prompt asks for an `interrupted` sign only when "what they did next shows that they did not want it" (`src/homespeaker/reading/instructions.md:40`) and says an answer the person did not come back to gets no finding (line 25). A model that follows the prompt gives no finding, so `reading-eval` counts a miss, and a cut-off last answer at the speaker is not recorded; whether the model does so was not run here.
