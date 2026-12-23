# Brain limits

## Purpose

How much one message to the brain may use and spend, and how many messages of all conversations it works on at once. A model request is one request sent to the model: the continuation of a paused reply and a request for a summary are requests of their own. A research task is one task that a text message's model hands to the researcher. A closing request is a model request in which no tool may be called and which asks for an answer from what the run already has, saying what could not be checked; a researcher's closing request asks for its report in the same way. What a run has spent is the cost of its model requests that got a reply, research tasks and web searches included, added up as JRN-B9 does from the counts that the API reported.

## Depends on

- `brain.spec.md`: the researcher that a text message's model hands tasks to, and the shortening of a memory
- `brain-client.spec.md`: the reply to a failed run
- `question-journal.spec.md`: how the cost of model calls is added up, and which models have a held price
- Outside: the Claude API, which applies the use limit of web search and page reading to a whole turn

## Does not own

- What is recorded and traced of a run that reached a limit: `brain-records.spec.md`
- What a later message is told of such a run: `brain.spec.md`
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

WHEN no closing request fits a run's limits any more, or its closing request gives no answer in words, THE brain SHALL reply that it could not finish, with a `failure` (BASK-B9) and no part of an answer.

- GIVEN a text message whose time is up WHEN it is replied to THEN `text` says it could not finish and `failure` holds a stage and a kind
- GIVEN a voice question whose time is up WHEN it is replied to THEN `spoken` says it could not finish

### BLIM-B11 Three messages at a time

WHEN a message arrives while three others are being worked on THE brain SHALL begin it only when one of them has ended.

- GIVEN three messages of three conversations at work WHEN a fourth arrives THEN no model is asked about it until one of them has ended
- GIVEN two at work WHEN a third arrives THEN it is begun at once

### BLIM-B12 Spending of a text message

WHEN a model request that is not a closing request is due for a text message THE brain SHALL send it only when what the run has spent, the most this request can cost and the most the closing requests after it can cost add up to 1.06 US dollars or less.

- GIVEN a run that has spent 0.10 dollars and a request that can cost 0.35, with closing requests of 0.25 after it, WHEN it is due THEN it is sent
- GIVEN a run that has spent 0.70 dollars and the same request WHEN it is due THEN a closing request is sent in its place
- GIVEN a request of the researcher WHEN the most of what comes after it is worked out THEN both its own closing request and the answering model's are counted

### BLIM-B13 Spending of a voice question

WHEN a model request that is not a closing request is due for a voice question THE brain SHALL send it only when what the run has spent, the most this request can cost and the most the closing request after it can cost add up to 0.34 US dollars or less.

- GIVEN a question whose first request searched twice and cost 0.09 dollars WHEN its model asks for a tool of the home THEN the question is answered with that tool's result
- GIVEN a reply that ends in words WHEN the run ends THEN the reply holds that answer whatever it cost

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

WHEN a conversation's memory would put a model request over the bound of BLIM-B14 THE brain SHALL send the request with that memory shortened (BRAIN-B5) to fit the bound.

- GIVEN a memory that would make the next request send 60,000 tokens WHEN its next message arrives THEN the model is sent a shortened memory and the message is answered
- GIVEN a message too long for a request was not answered WHEN the next message of its conversation arrives THEN it is answered

### BLIM-B22 A model without a price is not asked

WHEN a message arrives while `SPEAKER_BRAIN_MODEL` names a model with no held price (JRN-B10) THE brain SHALL answer it with a failed reply (BASK-B9) without any model request.

- GIVEN a model that the repository holds no price for WHEN a message is sent THEN no request goes to the Claude API and the reply holds a failure
- GIVEN such a model WHEN a reminder is due THEN it is sent all the same

### BLIM-B23 Time kept for a closing request

WHEN a model request is due with less than 60 seconds of a text message's time left, or 30 seconds of a voice question's, THE brain SHALL send a closing request in its place.

- GIVEN a text message worked on for 250 seconds WHEN its model has asked for a tool THEN the next request is a closing request

### BLIM-B24 Output of a closing request

WHEN the brain sends a closing request THE brain SHALL allow at most 4,000 output tokens for a text message, its researcher included, and at most 2,000 for a voice question.

- GIVEN a voice question WHEN its closing request is read THEN it allows at most 2,000 output tokens

### BLIM-B25 An answer at a limit says so

WHEN the answer of a run is that of a closing request THE brain SHALL add to the reply's `text`, and for a voice question to its `spoken` too, a sentence of its own which says that a limit was reached and that the answer may be incomplete.

- GIVEN a text message whose twelfth request answers WHEN it is replied to THEN `text` holds the answer and the sentence, whatever the answer's words are
- GIVEN a voice question answered by a closing request WHEN it is replied to THEN `spoken` ends with the sentence
- GIVEN a message answered before any limit WHEN it is replied to THEN the sentence is not there

## Acceptance criteria

- BLIM-AC1 (BLIM-B1, BLIM-B9): A text message whose model keeps asking for tools sends 12 requests outside research tasks and no more, a summary's counted, and the answer of the twelfth, a closing request, is the reply
- BLIM-AC2 (BLIM-B2, BLIM-B9): A fourth research task of one message does not run, and the message is answered by a closing request that holds a result for the refused call
- BLIM-AC3 (BLIM-B3, BLIM-B9): The sixth request of a research task, continuations counted, is a closing request, its words are the report and the answering model goes on
- BLIM-AC4 (BLIM-B4, BLIM-B9): A voice question whose model keeps asking for tools sends 5 requests and no more, and the answer of the fifth, a closing request, is the reply
- BLIM-AC5 (BLIM-B5, BLIM-B6): The web tools of a research task allow 4 searches and 3 page reads and those of a voice question 2 and 2, and a use that the API refuses does not end the run
- BLIM-AC6 (BLIM-B7, BLIM-B8): A text message ends at 300 seconds of work and a voice question at 120, and the time spent waiting for its turn is not counted
- BLIM-AC7 (BLIM-B10): A run whose time is up, one that no closing request fits and one whose closing request gives no words are replied to with a failure that says it could not finish and no part of an answer
- BLIM-AC8 (BLIM-B11): Of four messages of four conversations sent at once, three are worked on and the fourth begins when one of them ends
- BLIM-AC9 (BLIM-B12, BLIM-B13): At the held prices, with every request billed at the most it can cost and no PDF read, no text message costs more than 1.06 dollars and no voice question more than 0.34, and each is still answered by a closing request; a voice question that searched twice and then asks for the tram is answered with its times
- BLIM-AC10 (BLIM-B14, BLIM-B15): A request of a text message that would send more than 50,000 input tokens is replaced by a closing request, or not sent when it is the first, and a voice question whose first request would send more than 16,000 asks no model
- BLIM-AC11 (BLIM-B16, BLIM-B17): Every model request of a text message allows at most 8,000 output tokens, and every one of a voice question at most 4,000
- BLIM-AC12 (BLIM-B18, BLIM-B19): Page reading is limited to 5,000 tokens a page for a research task and 2,500 for a voice question
- BLIM-AC13 (BLIM-B20): With research tasks handed out at once, no two model requests of one message are under way at the same time
- BLIM-AC14 (BLIM-B21): A conversation whose memory would put a request over its bound is sent a shortened memory and is answered, also after a message that was too long
- BLIM-AC15 (BLIM-B22): With a model that has no held price no request goes to the Claude API, the reply holds a failure, and a due reminder is still sent
- BLIM-AC16 (BLIM-B9, BLIM-B23, BLIM-B24): A closing request offers the same tools with none allowed, so that the thinking of the run stays valid, asks for an answer that says what was not checked unless a web use is still open, allows at most 4,000 output tokens as text and 2,000 by voice, and takes the place of a request due in the last 60 seconds of a text message or 30 of a voice question
- BLIM-AC17 (BLIM-B9): A closing request behind a reply with a web search or a page read still open holds no message behind that reply but the results of the brain's own tools, and a test's stand-in for the API refuses it otherwise, as the real one does
- BLIM-AC18 (BLIM-B25): The reply of a run answered by a closing request says that a limit was reached, by voice in `spoken` too, and no other reply says so
