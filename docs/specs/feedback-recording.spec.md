# Feedback recording

## Purpose

Feedback recording keeps what the judge and the person say about real answers: on each answer's trace in Phoenix, and in a *history* without words in the data folder, which the *history command* prints. A *result* is what a judge call about one quality of an answer gives, its verdict or `error`. A *thumb* is the mark of an answer (MARK-B14), with its verdict and reasons. An *annotation* is a named record that Phoenix holds on a trace.

## Depends on

- `answer-judging.spec.md`: a real answer, its `chosen_for` and the rejudging command
- `model-judge.spec.md`: the qualities, the score of a verdict and a call that fails
- `marked-answers.spec.md`: the kept answer, its trace id, its mark and the command `homespeaker marked`
- `answer-findings.spec.md`: a finding, how one goes and the command `homespeaker findings`
- `brain-tasks.spec.md`: what a background task's model is sent
- `agent-traces.spec.md`: the number of earlier exchanges that a trace gives
- `trace-store.spec.md`: how long Phoenix keeps a trace
- `text-agent.spec.md`: what is sent to Phoenix goes to it alone and follows no redirect
- `settings.spec.md`: the data folder and `PHOENIX_API_KEY`
- Outside: Phoenix, which holds the annotations
- Outside: the system clock

## Does not own

- Which answers are judged, what the judge gets and the limits: `answer-judging.spec.md`
- That no word of a judged or recorded answer is in a log line above DEBUG, an issue or the daily message: `brain-privacy.spec.md`
- When a trace is deleted and who may read it: `trace-store.spec.md`
- How a trace is sent and what it holds: `agent-traces.spec.md`

## Behaviours

### FREC-B1 A result is recorded on the answer's trace

WHEN a quality of a real answer gets a result and the answer has a trace, the one that its kept answer names (MARK-B45) or that the rejudging command read it from, THE program SHALL record it on that trace as an annotation of kind `LLM` named for the quality, with the label and score (JUDGE-B28), any explanation, the judge model, the prompt version and the `chosen_for` of the judging (`answer-judging.spec.md`).

- GIVEN a judged answer with a trace WHEN its results are recorded THEN the trace holds `helpful`, `grounded` and `tone`, each of kind `LLM`
- GIVEN an answer whose kept trace id is null WHEN its results come THEN nothing of them is sent to Phoenix
- GIVEN an answer that the rejudging command read from its trace WHEN its results come THEN they are on that trace

### FREC-B2 A failed call is recorded as an error

WHEN a judge call about a quality of a real answer fails or runs out of time THE program SHALL record that quality's result as `error`, never as a verdict.

- GIVEN a call about `tone` that gets no reply WHEN it is recorded THEN `tone` says `error` and has no score

### FREC-B3 The results of another judge stay

WHEN a quality of an answer gets a result from another judge model or prompt version than the results on the answer's trace THE program SHALL keep those results beside the new one.

- GIVEN `helpful` judged `pass` by one model WHEN the rejudging command judges it with another THEN the trace holds both results

### FREC-B4 A result says that the judge had fewer earlier exchanges

WHEN the brain records a result of an answer for which the assistant was given more earlier exchanges than the judge (MARK-B46) THE brain SHALL record with it, on the trace and in the history, that the judge had fewer.

- GIVEN a spoken question that came with two earlier exchanges, both held in its kept answer, WHEN it is judged THEN no result says that the judge had fewer
- GIVEN a question on Telegram for which the assistant was given two earlier exchanges and the kept answer holds one WHEN it is judged THEN each result says that the judge had fewer

### FREC-B5 A result of the rejudging command says when the judge had fewer

WHEN the rejudging command records a result THE command SHALL record with it, on the trace and in the history, that the judge had fewer earlier exchanges than the assistant, where the number of earlier exchanges that the answer's trace gives (TRACE-B22) is above 0 or is missing, a background task's answer (BTASK-B7) apart.

- GIVEN an answer of a background task, whose model is given no earlier exchange (BTASK-B7), WHEN the command judges it THEN its results do not say so
- GIVEN a trace that gives 0 earlier exchanges WHEN the command judges its answer THEN its results do not say so
- GIVEN a trace that gives 2 and a trace that gives no number WHEN the command judges their answers THEN the results of both say that the judge had fewer

### FREC-B6 A thumb is recorded on the trace

WHEN a person marks a real answer whose trace id is held THE brain SHALL record on that trace an annotation `thumb` of kind `HUMAN` with the mark's verdict and reasons (MARK-B14, MARK-B15).

- GIVEN a thumbs-down with two reasons WHEN it is recorded THEN `thumb` holds `bad` and both reasons
- GIVEN a thumbs-up WHEN it is recorded THEN `thumb` holds `good` and no reason

### FREC-B7 A changed thumb replaces the old one

WHEN the verdict or the reasons of a mark change THE brain SHALL replace the answer's `thumb` annotation with one that holds them.

- GIVEN an answer whose `thumb` says `bad` WHEN it is marked good THEN the trace holds one `thumb`, which says `good`

### FREC-B8 A mark that goes takes its annotation

WHEN a mark is taken back, or deleted with `homespeaker marked delete`, THE brain SHALL remove the answer's `thumb` annotation from its trace and no other annotation.

- GIVEN a judged answer with a `thumb` WHEN its mark is taken back THEN the trace holds no `thumb` and keeps the judge's results
- GIVEN two marked answers WHEN `homespeaker marked delete --all` runs THEN neither trace holds a `thumb`

### FREC-B9 A finding is recorded on the trace

WHEN a reading keeps a finding about a real answer whose trace id is held THE brain SHALL record on that trace an annotation `reaction` of kind `LLM` with the finding's verdict, kind of sign and sentence on the conversation.

- GIVEN a finding `bad` of the kind `corrected` WHEN it is recorded THEN `reaction` holds `bad`, `corrected` and the sentence

### FREC-B10 A finding that the owner deletes takes its annotation

WHEN the owner deletes a finding with `homespeaker findings delete`, with an id or with `--all`, THE brain SHALL remove the answer's `reaction` annotation from its trace.

- GIVEN an answer with a `thumb` and a `reaction` WHEN its finding is deleted THEN the trace holds no `reaction` and keeps the `thumb`

### FREC-B11 A finding that ages out keeps its annotation

WHEN a finding is deleted because of its age (FIND-B8) or by a start with `SPEAKER_CASE_DAYS=0` (FIND-B10) THE brain SHALL leave its `reaction` annotation on the trace.

- GIVEN a finding read 31 days ago on an unmarked answer WHEN the answer is deleted THEN the trace keeps `reaction` until the trace itself is deleted

### FREC-B12 Recording is retried until it succeeds

WHEN a recording or a removal fails because Phoenix cannot be reached or does not have the trace yet THE brain SHALL retry it with growing pauses until it succeeds or the trace is old enough to have been deleted (TRC-B16).

- GIVEN a Phoenix that was down for an hour WHEN it is back THEN everything that was to be recorded or removed in that hour reaches it
- GIVEN a result whose trace has not arrived WHEN the trace arrives THEN the result is recorded on it
- GIVEN a recording for a trace of 40 days WHEN it keeps failing THEN the brain drops it

### FREC-B13 What waits survives a restart

WHEN the brain starts THE brain SHALL retry every recording and removal that was waiting when it stopped.

- GIVEN a recording that failed WHEN the brain is restarted and Phoenix can be reached THEN it is recorded

### FREC-B14 An outage is warned about once

WHEN Phoenix cannot be reached while the brain has something to record or remove THE brain SHALL log, for the whole of that outage, one warning that holds no word of an answer.

- GIVEN a Phoenix that is down for a day with many records waiting WHEN the brain runs THEN one warning is logged
- GIVEN Phoenix back and then down a second time WHEN the brain records THEN a second warning is logged

### FREC-B15 Without a key nothing goes to Phoenix

WHEN `PHOENIX_API_KEY` is not set THE program SHALL send Phoenix nothing about a result, a thumb or a finding.

- GIVEN no key WHEN a real answer is judged and marked THEN no request reaches Phoenix and the history gets its lines

### FREC-B16 The key travels in the header alone

WHEN the program sends Phoenix anything about a result, a thumb or a finding THE program SHALL put `PHOENIX_API_KEY` in the authorization header and in no other part of the request.

- GIVEN a recording WHEN its request is read THEN the key is in the authorization header, not in the address or the body
- GIVEN a Phoenix that answers with a redirect WHEN something is recorded THEN the redirect is not followed (AGT-B50)

### FREC-B17 No annotation holds a number of a person

WHEN the program records on a trace THE program SHALL put no account number and no chat number into the annotation.

- GIVEN a thumb pressed by an approved account WHEN its annotation is read THEN it holds no number of the account or the chat

### FREC-B18 The history gets a line for each result, thumb and finding

WHEN a quality of a real answer gets a result, a finding about a real answer is kept, or a real answer that has no mark is marked, THE program SHALL add one line to the history in the data folder (CFG-B2).

- GIVEN a judged answer WHEN its three results come THEN the history holds three lines for them
- GIVEN an answer without a trace id WHEN its thumbs-down is pressed THEN the history gets a line

### FREC-B19 A line says what and why

WHEN a line is added to the history THE program SHALL give it, each where there is one, the answer's time (`asked_at`) and way in, the name (the quality, `thumb` or `reaction`), the verdict, the reasons or kind of sign, `chosen_for`, the judge model and prompt version, and the answer's prompt versions and models.

- GIVEN a result about `helpful` of an answer chosen at random WHEN its line is read THEN it holds `helpful`, the verdict, `random`, the judge model and prompt version and the answer's prompts and models
- GIVEN the line of a finding WHEN it is read THEN it holds `reaction`, the verdict and the kind of sign

### FREC-B20 A line holds no words

WHEN a line is added to the history THE program SHALL put in it no word of a question, an answer or an explanation, no account number and no trace id.

- GIVEN a finding whose sentence quotes the question WHEN its line is added THEN it holds the kind of sign and no word of the sentence
- GIVEN a thumb WHEN its line is read THEN it holds no number of an account and no trace id

### FREC-B21 A changed mark adds a line

WHEN a mark is changed, taken back or deleted THE brain SHALL add a line to the history and leave the earlier lines as they were.

- GIVEN a thumb `bad` in the history WHEN the answer is marked good THEN the history holds both lines, the later one `good`

### FREC-B22 A deleted finding stays in the history

WHEN a finding is deleted, by the owner or because of its age, THE program SHALL keep its lines in the history.

- GIVEN a finding in the history WHEN `homespeaker findings delete` removes it THEN the history command counts it

### FREC-B23 A line is kept for a year

WHEN a line of the history is more than 365 days old THE brain SHALL delete it within the 24 hours that follow, while it runs.

- GIVEN a line of 366 days WHEN the brain has run for a day THEN it is gone
- GIVEN a line of 364 days WHEN the brain runs THEN it is kept

### FREC-B24 The history command prints the share of good random answers

WHEN the history command is run for a chosen time THE command SHALL print, for each version of a prompt that the answers carried, each quality and each judge model with its prompt version, the share of `pass` among the `pass` and `fail` results of that time's `random` answers, with how many these are.

- GIVEN 30 random answers, 24 `pass` and 6 `fail` for `helpful` WHEN the command runs THEN it prints 80 per cent of 30
- GIVEN further answers chosen for a bad sign, all of them `fail`, WHEN it runs THEN the share is the same

### FREC-B25 Unknown and error are counted apart

WHEN the history command counts the results of a quality THE command SHALL count its `unknown` and `error` results apart from the share.

- GIVEN 20 results of `pass` or `fail`, 3 `unknown` and 2 `error` WHEN the command runs THEN the share rests on 20, and it prints 3 and 2

### FREC-B26 Fewer than 20 answers give no share

WHEN a share would rest on fewer than 20 results of `pass` or `fail` THE command SHALL print `not enough yet` in its place.

- GIVEN 19 such results WHEN the command runs THEN it prints `not enough yet`
- GIVEN 20 such results WHEN the command runs THEN it prints the share

### FREC-B27 A share says how many answers had fewer earlier exchanges

WHEN the history command prints a share THE command SHALL print how many of its answers were judged without all earlier exchanges.

- GIVEN a share of 25 answers, 4 of whose results say that the judge had fewer WHEN it is printed THEN it names 4

### FREC-B28 The history command prints thumbs and findings

WHEN the history command is run for a chosen time THE command SHALL print, for each prompt version of the answers, the numbers of `good` and `bad` thumbs and of `good` and `bad` findings of that time's answers, counting only the latest thumb of each answer.

- GIVEN an answer whose thumb changed from `bad` to `good` WHEN the command runs THEN it counts one `good` thumb
- GIVEN an answer whose mark was taken back WHEN the command runs THEN it counts no thumb for it

### FREC-B29 The setup guide says what is recorded

WHEN the owner reads the setup guide THE guide SHALL say what is recorded of a result, a thumb and a finding, on the traces and in the history, and how long each keeps it.

- GIVEN the setup guide WHEN its part on judging is read THEN it says that annotations go with their trace and lines of the history after a year

### FREC-B30 What was there before recording began is left out

WHEN the brain starts to record on a data folder for the first time THE brain SHALL record no mark and no finding that the folder holds by then.

- GIVEN a kept thumbs-up from before the brain first recorded WHEN the brain starts THEN neither Phoenix nor the history gets it
- GIVEN that answer WHEN its mark is changed afterwards THEN the change is recorded

### FREC-B31 Recording holds nothing up

WHEN the brain is recording or removing something on a trace THE programs SHALL answer questions, take spoken turns and handle button presses without waiting for Phoenix.

- GIVEN a Phoenix that answers no request WHEN the brain records a thumb and meanwhile a question is sent, a spoken turn is taken and a button is pressed THEN each is handled without waiting for Phoenix

## Acceptance criteria

- FREC-AC1 (FREC-B1, FREC-B3): Each of the three qualities is on the answer's trace, of kind `LLM`, with verdict, explanation, judge model, prompt version and `chosen_for`, and the results of another judge or prompt version stay beside it
- FREC-AC2 (FREC-B2): A call that failed or ran out of time is recorded as `error` and never as a pass
- FREC-AC3 (FREC-B4, FREC-B5): Where the assistant was given more earlier exchanges than the judge, the annotation and the history line of each result say so without words, and for a result of the rejudging command wherever its trace gives a number of earlier exchanges above 0 or none, and not where it gives 0
- FREC-AC4 (FREC-B6, FREC-B7, FREC-B8): A thumb is on the trace as `thumb`, of kind `HUMAN`, with its verdict and reasons, a changed one replaces it and a mark that is taken back or deleted takes its annotation with it
- FREC-AC5 (FREC-B9, FREC-B10, FREC-B11): A finding is on the trace as `reaction`, of kind `LLM`, with its verdict, kind of sign and sentence, which goes when the owner deletes the finding and stays when the finding only ages out
- FREC-AC6 (FREC-B12, FREC-B13, FREC-B14): While Phoenix cannot be reached or lacks a trace, recording and removing are retried with growing pauses, also after a restart, until they succeed or the trace would be deleted by age, with one warning without words for each outage
- FREC-AC7 (FREC-B15): Without `PHOENIX_API_KEY` nothing is sent to Phoenix and the history is written
- FREC-AC8 (FREC-B16): The Phoenix key is sent in the authorization header only and a redirect is not followed
- FREC-AC9 (FREC-B17): No annotation holds an account or chat number
- FREC-AC10 (FREC-B18, FREC-B19, FREC-B21, FREC-B22): The history gets one line for each judged quality, thumb and finding, with time, way in, name, verdict, reasons or kind of sign, `chosen_for`, judge model, prompt version and the answer's prompt versions and models, and a deleted finding stays in it
- FREC-AC11 (FREC-B20): No line holds a word of a question, answer or explanation, an account number or a trace id
- FREC-AC12 (FREC-B23): Lines older than a year are deleted
- FREC-AC13 (FREC-B24, FREC-B25, FREC-B26, FREC-B27): The history command prints for a chosen time and each prompt version the share of passes of the random answers with its count and how many of them were judged without all earlier exchanges, and `not enough yet` under 20
- FREC-AC14 (FREC-B28): The history command prints the thumbs and the findings of the chosen time for each prompt version
- FREC-AC15 (FREC-B29): The setup guide says what is recorded where and for how long
- FREC-AC16 (FREC-B30): Marks and findings that the data folder held before the brain first recorded are neither sent to Phoenix nor written to the history
- FREC-AC17 (FREC-B31): No answer, spoken turn or button press waits for Phoenix while the brain records or removes
