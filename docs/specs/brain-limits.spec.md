# Brain limits

## Purpose

How much one message to the brain may use and spend, and how many messages it works on at once. A model request is one request sent to the model: the continuation of a paused reply and a request for a summary are requests of their own. A research task is one task that a text message's model hands to the researcher. What a run has spent is the cost of its model requests that got a reply, research tasks and web searches included, added up as TGB-B20 does from the counts that the API reported.

## Depends on

- `brain.spec.md`: the researcher that a text message's model hands tasks to, and the shortening of a memory
- `brain-client.spec.md`: the reply to a failed run
- `telegram-bot.spec.md`: how the cost of model calls is added up, and which models have a held price
- Outside: the Claude API, which applies the use limit of web search and page reading to a whole turn

## Does not own

- What is recorded and traced of a run that reached a limit: `brain-records.spec.md`
- What a later message is told of such a run: `brain.spec.md`
- How the cost of model calls is added up, and the held prices: `telegram-bot.spec.md`

## Behaviours

### BLIM-B1 Model requests of a text message

WHEN the brain works on a text message THE brain SHALL send at most 12 model requests for it outside its research tasks.

- GIVEN a model that asks for a tool in every reply WHEN a message is worked on THEN 12 requests are sent and the run ends at the limit
- GIVEN a model that answers in words in its 12th reply WHEN the run ends THEN the reply holds that answer

### BLIM-B2 Research tasks of a text message

WHEN the brain works on a text message THE brain SHALL run at most 3 research tasks for it.

- GIVEN a model that hands out three tasks and then answers WHEN the run ends THEN the reply holds the answer
- GIVEN a model that hands out a fourth task WHEN it does THEN that task does not run and the run ends at the limit

### BLIM-B3 Model requests of a research task

WHEN the researcher (BRAIN-B9) works on a task THE brain SHALL send at most 6 model requests for it, continuations included.

- GIVEN a researcher that asks for a tool in every reply WHEN it works THEN six requests are sent and the run ends at the limit
- GIVEN a reply that was paused WHEN it is continued THEN the continuation counts among the six

### BLIM-B4 Model requests of a voice question

WHEN the brain works on a voice question THE brain SHALL send at most 5 model requests for it, continuations included.

- GIVEN a model that asks for a tool in every reply WHEN a question is worked on THEN five requests are sent and the run ends at the limit

### BLIM-B5 Web searches

WHEN the web is searched for a research task or a voice question THE brain SHALL allow at most 4 searches for that task or question, so that no model request holds more.

- GIVEN a voice question whose model tries a fifth search WHEN the API answers that the limit is passed THEN the run ends at the limit

### BLIM-B6 Page reads

WHEN web pages are read for a research task or a voice question THE brain SHALL allow at most 3 page reads for that task or question, so that no model request holds more.

- GIVEN a research task whose researcher tries a fourth page WHEN the API answers that the limit is passed THEN the run ends at the limit

### BLIM-B7 Time of a text message

WHEN the brain has worked on a text message for 300 seconds THE brain SHALL end its run at the limit.

- GIVEN an answer that arrives after 299 seconds of work WHEN the run ends THEN the reply holds it
- GIVEN a message that waited 100 seconds for its turn WHEN it has been worked on for 250 seconds THEN its run goes on

### BLIM-B8 Time of a voice question

WHEN the brain has worked on a voice question for 120 seconds THE brain SHALL end its run at the limit.

- GIVEN a model that does not answer WHEN 120 seconds of work have passed THEN the run ends at the limit

### BLIM-B9 A run that passes a limit ends as a whole

WHEN a run would pass one of its limits (BLIM-B1 to BLIM-B8, BLIM-B12 to BLIM-B15) THE brain SHALL end the whole run, with no further model request, also when the limit is a research task's.

- GIVEN a research task that needs a seventh request WHEN that happens THEN the message's run ends and no answer is made from the other tasks

### BLIM-B10 The reply says that it could not finish

WHEN a run ends at a limit THE brain SHALL reply that it could not finish, with a `failure` (BASK-B9) and no part of an answer.

- GIVEN a text message at a limit WHEN it is replied to THEN `text` says it could not finish and `failure` holds a stage and a kind
- GIVEN a voice question at a limit WHEN it is replied to THEN `spoken` says it could not finish

### BLIM-B11 Three messages at a time

WHEN a message arrives while three others are being worked on THE brain SHALL begin it only when one of them has ended.

- GIVEN three messages of three conversations at work WHEN a fourth arrives THEN no model is asked about it until one of them has ended
- GIVEN two at work WHEN a third arrives THEN it is begun at once

### BLIM-B12 Spending of a text message

WHEN a further model request is due for a text message whose run has spent 0.60 US dollars or more THE brain SHALL end the run at the limit without sending it.

- GIVEN a run that has spent 0.59 dollars WHEN its model asks for a tool THEN the next request is sent
- GIVEN requests, searches and research tasks of one message that add up to 0.60 dollars WHEN its model asks for a tool THEN no request is sent
- GIVEN a reply that takes a run past 0.60 dollars and is the finished answer WHEN the run ends THEN the message gets that answer

### BLIM-B13 Spending of a voice question

WHEN a further model request is due for a voice question whose run has spent 0.06 US dollars or more THE brain SHALL end the run at the limit without sending it.

- GIVEN a first request that searched the web and cost 0.07 dollars WHEN its model then asks for a tool THEN no further request is sent
- GIVEN the same request ending in words WHEN the run ends THEN the reply holds that answer

### BLIM-B14 Input of a request of a text message

WHEN a model request of a text message would send more than 50,000 input tokens, its memory shortened as BLIM-B21 says, THE brain SHALL end the run at the limit without sending it.

- GIVEN a message of 60,000 tokens WHEN it arrives THEN no model is asked and the reply says it could not finish
- GIVEN a request of 49,000 input tokens WHEN it is due THEN it is sent

### BLIM-B15 Input of a request of a voice question

WHEN a model request of a voice question would send more than 16,000 input tokens THE brain SHALL end the run at the limit without sending it.

- GIVEN earlier exchanges that put a question's first request at 17,000 tokens WHEN it arrives THEN no model is asked
- GIVEN a question whose first request sends 8,000 tokens WHEN it arrives THEN the model is asked

### BLIM-B16 Output of a request of a text message

WHEN the brain sends a model request for a text message THE brain SHALL allow at most 8,000 output tokens for its reply.

- GIVEN a message that is researched WHEN its requests are read THEN each, the researcher's included, allows at most 8,000 output tokens

### BLIM-B17 Output of a request of a voice question

WHEN the brain sends a model request for a voice question THE brain SHALL allow at most 4,000 output tokens for its reply.

- GIVEN a voice question WHEN its requests are read THEN each allows at most 4,000 output tokens

### BLIM-B18 Pages read for a research task

WHEN the brain offers the researcher page reading THE brain SHALL limit what is read of each page of text to 5,000 tokens.

- GIVEN a research task WHEN the researcher's request is read THEN its page reading is limited to 5,000 tokens a page

### BLIM-B19 Pages read for a voice question

WHEN the brain offers a voice question's model page reading THE brain SHALL limit what is read of each page of text to 2,500 tokens.

- GIVEN a voice question WHEN its request is read THEN its page reading is limited to 2,500 tokens a page

### BLIM-B20 One request of a message at a time

WHEN a model request of a run has not ended THE brain SHALL send no other request of that run.

- GIVEN a model that hands out two research tasks at once WHEN they are worked on THEN each researcher's request is sent after the one before it has ended
- GIVEN messages of two conversations WHEN both are worked on THEN each may have a request under way

### BLIM-B21 A memory too long for a request is shortened

WHEN a conversation's memory is what would put a model request over the bound of BLIM-B14 THE brain SHALL send the request with that memory shortened (BRAIN-B5) to fit.

- GIVEN a memory that would make the next request send 60,000 tokens WHEN its next message arrives THEN the model is sent a shortened memory and the message is answered
- GIVEN a message too long for a request was not answered WHEN the next message of its conversation arrives THEN it is answered

### BLIM-B22 A model without a price is not asked

WHEN a message arrives while `SPEAKER_BRAIN_MODEL` names a model with no held price (TGB-B23) THE brain SHALL send no model request for it and reply that it could not answer (BASK-B9).

- GIVEN a model that the repository holds no price for WHEN a message is sent THEN no request goes to the Claude API and the reply holds a failure
- GIVEN such a model WHEN a reminder is due THEN it is sent all the same

## Acceptance criteria

- BLIM-AC1 (BLIM-B1): A text message whose model keeps asking for tools sends 12 requests outside research tasks and no more, a summary's counted
- BLIM-AC2 (BLIM-B2): A fourth research task of one message does not run and ends the run
- BLIM-AC3 (BLIM-B3, BLIM-B9): A research task that needs a seventh request, a continuation counted, ends the whole run with no further request
- BLIM-AC4 (BLIM-B4): A voice question whose model keeps asking for tools sends 5 requests and no more
- BLIM-AC5 (BLIM-B5, BLIM-B6): The web tools of a research task and of a voice question allow 4 searches and 3 page reads, and an answer of the API that a limit was passed ends the run
- BLIM-AC6 (BLIM-B7, BLIM-B8): A text message ends at 300 seconds of work and a voice question at 120, and the time spent waiting for its turn is not counted
- BLIM-AC7 (BLIM-B10): A run at each limit gives a reply that says it could not finish, with a failure and no part of an answer
- BLIM-AC8 (BLIM-B11): Of four messages of four conversations sent at once, three are worked on and the fourth begins when one of them ends
- BLIM-AC9 (BLIM-B12, BLIM-B13): By the reported counts at the held prices, searches and research tasks included, a text message sends no further request from 0.60 dollars and a voice question none from 0.06, and a finished answer that passes the amount is still given
- BLIM-AC10 (BLIM-B14, BLIM-B15): A request that would send more than 50,000 input tokens for a text message, or 16,000 for a voice question, is not sent, and its run ends at the limit
- BLIM-AC11 (BLIM-B16, BLIM-B17): Every model request of a text message allows at most 8,000 output tokens, and every one of a voice question at most 4,000
- BLIM-AC12 (BLIM-B18, BLIM-B19): Page reading is limited to 5,000 tokens a page for a research task and 2,500 for a voice question
- BLIM-AC13 (BLIM-B20): With research tasks handed out at once, no two model requests of one message are under way at the same time
- BLIM-AC14 (BLIM-B21): A conversation whose memory would put a request over its bound is sent a shortened memory and is answered, also after a message that was too long
- BLIM-AC15 (BLIM-B22): With a model that has no held price no request goes to the Claude API, the reply holds a failure, and a due reminder is still sent
