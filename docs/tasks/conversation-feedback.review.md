# Review: conversation-feedback

## Findings

1. `evals/conversation-readings.yaml:369` not blocking: the case `interrupted-last-answer` expects `bad` for an interrupted answer that no exchange follows, while `src/homespeaker/reading/instructions.md` (lines 40-41) gives an `interrupted` sign only where "what they did next shows that they did not want it" and calls silence no sign. A model that follows the instructions gives no finding here, so `reading-eval` reports a missed `bad` and fails. The specs (READ-B18) do not ask for a later exchange, so the case and the instructions should be made to agree.
2. `CHANGELOG.md:8` not blocking: the Unreleased section does not say that finished conversations are now sent to Claude once more and that findings are kept, nor name the new commands `homespeaker findings` and `homespeaker reading-eval`.

## Examined


1. `src/homespeaker/reading/held.py:113` a conversation ends once its quiet time has passed and a later turn or exchange begins a new one; the speaker's quiet time is 300 s (`src/homespeaker/gateway/service.py:74`) and a chat's is 30 minutes (`src/homespeaker/telegram/bot.py:64`)
2. `src/homespeaker/reading/held.py:120` only a conversation of two or more exchanges is read; from the outbox only a late written answer with details and without the task lead joins (`src/homespeaker/telegram/bot.py:384`)
3. `src/homespeaker/reading/held.py:152` the exchanges are sorted by the time asked and cut to the latest 20; `src/homespeaker/reading/call.py:72` numbers them and marks each as spoken and interrupted
4. `src/homespeaker/reading/call.py:48` the reply schema holds answer, verdict, kind, reasons and sign for each finding and one sentence on the conversation
5. `src/homespeaker/reading/call.py:130` drops a word on no list, an exchange that was not given and a sign not after its answer; `interrupted` must name its own interrupted exchange
6. `src/homespeaker/marked/store.py:72` a spoken answer is kept only with a finding and with no chat, a finding is written beside an unchanged mark (line 86), and `finding` and `chat` default to none for older files (`src/homespeaker/marked/answers.py:100`)
7. `src/homespeaker/marked/store.py:265` an unmarked finding is due after 30 days from the reading in the bot's pass and the gateway's; `src/homespeaker/cli.py:765` lists, shows and deletes findings and the listing holds no words (`src/homespeaker/marked/text.py:39`)
8. `src/homespeaker/reading/held.py:127` a stop cancels readings that wait for a reply, the call runs in a daemon thread with a time limit (line 200), and a failure logs one warning with the error's type (line 170); there is no retry
9. `src/homespeaker/reading/held.py:207` one journal entry marked `reading` with input and output tokens is added when the call gets a reply
10. `src/homespeaker/reading/held.py:170` the only log line of a reading holds the error's type; the daily summary leaves reading entries out (`src/homespeaker/telegram/watch.py:239`)
11. `src/homespeaker/reading/held.py:143` with 0 days no exchange is held; `src/homespeaker/marked/store.py:409` and line 420 delete unmarked findings at a start of the bot and of the gateway
12. `evals/conversation-readings.yaml:6` 40 made-up conversations with the five required sorts; `src/homespeaker/reading/evaluation.py:142` reports wrong and missed `bad` apart, and only the `reading-eval` command runs it
13. `docs/setup-guide.md:237` says that the whole conversation is sent to Claude once more, guests included, what is kept and for how long, and how to turn it off

## Earlier review

1. `evals/conversation-readings.yaml:369` not blocking: the case `interrupted-last-answer` expects `bad` for a cut-off last answer, but `src/homespeaker/reading/instructions.md:40` makes `interrupted` a sign only when what the person did next shows that they did not want the answer, and nothing follows here, so `reading-eval` can report a missed `bad` for a model that follows the prompt
2. `src/homespeaker/marked/store.py:245` not blocking: the gateway's pass looks at `*.json` only, so the `*.tmp` file that a killed write of a spoken finding leaves, words included, is removed by nothing in a home without the bot until someone runs `homespeaker marked delete --all` (`src/homespeaker/marked/store.py:202`)
