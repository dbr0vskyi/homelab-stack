# Case check

## Purpose

The case check is the one model call that judges whether an answered question got what was asked (`question-cases.spec.md`). This spec says what the call gives the model about the answer and what the model is told to judge it by.

## Depends on

- `question-cases.spec.md`: which questions are checked and what a verdict leads to
- `text-agent.spec.md`: the tool calls of a turn
- `conversation-memory.spec.md`: what an exchange holds
- `voice-turn.spec.md`: the exchanges that the agent is given with a spoken question
- `voice-hand-over.spec.md`: a handed-over question and a brain that cannot be reached
- `brain-records.spec.md`: the tool calls that a reply of the brain holds and whether it holds every one
- `brain.spec.md`: the previous exchange that a reply of the brain holds
- `brain-limits.spec.md`: an answer at a limit
- `brain-tasks.spec.md`: a background task
- Outside: the Claude API, which answers the call

## Does not own

- When a question is checked, what becomes of its verdict and a check that fails or is stopped: `question-cases.spec.md`
- Which causes and missing abilities a case names: `question-cases.spec.md`
- Measuring the check on made-up questions: `case-check-evaluation.spec.md`
- What a reply holds of a run's tool calls: `brain-records.spec.md`
- Which exchange of a chat a reply holds: `brain.spec.md`

## Behaviours

### CASE-B7 The check is given what the answer rests on

WHEN a program checks a question THE program SHALL give the model the question, the answer, the name and result of each tool call made for the answer that it knows of and, where it has one, the exchange just before the question.

- GIVEN a turn that ran the tram departures tool WHEN it is checked (CASE-B6) THEN the call holds that tool's name and what it gave back (AGT-B14)
- GIVEN a spoken question asked a minute after another that was answered WHEN it is checked THEN the call holds that earlier question and its answer (CONV-B1, TURN-B30)
- GIVEN a question that ran no tool and has none before it WHEN it is checked THEN the call holds no tool call and no earlier question or answer

### CHK-B1 A question of the bot is checked with what its reply holds

WHEN the bot checks a question THE bot SHALL give the model the tool calls (BREC-B33) and the previous exchange (BRAIN-B35) that the brain's reply holds.

- GIVEN a chat whose last question was answered WHEN the next one, answered after a web search, is checked THEN the call holds that earlier question and answer and the search's name and result
- GIVEN a bot that was just started and a chat with an answered question WHEN the next question is checked THEN the call holds that exchange, which the reply brought
- GIVEN a chat whose memory ends with a reminder that was sent WHEN its next question is checked THEN the call holds no earlier question or answer

### CHK-B2 A handed-over question is checked with both agents' tool calls

WHEN the gateway checks a handed-over question THE gateway SHALL give the model the tool calls that the brain's reply holds as well as those of the text agent's turn.

- GIVEN a handed-over question that the brain answered after a web search WHEN it is checked THEN the call holds the words that were spoken as the answer, the brain's whole reply as the result of `ask_smart_agent` and the search's name and result
- GIVEN a brain that cannot be reached, so that the text agent answers (HAND-B15) WHEN the question is checked THEN the call holds the tool calls of the text agent's turns and none of the brain's

### CHK-B3 A late result of a message is checked with the exchange before it

WHEN the brain checks the late result of a message THE brain SHALL give the model the exchange that came before the message's question.

- GIVEN a follow-up in a chat that is answered after `pending` WHEN it is checked THEN the call holds the previous exchange of that chat (BRAIN-B35)
- GIVEN a spoken question with two earlier exchanges that is answered after `pending` WHEN it is checked THEN the call holds the later of the two
- GIVEN a chat's first message, answered after `pending` WHEN it is checked THEN the call holds no earlier question or answer

### CHK-B4 A background task is checked without its chat

WHEN the brain checks the result of a background task THE brain SHALL give the model no earlier question or answer.

- GIVEN a task started after two answered messages of a chat (BTASK-B1) WHEN its result is checked THEN the call holds its request and its answer and no earlier question or answer

### CHK-B5 A check is told when tool calls are not known

WHEN a program checks a question and cannot tell that it knows every tool call made for the answer THE program SHALL tell the model that not all are known, in a way that differs from saying that no tool was used.

- GIVEN a question of the bot whose reply does not say that it holds every tool call (BREC-B37), and holds none, WHEN it is checked THEN the call says that the tool calls are not known and not that none was used
- GIVEN a handed-over question whose reply from the brain does not say so WHEN it is checked THEN the call holds the brain's reply as the result of `ask_smart_agent` and says that there may be further calls
- GIVEN a question whose reply says that it holds every tool call, and holds none, WHEN it is checked THEN the call says that no tool was used

### CASE-B35 A check after a restart knows no tool call

WHEN the brain checks a background task whose run ended before the service last started THE brain SHALL give the model the question and the answer, with the tool calls as not known.

- GIVEN a task that ran a tool and a service killed after its run ended, before its check, WHEN the task is checked at the next start THEN the call holds no tool result and says that the tool calls are not known

### CASE-B8 The model is told what counts as answered

WHEN a program checks a question THE program SHALL instruct the model that "no" and "there are none" answer a question, and that it is not answered only when a tool result contradicts the answer, or the answer gives only a part of what was asked, says that the agent could not help or finish, shows that it lacked a tool or data, or answers another question than the one asked.

- GIVEN a checked question WHEN the call is made THEN its instructions say that a "no" and a "there are none" are answers
- GIVEN a checked question WHEN the call is made THEN its instructions name half answers, refusals, a missing tool or data, a misunderstood question and a tool result that contradicts the answer as the only things that leave a question unanswered

### CHK-B6 An answer needs no tool result

WHEN a program checks a question THE program SHALL instruct the model that the assistant can also know things by itself and from the chat, so a missing tool result is no reason to doubt an answer.

- GIVEN a checked question WHEN the call is made THEN its instructions say that the assistant knows things by itself and from the chat
- GIVEN an answer about what was said earlier in a chat, with no tool result, WHEN it is checked THEN the instructions say that the missing result is no reason to doubt it

### CASE-B30 A check is told of a limit

WHEN a program checks a late result whose answer came at a limit (BLIM-B25) THE program SHALL tell the model that a limit was reached.

- GIVEN a late answer that a closing request gave WHEN it is checked THEN the call says that a limit was reached
- GIVEN a late answer given before any limit WHEN it is checked THEN the call does not say that a limit was reached
- GIVEN a task answered at a limit and a service killed before its check WHEN it is checked after the next start THEN the call says that a limit was reached

### CASE-B36 Another stop or line names its tram ability

WHEN a program checks a question THE program SHALL instruct the model to name `trams: stop not found` for an answer about another stop than the person probably meant, and `trams: line not served` for one about another line.

- GIVEN a checked question WHEN the call is made THEN its instructions name the ability for a wrong stop and the one for a wrong line

### CASE-B37 A bus or an unknown line is a line not served

WHEN a program checks a question THE program SHALL instruct the model to name `trams: line not served`, not `other`, for a question about a bus or another line that the assistant's tram data does not hold.

- GIVEN a checked question WHEN the call is made THEN its instructions say that a question about a bus misses `trams: line not served`

## Acceptance criteria

- CASE-AC7 (CASE-B7): The call of a check holds the question, the answer, the name and result of each known tool call and, where there is one, the exchange before the question
- CHK-AC1 (CHK-B1): The check of a question of the bot holds the tool names, results and previous exchange of the brain's reply, and no earlier question or answer where the reply holds none
- CHK-AC2 (CHK-B2): The check of a handed-over question holds the brain's whole reply as the result of `ask_smart_agent` and the brain's tool calls
- CHK-AC3 (CHK-B3): The check of a late result of a message holds the exchange before its question, that of its chat or the latest given with a spoken one
- CHK-AC4 (CHK-B4): The check of a background task's result holds no earlier question or answer of its chat
- CHK-AC5 (CHK-B5): A check of a question whose tool calls are not all known says so, and one of a question known to have used none says that none was used
- CASE-AC31 (CASE-B35): A task checked after a restart is checked with its question and answer, no tool result and its tool calls as not known
- CASE-AC8 (CASE-B8): The instructions of a check say that "no" and "there are none" are answers and name what alone leaves a question unanswered, a tool result that contradicts the answer included
- CHK-AC6 (CHK-B6): The instructions of a check say that the assistant knows things by itself and from the chat and that a missing tool result is no reason to doubt an answer
- CASE-AC26 (CASE-B30): The check of a late answer given at a limit is told of the limit, also after a crash, and that of one given before any limit is not
- CASE-AC32 (CASE-B36, CASE-B37): The instructions of a check name the tram ability for a wrong stop, a wrong line, a bus and an unknown line
