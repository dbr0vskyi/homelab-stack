# Triage: fair-answer-check

## Task

`docs/tasks/fair-answer-check.task.md`: the check of an answer is to see what the answer rests on (the smart agent's tool calls and the chat's previous exchange), so that well answered questions are no longer kept as cases.

## Acceptance criteria

1. A reply of the smart agent carries, in a field `tool_calls` that is empty by default, the name, arguments and result of each tool its run used, those of the researcher included. Arguments and results are cut to a fixed length, and the whole reply stays within the client's limit for a line. Reading and writing a reply without them still works, so that a program and the service may be updated one after the other.
2. For a text message, the reply also carries the previous exchange of the same chat as the smart agent remembers it, late answers included, each text cut to a fixed length, and never one of another chat. The Telegram bot passes both to the check and keeps no history of its own. The voice gateway passes on the tool calls of a question it handed to the smart agent. Late results that the smart agent notes itself get the previous exchange too.
3. When a program does not know which tools were used, the check is told so, in a way that differs from "no tool was used", and the log line says `unknown` instead of `none`.
4. The check's instructions say that the assistant can also know things by itself and from the chat, that a missing tool result is no reason to doubt an answer, and that a question is not answered only if the answer itself shows it, or a tool result contradicts it.
5. `evals/case-checks.yaml` has at least 10 more made-up cases of answers by the smart agent: from a web search with and without its tool results, from the chat's memory, long answers with links, and reminders that were set, with refusals and half answers of the same kinds among them. No existing expected verdict changes.
6. The operator measures the set with the real model, 3 times: no answered question is wrongly found, and no refusal is missed.
7. No tool result, question or answer reaches the journal or a log line above DEBUG, and nothing the person gets changes or waits.

The task also says: tests never touch the network; tests, examples and documents use made-up questions only.

## Intent

- Goal: a question that was answered well is not kept as a case, so that cases can be trusted and no public issue asks for an ability the home already has
- In scope: the smart agent's reply carrying its tool calls and, for a text message, the previous exchange; the bot, the voice gateway and the brain's own noting of late results giving these to the check; telling the check and the log line when the tools are not known; the check's instructions; more made-up check cases
- Out of scope: showing tool calls or the previous exchange to the person; a chat history kept by the bot, or the bot giving the brain earlier messages; the previous exchange in a voice reply (the gateway has its own conversation); cleaning up cases or issues already made wrongly; new causes or abilities; tool results surviving a restart of the brain
- Assumptions:
  - A1: an exchange is a question and the answer to it as the chat's memory holds them, so one remembered as unfinished counts, and the time the brain puts before a remembered question is no part of its text. If wrong: the rule for which exchange a reply carries is rewritten
  - A2: a reply that the client makes itself because the brain cannot be reached, and a `pending` reply, leave the tools unknown; the reply of a failed run that the brain made carries the tools it used. If wrong: log lines of pending and failed questions say `unknown` where `none` is meant, or the reverse
  - A3: for a handed-over spoken question the gateway keeps the `ask_smart_agent` result (the brain's whole reply) and adds the brain's tool calls beside it. If wrong: CASE-B7 is rewritten to replace one with the other
  - A4: the log line names every tool the program knows of, the smart agent's included, since criterion 3 has it say `unknown` or `none` about them. If wrong: CASE-B22 and CASE-AC19 keep naming only the text agent's tools
  - A5: a new check case "without its tool results" means the check is told the tools are unknown, not that none was used. If wrong: the case file needs no way to say so, or a third state
  - A6: criterion 4 reads "the answer itself shows it" as the answer read against the question, so half answers and misheard questions stay not answered. If wrong: the instructions weaken CASE-B8 and existing expected verdicts fail
  - A7: criterion 6 is the operator's measurement after the code is delivered; no test proves it. If wrong: the run cannot finish without a Claude API key

## Existing documents

- `docs/specs/question-cases.spec.md`: what a check is given (CASE-B7), how it judges (CASE-B8), the log line (CASE-B22), words out of the log (CASE-B24), late results and background tasks (CASE-B20, B28, B29, B35), no waiting (CASE-B14, B31). CASE-B7 says a question of the bot is checked without tool calls or earlier exchange
- `docs/specs/case-check-evaluation.spec.md`: the made-up check cases (CEV-B1, B2), how the command checks each (CEV-B3) and what it reports (CEV-B4)
- `docs/specs/brain-client.spec.md`: a message and its reply over the socket (BASK-B1, B3, B8, B9); says nothing about tool calls, a previous exchange or the size of a reply
- `docs/specs/brain-records.spec.md`: what a reply holds of a run's model calls (BREC-B1, B2); tool calls only in the trace
- `docs/specs/brain.spec.md`: the chat's memory and its shortening (BRAIN-B3, B4, B5, B15, B19)
- `docs/specs/brain-tasks.spec.md`: a task gets nothing of its chat (BTASK-B7); what is sent about a task is remembered (BTASK-B17)
- `docs/specs/telegram-bot.spec.md`: only the words of a reply reach the chat (TGB-B25); the bot keeps no memory of a chat (TGB-B26); its only Claude request is the check (TGB-B43)
- `docs/specs/voice-hand-over.spec.md`: the brain is asked and its spoken words are spoken (HAND-B7, B13)
- `docs/specs/question-journal.spec.md`: a journal entry holds no words (JRN-B1)
- `evals/README.md`: the format of a check case

## Uncertainties

- U1 life cycle: `tool_calls` is empty by default, so while the program is newer than the service, how is a reply without the field told from a run that used no tool? Shapes what criterion 3 calls unknown during an update. Route: owner
- U2 scope: do the results of background tasks, which the brain notes itself and which get nothing of the chat (BTASK-B7), also get a previous exchange? Shapes what CASE-B29 gives its check and what is kept for a task. Route: owner
- U3 limits: to what length are arguments, results and the texts of the previous exchange cut? Detail, the number. Route: plan
- U4 failures: what happens to a reply with so many tool calls that it passes the line limit even when each is cut? Detail, how criterion 1's bound is held. Route: plan
- U5 data: are the previous exchange's texts and the arguments masked for keys as case texts and recorded results are? Detail, the recorder already masks tool calls. Route: plan
- U6 scope: does criterion 6's "no refusal is missed" count half answers and misheard questions, and do wrong abilities matter? Detail, only how the measurement is read; the command reports all of them. Route: plan

## Gaps

- G1 spec update: a reply of the brain carries the tool calls of its run, researcher's included, each cut to a length. `docs/specs/brain-records.spec.md` owns what a reply holds of a run and states model calls only (BREC-B1). Searched `docs/specs/` for "tool_calls": nothing. Findable
- G2 spec gap: the size of a reply stays within the client's limit for a line. Owner `docs/specs/brain-client.spec.md`. Searched `docs/specs/` for "limit for a line", "LINE_BYTES", "MiB": nothing. Findable
- G3 spec gap: a reply without the new fields is still read, so program and service are updated one at a time. Owner `docs/specs/brain-client.spec.md` (BASK-B1 says nothing of it). Findable
- G4 spec gap: the reply to a text message carries the chat's previous exchange from its memory, cut, or none where the memory ends in a summary, a reminder or a result without a question, and never another chat's. Owner `docs/specs/brain.spec.md`. Searched `docs/specs/` for "previous exchange": nothing. Findable
- G5 existing behaviour: what the chat's memory holds before a run (time before each question, tool messages, summaries, unfinished notes, sent results without a question) and how an exchange is told in it. Owner `docs/specs/brain.spec.md`; code in `src/homespeaker/brain/assistant.py`. Findable
- G6 existing behaviour: a run's tool calls include calls without a result, refused calls, searches and page reads as titles and addresses only, and keys are masked; stated for traces (BREC-B16), not for what a check gets. Owner `docs/specs/brain-records.spec.md`; code in `src/homespeaker/brain/recorder.py`. Findable
- G7 spec update: what a check is given: the bot's question with the reply's tool calls and previous exchange, the gateway's handed-over question with the brain's tool calls, a late result of a message with its previous exchange. `docs/specs/question-cases.spec.md` states otherwise (CASE-B7, CASE-AC7, CASE-B28). Findable
- G8 spec update: tools not known differs from no tool used, in the check's call and in the log line (`unknown`), also for a task checked after a restart (CASE-B35). `docs/specs/question-cases.spec.md` (CASE-B22, CASE-B35) knows no such state. Findable
- G9 spec update: what the check is told about the assistant's own knowledge, the chat, a missing tool result and contradiction. `docs/specs/question-cases.spec.md` states what counts as answered (CASE-B8) and none of this. Findable
- G10 spec update: tool results stay out of the log above DEBUG. `docs/specs/question-cases.spec.md` names question, answer and explanation only (CASE-B24). Findable
- G11 spec update: the check cases hold smart agent answers of the named kinds, and a case can say its tools are unknown. `docs/specs/case-check-evaluation.spec.md` (CEV-B2, CEV-B3). Findable
- G12 spec update: the journal holds no tool result, question or answer. `docs/specs/question-journal.spec.md` states it. Covered by JRN-B1 and JRN-AC1
- G13 spec update: the bot keeps no history of its own and gives the brain nothing earlier. `docs/specs/telegram-bot.spec.md` states it. Covered by TGB-B26 and TGB-AC25
- G14 spec update: the check of a late result delays nothing sent to the person. `docs/specs/question-cases.spec.md` states it. Covered by CASE-B31 and CASE-AC27

## Owner decisions

- U1: While the Telegram bot or the gateway is newer than the brain, a reply names no tools at all. What should the program take that to mean?
  - Options: a) the tools are unknown, and a current brain says explicitly when its run used none; b) no tool was used, so this short window is judged as `none`
  - Default: a
  - If wrong: the reply needs one more way to say "none" that nobody needed
- U2: Should the check of a background task's result also get the chat's previous exchange?
  - Options: a) no, a task gets none, as it gets nothing of its chat; b) yes, the exchange before the message that started the task
  - Default: a
  - If wrong: a task's answer is judged without the chat, and the exchange has to be kept with the task's note later

## Route

- Deliver: code
- Route: discovery
