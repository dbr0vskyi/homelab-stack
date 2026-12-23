# Brain limits

## Purpose

How much one message to the brain, and one background task, may use and spend, and how many of them it works on at once. A model request is one request sent to the model: the continuation of a paused reply and a request for a summary are requests of their own. A research task is one task that the model of a text message, or of a background task, hands to the researcher. A background task is that of `brain-tasks.spec.md`; its work is a run of its own, apart from the run of the message that started it. A closing request is a model request in which no tool may be called and which asks for an answer from what the run already has, saying what could not be checked; a researcher's closing request asks for its report in the same way. What a run has spent is the cost of its model requests that got a reply, research tasks and web searches included, added up as JRN-B9 does from the counts that the API reported.

## Depends on

- `brain.spec.md`: the researcher that a text message's model hands tasks to, the shortening of a memory and the turning away of a voice question
- `brain-tasks.spec.md`: background tasks
- `brain-client.spec.md`: the reply to a failed run
- `question-journal.spec.md`: how the cost of model calls is added up, which models have a held price and when the prices of a long prompt apply
- Outside: the Claude API, which applies the use limit of web search and page reading to a whole turn and counts a page read that fails

## Does not own

- What is recorded and traced of a run that reached a limit: `brain-records.spec.md`
- What a later message is told of such a run: `brain.spec.md`
- Starting, listing and cancelling a background task, and what its chat is sent: `brain-tasks.spec.md`
- How the cost of model calls is added up, and the held prices: `question-journal.spec.md`

## Behaviours

### BLIM-B1 Model requests of a text message

WHEN the brain works on a text message THE brain SHALL send at most 12 model requests for it outside its research tasks, a closing request included.

- GIVEN a model that asks for a tool in every reply WHEN a message is worked on THEN the twelfth request is a closing request and its answer is the reply
- GIVEN a model that answers in words in its 12th reply WHEN the run ends THEN the reply holds that answer

### BLIM-B2 Research tasks of a text message

WHEN the brain works on a text message THE brain SHALL run at most 3 research tasks for it.

- GIVEN a model that hands out three tasks and then answers WHEN the run ends THEN the reply holds the answer
- GIVEN a model that hands out a fourth task WHEN it does THEN that task does not run and the next request is a closing request

### BLIM-B3 Model requests of a research task

WHEN the researcher (BRAIN-B9) works on a task THE brain SHALL send at most 6 model requests for it, continuations and a closing request included.

- GIVEN a researcher that asks for a tool in every reply WHEN it works THEN the sixth request is a closing request and its words are the report
- GIVEN a reply that was paused WHEN it is continued THEN the continuation counts among the six

### BLIM-B4 Model requests of a voice question

WHEN the brain works on a voice question THE brain SHALL send at most 5 model requests for it, continuations and a closing request included.

- GIVEN a model that asks for a tool in every reply WHEN a question is worked on THEN the fifth request is a closing request and its answer is the reply

### BLIM-B5 Web searches

WHEN the web is searched THE brain SHALL allow at most 4 searches for a research task and at most 2 for a voice question.

- GIVEN a voice question whose model tries a third search WHEN the API refuses it THEN the question is still answered from what was found

### BLIM-B6 Page reads

WHEN web pages are read THE brain SHALL allow at most 3 page reads for a research task and at most 2 for a voice question.

- GIVEN a research task whose researcher tries a fourth page WHEN the API refuses it THEN the task still gives its report

### BLIM-B35 A page read that fails counts

WHEN a page read fails, one refused because its address has not appeared in the conversation included, THE brain SHALL count it among the page reads that BLIM-B6 allows.

- GIVEN a research task whose first page read was refused for its address WHEN the researcher reads on THEN 2 more reads are allowed and a further one is refused
- GIVEN a research task whose 3 page reads were all refused WHEN it goes on THEN it gives its report from what it has

### BLIM-B7 Time of a text message

WHEN the brain has worked on a text message for 300 seconds THE brain SHALL end its run at the limit.

- GIVEN an answer that arrives after 299 seconds of work WHEN the run ends THEN the reply holds it
- GIVEN a message that waited 100 seconds for its turn WHEN it has been worked on for 250 seconds THEN its run goes on

### BLIM-B8 Time of a voice question

WHEN the brain has worked on a voice question for 120 seconds THE brain SHALL end its run at the limit.

- GIVEN a model that does not answer WHEN 120 seconds of work have passed THEN the run ends at the limit

### BLIM-B9 The last request that the limits allow closes the run

WHEN only one more model request of a run, or of a research task, fits its limits (BLIM-B1 to BLIM-B4, BLIM-B12, BLIM-B13, BLIM-B23) THE brain SHALL send that request as a closing request.

- GIVEN a voice question that searched the web and then asked for the tram times WHEN only a closing request still fits THEN the tram tool is run and the closing request answers with both
- GIVEN a tool call that a limit refuses WHEN the closing request is sent THEN it holds a result for that call which says that it was not run
- GIVEN a researcher that closes WHEN its report is given THEN the answering model goes on with it
- GIVEN a reply that left a web search or a page read without its result WHEN the closing request is sent THEN nothing but the results of the brain's own tools stands behind that reply, and the API runs that web use and answers

### BLIM-B10 The reply says that it could not finish

WHEN no closing request fits the limits of a message's run, or its closing request gives no answer in words, THE brain SHALL reply that it could not finish, with a `failure` (BASK-B9) and no part of an answer.

- GIVEN a text message whose time is up WHEN it is replied to THEN `text` says it could not finish and `failure` holds a stage and a kind
- GIVEN a voice question whose time is up WHEN it is replied to THEN `spoken` says it could not finish

### BLIM-B11 Three text messages at a time

WHEN a text message arrives while three other text messages are being worked on THE brain SHALL begin it only when one of them has ended.

- GIVEN three messages of three conversations at work WHEN a fourth arrives THEN no model is asked about it until one of them has ended
- GIVEN two text messages, two voice questions and two background tasks at work WHEN a third text message arrives THEN it is begun at once

### BLIM-B12 Spending of a text message

WHEN a model request that is not a closing request is due for a text message THE brain SHALL send it only when what the run has spent, the most this request can cost and the most the closing requests after it can cost add up to 1.06 US dollars or less.

- GIVEN a run that has spent 0.10 dollars and a request that can cost 0.35, with closing requests of 0.25 after it, WHEN it is due THEN it is sent
- GIVEN a run that has spent 0.70 dollars and the same request WHEN it is due THEN a closing request is sent in its place
- GIVEN a request of the researcher WHEN the most of what comes after it is worked out THEN both its own closing request and the answering model's are counted

### BLIM-B13 Spending of a voice question

WHEN a model request that is not a closing request is due for a voice question THE brain SHALL send it only when what the run has spent, the most this request can cost and the most the closing request after it can cost add up to 0.34 US dollars or less.

- GIVEN a question whose first request searched twice and cost 0.09 dollars WHEN its model asks for a tool of the home THEN the question is answered with that tool's result
- GIVEN a reply that ends in words WHEN the run ends THEN the reply holds that answer whatever it cost

### BLIM-B36 Each request is priced at its own model

WHEN the brain works out the most a model request, or a closing request after it, can cost (BLIM-B12, BLIM-B13) THE brain SHALL price each of these requests at the held prices of the model that it goes to.

- GIVEN two models with different prices WHEN a researcher's request is due THEN it and the researcher's closing request are priced at the researcher's prices and the answering model's closing request at that model's
- GIVEN a run that has no room left for a research request at the answering model's prices, but room for one at the researcher's, WHEN that request is due THEN it is sent

### BLIM-B37 A request that can be long is priced as long

WHEN the brain works out the most a request can cost, and the request can send more than 100,000 input tokens, what its web searches and page reads add included, THE brain SHALL price the whole request at its model's prices for a long prompt, if the model has them (JRN-B16).

- GIVEN a research request on `claude-haiku-5-5` that can send 105,000 input tokens WHEN its most cost is worked out THEN all of its input and output are priced at the prices for a long prompt
- GIVEN one that can send 95,000 input tokens WHEN its most cost is worked out THEN they are priced at the other prices

### BLIM-B38 Money is kept free beside a web request

WHEN the brain checks whether a request that can search the web or read a page fits the money of its run (BLIM-B12, BLIM-B13), and its model has prices for a long prompt, THE brain SHALL count that request, and the closing request of the same model after it, at those prices, also where they can send 100,000 input tokens or fewer. The API's count of a web request adds up its passes, so the cost sum can take those prices (JRN-B16) for a request that was short.

- GIVEN `claude-haiku-5-5` as the answering model and a voice question that has spent 0.275 dollars WHEN a request that can search the web is due THEN a closing request is sent in its place, and the question costs 0.34 dollars or less
- GIVEN a model without prices for a long prompt WHEN its web request is checked THEN it is counted at the model's only prices

### BLIM-B40 A first research request on Claude Haiku 5.5 is not a closing one

WHEN the answering model, `claude-sonnet-5-6` or `claude-haiku-5-5`, hands a task to a researcher on `claude-haiku-5-5` in the first reply of a run of a text message or of a background task, a summary's reply not counted, with 60 seconds or more of the run's time left (BLIM-B23), THE brain SHALL not make the researcher's first request of that run a closing request.

- GIVEN a first request on `claude-sonnet-5-6` of 50,000 input tokens and a reply of 8,000 output tokens that hands a task over WHEN the researcher's first request is due THEN it is sent with web search and page reading allowed
- GIVEN the same with 50 seconds of the run's time left WHEN the researcher's first request is due THEN a closing request is sent in its place

### BLIM-B14 Input of a request of a text message

WHEN a model request of a text message that is not a closing request would send more than 50,000 input tokens even with the memory shortened (BLIM-B21) THE brain SHALL not send it.

- GIVEN a message of 60,000 tokens WHEN it arrives THEN no model is asked and the reply says it could not finish
- GIVEN a run whose research reports put its next request at 55,000 tokens WHEN it is due THEN a closing request is sent in its place

### BLIM-B15 Input of the first request of a voice question

WHEN the first model request of a voice question would send more than 16,000 input tokens THE brain SHALL end the run without sending it.

- GIVEN earlier exchanges that put a question's first request at 17,000 tokens WHEN it arrives THEN no model is asked
- GIVEN a question whose first request sends 8,000 tokens WHEN it arrives THEN the model is asked

### BLIM-B16 Output of a request of a text message

WHEN the brain sends a model request for a text message THE brain SHALL allow at most 8,000 output tokens for its reply.

- GIVEN a message that is researched WHEN its requests are read THEN each, the researcher's included, allows at most 8,000 output tokens

### BLIM-B17 Output of a request of a voice question

WHEN the brain sends a model request for a voice question THE brain SHALL allow at most 4,000 output tokens for its reply.

- GIVEN a voice question WHEN its requests are read THEN each allows at most 4,000 output tokens

### BLIM-B18 Pages read for a research task

WHEN the brain offers the researcher page reading THE brain SHALL limit what is read of each page of text to 25,000 tokens.

- GIVEN a research task WHEN the researcher's request is read THEN its page reading is limited to 25,000 tokens a page

### BLIM-B19 Pages read for a voice question

WHEN the brain offers a voice question's model page reading THE brain SHALL limit what is read of each page of text to 2,500 tokens.

- GIVEN a voice question WHEN its request is read THEN its page reading is limited to 2,500 tokens a page

### BLIM-B39 The web tools are called directly

WHEN the brain offers a model web search or page reading THE brain SHALL offer each of them to be called directly only, never from code that the model writes.

- GIVEN a research task or a voice question WHEN its request is read THEN web search and page reading each allow direct calls only (`allowed_callers` is `["direct"]`)

### BLIM-B20 One request of a run at a time

WHEN a model request of a run has not ended THE brain SHALL send no other request of that run.

- GIVEN a model that hands out two research tasks at once WHEN they are worked on THEN each researcher's request is sent after the one before it has ended
- GIVEN messages of two conversations, or a message and the background task it started, WHEN both are worked on THEN each may have a request under way

### BLIM-B21 A memory too long for a request is shortened

WHEN a conversation's memory would put a model request over the bound of BLIM-B14 THE brain SHALL send the request with that memory shortened (BRAIN-B5) to fit the bound.

- GIVEN a memory that would make the next request send 60,000 tokens WHEN its next message arrives THEN the model is sent a shortened memory and the message is answered
- GIVEN a message too long for a request was not answered WHEN the next message of its conversation arrives THEN it is answered

### BLIM-B22 A model without a price is not asked

WHEN a message arrives while `SPEAKER_BRAIN_MODEL` or `SPEAKER_RESEARCHER_MODEL` names a model with no held price (JRN-B10) THE brain SHALL answer it with a failed reply (BASK-B9) without any model request.

- GIVEN `SPEAKER_BRAIN_MODEL` naming a model that the repository holds no price for WHEN a message is sent THEN no request goes to the Claude API and the reply holds a failure
- GIVEN such a model in `SPEAKER_RESEARCHER_MODEL` alone WHEN a message that needs no research is sent THEN no request goes to the Claude API and the reply holds a failure
- GIVEN such a model WHEN a reminder is due THEN it is sent all the same

### BLIM-B23 Time kept for a closing request

WHEN a model request is due with less than 60 seconds left of the time of a text message or of a background task, or 30 seconds of a voice question's, THE brain SHALL send a closing request in its place.

- GIVEN a text message worked on for 250 seconds WHEN its model has asked for a tool THEN the next request is a closing request

### BLIM-B24 Output of a closing request

WHEN the brain sends a closing request THE brain SHALL allow at most 4,000 output tokens for a text message, its researcher included, and at most 2,000 for a voice question.

- GIVEN a voice question WHEN its closing request is read THEN it allows at most 2,000 output tokens

### BLIM-B25 An answer at a limit says so

WHEN the answer of a run is that of a closing request THE brain SHALL add a sentence of its own, which says that a limit was reached and that the answer may be incomplete, to what carries that answer: a reply's `text`, a voice question's `spoken` too, or the outbox message of a background task (BTASK-B15).

- GIVEN a text message whose twelfth request answers WHEN it is replied to THEN `text` holds the answer and the sentence, whatever the answer's words are
- GIVEN a voice question answered by a closing request WHEN it is replied to THEN `spoken` ends with the sentence
- GIVEN a message answered before any limit WHEN it is replied to THEN the sentence is not there

### BLIM-B26 Voice questions have places of their own

WHEN a voice question that is not turned away (BRAIN-B23) arrives THE brain SHALL begin it without waiting for a text message or a background task to end.

- GIVEN three text messages and two background tasks at work WHEN two voice questions arrive THEN both are begun at once

### BLIM-B27 Two background tasks at a time

WHEN a background task has been started (`brain-tasks.spec.md`) THE brain SHALL begin it as soon as fewer than two background tasks are running, whatever messages are being worked on, except where BLIM-B34 says otherwise.

- GIVEN two running tasks of one chat WHEN another chat starts a third THEN no model is asked about it until one of the two has ended
- GIVEN three text messages at work and one running task WHEN a second task is started THEN it is begun at once

### BLIM-B28 Three background tasks wait at most

WHEN a background task is asked for while two are running and three are waiting THE brain SHALL start none, saying to the model that it was not started.

- GIVEN two running tasks and two waiting ones WHEN one more is asked for THEN it waits
- GIVEN two running tasks and three waiting ones WHEN one more is asked for THEN it is not started

### BLIM-B29 A message starts at most two background tasks

WHEN the model answering a message asks for a background task after two have been started for that message THE brain SHALL start none, saying to the model that it was not started.

- GIVEN a message whose model has started two tasks WHEN it asks for a third THEN none is started, also when a place is free
- GIVEN a conversation whose earlier message started two tasks WHEN its next message asks for one THEN it is started or waits

### BLIM-B30 A background task has the limits of a text message

WHEN the brain works on a background task THE brain SHALL hold its run to the limits that a text message has on requests, research, web use, input, output and spending (BLIM-B1 to BLIM-B3, BLIM-B5, BLIM-B6, BLIM-B12, BLIM-B14, BLIM-B16, BLIM-B18, BLIM-B24), the 1.06 US dollars of BLIM-B12 among them, each counted for that task alone.

- GIVEN a message that has spent 0.90 dollars when it starts a task WHEN the task works THEN nothing of that spending counts against the task
- GIVEN a task whose model asks for a tool in every reply WHEN it works THEN the twelfth request outside its research tasks is a closing request
- GIVEN a task that reads no PDF and whose every request costs the most it can WHEN it has ended THEN it has cost 1.06 dollars or less

### BLIM-B31 Time of a background task

WHEN the brain has worked on a background task for 900 seconds THE brain SHALL end its run at the limit.

- GIVEN an answer that arrives after 899 seconds of work WHEN the run ends THEN its chat gets that answer
- GIVEN a task that waited 1,000 seconds for its place WHEN it has been worked on for 800 seconds THEN its run goes on

### BLIM-B32 What one message may cause

WHEN a message starts background tasks and no PDF is read for it or for them THE brain SHALL keep what its run and theirs spend together at 3.18 US dollars or less.

- GIVEN a message and its two tasks whose every request costs the most it can WHEN all three have ended THEN they have spent 3.18 dollars or less

### BLIM-B33 Waiting tasks begin in the order started

WHEN a place for a background task becomes free while more than one waits THE brain SHALL begin the one that was started first.

- GIVEN two running tasks and two waiting ones WHEN one of the running ones ends THEN the waiting one that was started first is begun

### BLIM-B34 No task begins once a stop is asked

WHEN a stop asked of the service has arrived THE brain SHALL begin no background task.

- GIVEN two running tasks and a waiting one WHEN a stop is asked and a running one ends within the 10 seconds of BASK-B15 THEN no model is asked about the waiting one

## Acceptance criteria

- BLIM-AC1 (BLIM-B1, BLIM-B9): A text message whose model keeps asking for tools sends 12 requests outside research tasks and no more, a summary's counted, and the answer of the twelfth, a closing request, is the reply
- BLIM-AC2 (BLIM-B2, BLIM-B9): A fourth research task of one message does not run, and the message is answered by a closing request that holds a result for the refused call
- BLIM-AC3 (BLIM-B3, BLIM-B9): The sixth request of a research task, continuations counted, is a closing request, its words are the report and the answering model goes on
- BLIM-AC4 (BLIM-B4, BLIM-B9): A voice question whose model keeps asking for tools sends 5 requests and no more, and the answer of the fifth, a closing request, is the reply
- BLIM-AC5 (BLIM-B5, BLIM-B6): The web tools of a research task allow 4 searches and 3 page reads and those of a voice question 2 and 2, and a use that the API refuses does not end the run
- BLIM-AC6 (BLIM-B7, BLIM-B8): A text message ends at 300 seconds of work and a voice question at 120, and the time spent waiting for its turn is not counted
- BLIM-AC7 (BLIM-B10): A message's run whose time is up, one that no closing request fits and one whose closing request gives no words are replied to with a failure that says it could not finish and no part of an answer
- BLIM-AC8 (BLIM-B11): Of four text messages of four conversations sent at once, three are worked on and the fourth begins when one of them ends
- BLIM-AC9 (BLIM-B12, BLIM-B13): At the held prices, with the researcher on any model that has one, every request billed at the most it can cost and no PDF read, no text message costs more than 1.06 dollars and no voice question more than 0.34, and each is still answered by a closing request; a voice question that searched twice and then asks for the tram is answered with its times
- BLIM-AC10 (BLIM-B14, BLIM-B15): A request of a text message that would send more than 50,000 input tokens is replaced by a closing request, or not sent when it is the first, and a voice question whose first request would send more than 16,000 asks no model
- BLIM-AC11 (BLIM-B16, BLIM-B17): Every model request of a text message allows at most 8,000 output tokens, and every one of a voice question at most 4,000
- BLIM-AC12 (BLIM-B18, BLIM-B19): Page reading is limited to 25,000 tokens a page for a research task and 2,500 for a voice question
- BLIM-AC29 (BLIM-B39): The web search and page reading of the requests of a research task and of a voice question each allow direct calls only
- BLIM-AC13 (BLIM-B20): With research tasks handed out at once, no two model requests of one run are under way at the same time
- BLIM-AC14 (BLIM-B21): A conversation whose memory would put a request over its bound is sent a shortened memory and is answered, also after a message that was too long
- BLIM-AC15 (BLIM-B22): With a model without a held price in either setting no request goes to the Claude API, the reply holds a failure, and a due reminder is still sent
- BLIM-AC16 (BLIM-B9, BLIM-B23, BLIM-B24): A closing request offers the same tools with none allowed, so that the thinking of the run stays valid, asks for an answer that says what was not checked unless a web use is still open, allows at most 4,000 output tokens as text and 2,000 by voice, and takes the place of a request due in the last 60 seconds of a text message or of a background task, or 30 of a voice question
- BLIM-AC17 (BLIM-B9): A closing request behind a reply with a web search or a page read still open holds no message behind that reply but the results of the brain's own tools, and a test's stand-in for the API refuses it otherwise, as the real one does
- BLIM-AC18 (BLIM-B25): The reply of a run answered by a closing request, and the outbox message of a background task answered by one, say that a limit was reached, by voice in `spoken` too, and no other reply or outbox message says so
- BLIM-AC19 (BLIM-B26, BLIM-B27): With three text messages and two background tasks at work, two voice questions are both begun at once, and a third task is begun only when one of the two ends
- BLIM-AC20 (BLIM-B28, BLIM-B29): With two tasks running and three waiting a further one is not started, nor is the third task of one message, and the model is told so each time
- BLIM-AC21 (BLIM-B9, BLIM-B30, BLIM-B32): At the held prices, with the researcher on any model that has one, every request billed at the most it can cost and no PDF read, a background task costs at most 1.06 US dollars and is still answered by a closing request, and a message with its two tasks costs at most 3.18
- BLIM-AC22 (BLIM-B30): A background task sends at most 12 requests outside its research tasks and runs at most 3 research tasks, whatever the message that started it had used
- BLIM-AC23 (BLIM-B31): A background task ends at 900 seconds of work, and the time it waited for its place is not counted
- BLIM-AC24 (BLIM-B33, BLIM-B34): Waiting background tasks are begun in the order they were started, and after a stop was asked of the service none of them is begun
- BLIM-AC25 (BLIM-B35): After a page read refused because its address has not appeared, the research task's later requests allow the same 3 page reads a turn, and the task gives its report
- BLIM-AC26 (BLIM-B36): With the two models at different prices, whether a research request is sent or replaced by a closing request follows the researcher's prices for it and its closing request and the answering model's prices for the answering model's closing request
- BLIM-AC27 (BLIM-B37): A request that can send more than 100,000 input tokens is priced wholly at its model's prices for a long prompt, and one that can send 100,000 or fewer at its other prices
- BLIM-AC28 (BLIM-B38): With both models on `claude-haiku-5-5`, a web request at the edge of the run's money is replaced by a closing request, and billed at the most the run stays within 0.34 dollars by voice and 1.06 for a text message
- BLIM-AC30 (BLIM-B40): With the researcher on `claude-haiku-5-5` and `claude-sonnet-5-6` or `claude-haiku-5-5` answering, the first research request that follows a first reply of 8,000 output tokens to 50,000 input tokens, billed at the most, is not a closing request
