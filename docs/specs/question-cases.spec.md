# Question cases

## Purpose

The home notes each question that got no useful answer, so that the agent's next abilities are chosen from real needs. Such a question is a case: its turn failed or ran out of time, the agent said that it could not help or could not finish, it lacked a tool or data, it misunderstood, Telegram did not take its answer, or the message was not text. A question here is a spoken turn that asked the agent or failed (JRN-B2), a text that the bot asked the brain (TGB-B24), or a message of an approved account that is not text. Its way in is where it was asked, `speaker` or `Telegram`. It is answered when the whole of its answer has been sent to the device, or Telegram has taken all of it. A check is one model call that judges an answered question, and it has a time limit. To note a question is to keep its case, if it is one. A program that answers a question later hands the result to the function for late results.

## Depends on

- `question-journal.spec.md`: which questions there are, where each was asked and the kind of a failure
- `voice-turn.spec.md`: the failures of a spoken turn, its time limit and the exchanges that the agent is given
- `voice-gateway.spec.md`: a connection lost during a turn
- `voice-hand-over.spec.md`: a handed-over question, its reply and a brain that cannot be reached
- `follow-up-turn.spec.md`: a question that is not noted, as it was not meant for the speaker (FUP-B17)
- `telegram-bot.spec.md`: a failed question of the bot, an answer that Telegram does not take, messages that are not text and the bot's stop
- `text-agent.spec.md`: the answer that says the agent could not finish, the tool calls of a turn and the model
- `conversation-memory.spec.md`: what an earlier exchange holds
- `settings.spec.md`: `SPEAKER_CASE_DAYS`
- Outside: the Claude API, which answers the call of a check

## Does not own

- Where cases are kept and for how long, and reading and deleting them: `case-store.spec.md`
- The GitHub issues made from cases: `ability-issues.spec.md`
- What the owner is told about cases: `owner-alerts.spec.md`
- The journal's entry of a question and of a check: `question-journal.spec.md`
- Measuring the check on made-up questions: `case-check-evaluation.spec.md`

## Behaviours

### CASE-B1 A failed question is a case by rule

WHEN a question fails, or its spoken turn runs out of time (TURN-B12, TGB-B5), with `SPEAKER_CASE_DAYS` (CFG-B14) above 0, THE program SHALL keep it as a case with the stage and kind of the failure (JRN-B1), without a model call.

- GIVEN a spoken question whose model call fails WHEN the turn has ended THEN one case holds the stage `agent`, that kind and no missing ability, and no check is made
- GIVEN a speech-to-text that fails WHEN the turn has ended THEN one case holds that stage
- GIVEN a wake word followed by silence WHEN the turn has ended THEN no case is kept
- GIVEN a handed-over question whose reply names a failure of the brain (HAND-B13), or a question of the bot whose reply names a failure (TGB-B5), WHEN the turn has ended or the bot has its reply THEN one case holds the stage and kind of that failure, and no check is made

### CASE-B2 An unfinished answer is a case by rule

WHEN a question is answered with the sentence that says the agent could not finish (AGT-B13, AGT-B35), with `SPEAKER_CASE_DAYS` above 0, THE program SHALL keep it as a case with the stage `agent` and the kind `unfinished answer`, without a model call.

- GIVEN a model that asks for a tool in every reply WHEN the question has been answered THEN one case holds the stage `agent` and the kind `unfinished answer`, and no check is made
- GIVEN a question of the bot whose run could not finish WHEN the bot has the reply, which names a failure, THEN its case is that of a failed question (CASE-B1) and not one of an unfinished answer

### CASE-B3 An answer that Telegram does not take is a case by rule

WHEN Telegram does not take the brain's answer to a question, or a part of it (TGB-B30), with `SPEAKER_CASE_DAYS` above 0, THE bot SHALL keep the question as a case with the stage `sending the answer` and the kind of Telegram's error, without a model call.

- GIVEN an answer of two messages of which Telegram does not take the second WHEN the bot has tried to send it THEN one case holds that stage and the kind of the error
- GIVEN a question whose reply names a failure and whose text Telegram does not take WHEN the bot has tried THEN one case holds the stage of that failure (CASE-B1), and none the stage `sending the answer`

### CASE-B4 A case by rule keeps what was said

WHEN a program keeps a case by rule for a spoken turn or a text of the bot THE program SHALL keep in it the time, the way in, the cause and, where there are any, the question and the answer.

- GIVEN a spoken question whose model call fails WHEN its case is read THEN it holds the time, `speaker`, `failed` and the transcript, and no answer
- GIVEN a speech-to-text that fails WHEN its case is read THEN it holds no question and no answer

### CASE-B5 A message that is not text is a case

WHEN an approved account sends the bot, in a private chat, a message that is not text (TGB-B6), with `SPEAKER_CASE_DAYS` above 0, THE bot SHALL keep a case with the kind of the message, the cause `not text`, the missing ability `reading voice messages or photos` and nothing of the message's content.

- GIVEN an approved account WHEN it sends a photo with a caption THEN one case says that a photo was sent, holds neither the picture nor the caption, and no model is called
- GIVEN an approved account WHEN it sends `/start` THEN no case is kept
- GIVEN an account that is not approved WHEN it sends a voice message THEN no case is kept (TGB-B3)

### CASE-B6 An answered question is checked once

WHEN a question that is no case by rule has been answered, with `SPEAKER_CASE_DAYS` above 0, THE program SHALL check it with exactly one model call of the model that `SPEAKER_LLM_MODEL` names (AGT-B4).

- GIVEN a spoken question WHEN the whole of its answer has been sent to the device THEN one check of it is made, and none before
- GIVEN a question on Telegram WHEN its answer has arrived in the chat THEN one check of it is made
- GIVEN a question whose model call failed WHEN it has been noted THEN no check is made (CASE-B1)

### CASE-B7 The check is given what the answer rests on

WHEN a program checks a question THE program SHALL give the model the question, the answer, the name and result of each tool call of a text agent's turn on it (AGT-B14) and, for a spoken question, the latest earlier exchange (CONV-B1) that the agent was given with it (TURN-B30).

- GIVEN a spoken question asked a minute after another that was answered WHEN it is checked THEN the call holds that earlier question and its answer
- GIVEN the second question of a chat on Telegram (TGB-B26) WHEN it is checked THEN the call holds no earlier question or answer and no tool call
- GIVEN a turn that ran the tram departures tool WHEN it is checked THEN the call holds that tool's name and what it gave back
- GIVEN a handed-over question that the brain answered WHEN it is checked THEN the call holds the words that were spoken as the answer, and the brain's whole reply as the result of `ask_smart_agent`

### CASE-B8 The model is told what counts as answered

WHEN a program checks a question THE program SHALL instruct the model that "no" and "there are none" answer a question, and that it is not answered when the answer gives only a part of what was asked, says that the agent could not help or finish, shows that it lacked a tool or data, or answers another question than the one asked.

- GIVEN a checked question WHEN the call is made THEN its instructions say that a "no" and a "there are none" are answers
- GIVEN a checked question WHEN the call is made THEN its instructions name half answers, refusals, a missing tool or data and a misunderstood question as not answered

### CASE-B9 An answered question leaves no case

WHEN the check finds a question answered THE program SHALL keep no case of it.

- GIVEN the question `Is there a tram after midnight?` answered `No, there is none.` WHEN its check finds it answered THEN no case of it is kept

### CASE-B10 A question found not answered is a case

WHEN the check finds a question not answered THE program SHALL keep a case with the time, the way in, the question, the answer, the cause, the missing ability and the check's explanation of one sentence.

- GIVEN `Will it rain tomorrow?` answered `I cannot check the weather.` WHEN its check finds it not answered THEN one case holds both texts, the cause `could not help`, the ability `weather` and an explanation

### CASE-B11 The cause is from a closed list

WHEN a question is noted as not answered THE program SHALL name as its cause `failed`, `out of time`, `unfinished`, `not delivered` or `not text` by rule, or `could not help`, `lacked a tool or data` or `misunderstood` as its check found.

- GIVEN a turn that ran out of time (TURN-B12) WHEN it is noted THEN its cause is `out of time`
- GIVEN an answer to another stop than the one asked about WHEN its check finds it not answered THEN its cause is `misunderstood`

### CASE-B12 The missing ability is from a closed list

WHEN the check finds a question not answered THE program SHALL name as its missing ability `weather`, `timers`, `music`, `news`, `calendar`, `shopping list`, `control of devices`, `directions`, `reading voice messages or photos`, `facts from the web`, `memory about people`, `trams: stop not found`, `trams: line not served` or `other`.

- GIVEN a question about the weather that got no answer WHEN its check finds it not answered THEN the ability is `weather`
- GIVEN a question that none of the named abilities would answer WHEN its check finds it not answered THEN the ability is `other`

### CASE-B13 A check that fails changes nothing

WHEN the call of a check fails, brings no verdict within the check's time limit, or names a cause or ability that CASE-B11 and CASE-B12 do not give a check, THE program SHALL keep no case of the question.

- GIVEN a Claude API that cannot be reached WHEN an answered question is checked THEN no case is kept and the answer the person has stands
- GIVEN a check that has brought no verdict when its time limit passes WHEN the limit has passed THEN it has failed and the next check starts
- GIVEN a verdict that names an ability that is on no list WHEN it arrives THEN no case is kept

### CASE-B14 A check delays no answer

WHEN a check is under way or waiting THE program SHALL answer the questions asked meanwhile without waiting for it.

- GIVEN a check that takes 10 seconds WHEN the next spoken question is asked during that time THEN it is answered before the check ends
- GIVEN a chat whose last question is being checked WHEN its account asks another THEN that answer does not wait for the check

### CASE-B15 Checks run one after another

WHEN a question is to be checked while its program is checking another THE program SHALL check it after that one, with a time limit of its own.

- GIVEN three questions answered at the same moment WHEN their checks have run THEN each began after the one before it ended, and all three were made
- GIVEN a first check that takes its whole time limit WHEN the second starts THEN the second has a whole time limit of its own

### CASE-B16 A stop drops the checks

WHEN the gateway or the bot is stopped while a check is under way or waiting THE program SHALL end without waiting for the check's verdict.

- GIVEN a check under way WHEN the gateway is stopped THEN it ends without the verdict, and no case of that question is kept
- GIVEN a question under way when the bot gets SIGTERM WHEN its answer has been sent (TGB-B39) THEN the bot does not wait for its check

### CASE-B17 An interrupted turn leaves no case

WHEN a spoken turn is ended before its whole answer is sent to the device, by a wake word, a stop, a later turn (TURN-B14) or a lost connection (GATE-B8), and its question does not fail, THE gateway SHALL keep no case of its question.

- GIVEN an answer that is playing WHEN the wake word is reported THEN no check is made, no case of that question is kept and its line says `unchecked`
- GIVEN a turn ended by a wake word while it waits for its answer WHEN its model call then fails THEN one case holds that failure (CASE-B1)

### CASE-B18 A question is noted at most once

WHEN more than one program takes part in answering a question THE programs SHALL keep at most one case of it between them.

- GIVEN a spoken question that was handed on and answered later WHEN both programs are done with it THEN at most one case holds it

### CASE-B19 A pending question is not noted by the program that asked

WHEN a program hands a question on to be answered later THE program SHALL keep no case of it while its answer is pending.

- GIVEN a question handed on whose answer is not ready WHEN the program that asked has ended its turn THEN it has kept no case of it

### CASE-B20 A late result is noted when it is ready

WHEN the function for late results is given a pending question with its answer, its tool calls, the earlier exchange or none, its way in and its failure or none THE function SHALL note it as CASE-B1, CASE-B2, CASE-B6 and CASE-B7 say, taking its answer as given to the person.

- GIVEN a late result of a spoken question that names a failure WHEN the function is called THEN one case with the way in `speaker` holds it, and no check is made
- GIVEN a late result with no failure WHEN the function is called THEN the question is checked once

### CASE-B21 Other commands note nothing

WHEN `homespeaker ask`, `homespeaker eval`, `homespeaker voice-check` or `homespeaker say` runs THE command SHALL note no question.

- GIVEN a question that `homespeaker ask` cannot answer WHEN the command has run THEN no case is kept and no check is made

### CASE-B22 Each question leaves one line

WHEN a program has handled a question THE program SHALL write for it one log line at INFO level that says `yes`, `no`, `unchecked` or `pending` for whether it was answered, the cause (CASE-B11) when it says `no`, and the names of the tools that a text agent's turn on it used.

- GIVEN a spoken question found answered after the tram departures tool ran WHEN its check ends THEN one INFO line says `yes` and names that tool, while the line of a question on Telegram names no tool
- GIVEN an answered question, no case by rule, whose check failed, was dropped at a stop or was not made WHEN the program is done with it THEN its line says `unchecked`
- GIVEN `SPEAKER_CASE_DAYS=0` WHEN a turn fails THEN its line says `no` and `failed`

### CASE-B23 A pending question says so, once

WHEN a program hands a question on while its answer is pending THE program SHALL write that question's one line (CASE-B22) with `pending`.

- GIVEN a question handed on WHEN the program that asked has ended its turn THEN its line says `pending`, and the function for late results writes no second line for it

### CASE-B24 Words stay out of the log

WHEN a program checks or notes a question THE program SHALL keep the words of the question, of its answer and of the check's explanation out of every log line above DEBUG.

- GIVEN `SPEAKER_LOG_LEVEL=INFO` WHEN a question is checked and kept as a case THEN no log line holds a word of the question, of the answer or of the explanation
- GIVEN a check that fails with a message that quotes the question WHEN the warning is logged THEN the warning holds no word of it

### CASE-B25 A check is not traced

WHEN a program checks a question THE program SHALL send nothing about the check to Phoenix.

- GIVEN `PHOENIX_API_KEY` set WHEN a spoken question has been answered and checked THEN Phoenix gets the turn's trace and nothing of the check

### CASE-B26 A failed check is warned about

WHEN a check fails (CASE-B13) THE program SHALL log one warning that holds no word of the question or the answer.

- GIVEN a Claude API that cannot be reached WHEN an answered question is checked THEN one warning is logged

## Acceptance criteria

- CASE-AC1 (CASE-B1): A question that failed or ran out of time is one case with its stage and kind, kept without a model call, and a silent turn is none
- CASE-AC2 (CASE-B2): A question answered with the sentence that the agent could not finish is one case with the stage `agent` and the kind `unfinished answer`, without a check
- CASE-AC3 (CASE-B3): An answer of which Telegram does not take a part is one case with the stage `sending the answer` and the kind of the error
- CASE-AC4 (CASE-B4): A case by rule of a question with text holds its time, way in, cause and the texts that there are
- CASE-AC5 (CASE-B5): A voice message and a photo of an approved account are each one case that names the kind of the message and holds nothing of its content, and a command and a stranger's message are none
- CASE-AC6 (CASE-B6): Each answered question that is no case by rule gets one model call of the model of `SPEAKER_LLM_MODEL`, made after its answer reached the person
- CASE-AC7 (CASE-B7): The call of a check holds the question and the answer and, for a spoken question, each tool's name and result and the latest earlier exchange, and for a question on Telegram neither of those two
- CASE-AC8 (CASE-B8): The instructions of a check say that "no" and "there are none" are answers and name what leaves a question unanswered
- CASE-AC9 (CASE-B9): A question that the check finds answered leaves no case
- CASE-AC10 (CASE-B10, CASE-B12): A question that the check finds not answered is one case with time, way in, question, answer, cause, a missing ability of the closed list and an explanation
- CASE-AC11 (CASE-B11): Every case and every line that says `no` names a cause of the closed list that matches how it was found
- CASE-AC12 (CASE-B13, CASE-B26): A check whose call fails, that brings no verdict within its limit or that names a cause or ability on no list leaves no case and one warning without words
- CASE-AC13 (CASE-B14): A check held for 10 seconds delays neither the answer to the next spoken question nor another answer of the same chat
- CASE-AC14 (CASE-B15): With several questions answered at once, their checks run one after another, each with its own time limit, and all of them run
- CASE-AC15 (CASE-B16): A stop of the gateway or of the bot does not wait for a check under way or waiting and keeps no case of those questions
- CASE-AC16 (CASE-B17): A turn ended before its whole answer was sent, whose question did not fail, gets no check and no case
- CASE-AC17 (CASE-B18, CASE-B19, CASE-B20): A question handed on is noted at most once: not by the program that asked while it is pending, and by the function for late results when it is ready
- CASE-AC18 (CASE-B21): `ask`, `eval`, `voice-check` and `say` keep no case and make no check
- CASE-AC19 (CASE-B22): Each question leaves one INFO line that says whether it was answered, the cause for `no` and the names of the tools of a text agent's turn on it
- CASE-AC20 (CASE-B23): A pending question's line says `pending`, and its late result adds no line
- CASE-AC21 (CASE-B24): With `SPEAKER_LOG_LEVEL` at `INFO`, no log line holds a word of a checked question, its answer or its explanation
- CASE-AC22 (CASE-B25): With `PHOENIX_API_KEY` set, a check sends nothing to Phoenix
- CASE-AC23 (CASE-B1, CASE-B2, CASE-B3, CASE-B5, CASE-B6): With `SPEAKER_CASE_DAYS` 0, no check is made and no case is kept
- CASE-AC24 (CASE-B1): A question of the bot whose reply names a failure, that of a brain that cannot be reached included, is one case with that stage and kind, without a check
