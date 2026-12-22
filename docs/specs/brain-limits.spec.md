# Brain limits

## Purpose

How much one message to the brain may use, and how many messages it works on at once. A model request is one request sent to the model: the continuation of a paused reply and a request for a summary are requests of their own. A research task is one task that a text message's model hands to the researcher.

## Depends on

- `brain.spec.md`: the researcher that a text message's model hands tasks to
- `brain-client.spec.md`: the reply to a failed run
- Outside: the Claude API, which applies the use limit of web search and page reading to a whole turn

## Does not own

- What is recorded and traced of a run that reached a limit: `brain-records.spec.md`
- What a later message is told of such a run: `brain.spec.md`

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

WHEN a run would pass one of its limits (BLIM-B1 to BLIM-B8) THE brain SHALL end the whole run, with no further model request, also when the limit is a research task's.

- GIVEN a research task that needs a seventh request WHEN that happens THEN the message's run ends and no answer is made from the other tasks

### BLIM-B10 The reply says that it could not finish

WHEN a run ends at a limit THE brain SHALL reply that it could not finish, with a `failure` (BASK-B9) and no part of an answer.

- GIVEN a text message at a limit WHEN it is replied to THEN `text` says it could not finish and `failure` holds a stage and a kind
- GIVEN a voice question at a limit WHEN it is replied to THEN `spoken` says it could not finish

### BLIM-B11 Three messages at a time

WHEN a message arrives while three others are being worked on THE brain SHALL begin it only when one of them has ended.

- GIVEN three messages of three conversations at work WHEN a fourth arrives THEN no model is asked about it until one of them has ended
- GIVEN two at work WHEN a third arrives THEN it is begun at once

## Acceptance criteria

- BLIM-AC1 (BLIM-B1): A text message whose model keeps asking for tools sends 12 requests outside research tasks and no more, a summary's counted
- BLIM-AC2 (BLIM-B2): A fourth research task of one message does not run and ends the run
- BLIM-AC3 (BLIM-B3, BLIM-B9): A research task that needs a seventh request, a continuation counted, ends the whole run with no further request
- BLIM-AC4 (BLIM-B4): A voice question whose model keeps asking for tools sends 5 requests and no more
- BLIM-AC5 (BLIM-B5, BLIM-B6): The web tools of a research task and of a voice question allow 4 searches and 3 page reads, and an answer of the API that a limit was passed ends the run
- BLIM-AC6 (BLIM-B7, BLIM-B8): A text message ends at 300 seconds of work and a voice question at 120, and the time spent waiting for its turn is not counted
- BLIM-AC7 (BLIM-B10): A run at each limit gives a reply that says it could not finish, with a failure and no part of an answer
- BLIM-AC8 (BLIM-B11): Of four messages of four conversations sent at once, three are worked on and the fourth begins when one of them ends
