# Spoken hand-over

## Purpose

A spoken question whose answer needs information that the text agent does not surely have is handed to the brain, and the voice gateway speaks what the brain replies. The text agent's model hands a question over by asking for the tool `ask_smart_agent`, a hand-over tool (AGT-B54). A question is handed over when the agent's turn ends at that tool while the spoken turn is still under way, and such a spoken turn is a handed-over turn. The reply is what the brain's client returns for the question. The brain cannot be reached when no connection to it can be made, the connection breaks before its reply (BASK-B8), or its reply says that it cannot be reached (BASK-B17). A hand-over fails when its reply names a failure, that of a brain that cannot be reached included (BASK-B8, BASK-B9); a failed hand-over does not by itself make the spoken turn a failed one (TURN-B12). The record of a spoken turn is what the gateway keeps of the turn for other parts of `homespeaker` to read once it has ended.

## Depends on

- `voice-turn.spec.md`: the spoken turn, its 20 seconds and apology, its end and its trace
- `text-agent.spec.md`: the agent's turn, the tools that a program adds, the hand-over tool that ends a turn and the earlier exchanges
- `text-agent-instructions.spec.md`: the lines that a program adds to a turn's instructions
- `brain-client.spec.md`: asking the brain, `wait_seconds`, pending and failed replies and cancelling
- `brain.spec.md`: that the brain works on two voice questions at a time
- `agent-traces.spec.md`: the trace context, the session name and the trace that the turn and the run make together
- `brain-records.spec.md`: the answer on a run's own entry
- Outside: the device, which speaks ESPHome's native API

## Does not own

- What the brain does with a voice question, its tools and its limits: `brain.spec.md`
- Which turns are remembered, the 20 seconds that a turn has and which words are logged: `voice-turn.spec.md`
- The journal entry of a handed-over turn: `question-journal.spec.md`
- What an evaluation does when its model asks for the hand-over: `agent-evaluation.spec.md`
- What the brain journals and traces of its own run: `brain-records.spec.md`

## Behaviours

### HAND-B1 The gateway offers the hand-over tool

WHEN the voice gateway asks the text agent about a transcript, but for the second asking of HAND-B15, THE gateway SHALL give the agent's turn the tool `ask_smart_agent`, which takes no argument, as a hand-over tool.

- GIVEN a spoken question WHEN the gateway has the agent answer it THEN the model is offered the agent's own tools and `ask_smart_agent`, which has no argument (AGT-B8)
- GIVEN a previous question for which the brain could not be reached WHEN the next question is asked THEN the model is offered `ask_smart_agent`

### HAND-B2 The tool says what it is

WHEN the model is offered `ask_smart_agent` THE gateway SHALL give the tool a description that says it looks something up on the web with a slower and more thorough assistant, is slow and costly and gives its answer to the person directly.

- GIVEN a spoken question WHEN the model is offered the tool THEN the description says that the tool's answer goes to the person

### HAND-B3 The tool is for what the model does not surely know

WHEN the model is offered `ask_smart_agent` THE gateway SHALL give the tool a description that says to use it, instead of answering that something is not known or cannot be looked up, when the answer needs information that the model does not surely know or that may have changed since the model was trained.

- GIVEN the description WHEN it is read THEN it gives as examples news, opening hours, prices, results, events, traffic, who holds an office now, someone's age, a product, a search and a comparison

### HAND-B4 The tool is not for the other tools' questions or for doing things

WHEN the model is offered `ask_smart_agent` THE gateway SHALL give the tool a description that says not to use it for what the other tools answer, for general knowledge, advice, ideas, sums or small talk, or for doing something, such as music, lights, timers, reminders, messages, mail or a calendar.

- GIVEN the description WHEN it is read THEN it says that the tool cannot play music or set a timer

### HAND-B5 The gateway's instructions ask for the hand-over

WHEN the voice gateway asks the text agent about a transcript, but for the second asking of HAND-B15, THE gateway SHALL give the agent's turn an instruction line that says to call `ask_smart_agent` for information not surely known or maybe changed since training, and never to say that something is unknown, cannot be looked up or is out of reach before calling it.

- GIVEN a spoken question WHEN the model is asked THEN its instructions end with that line (AGT-B5)
- GIVEN a previous question for which the brain could not be reached WHEN the next question is asked THEN the instructions of its model calls end with that line

### HAND-B6 Only the gateway offers the hand-over

WHEN `homespeaker ask` or `homespeaker voice-check` has the text agent answer a question THE program SHALL give the agent neither the hand-over tool nor the line of HAND-B5.

- GIVEN `homespeaker ask` WHEN the model is asked THEN it is offered no `ask_smart_agent` and its instructions do not name it
- GIVEN a recording with a question about today's news WHEN `voice-check` runs on it THEN no brain is asked

### HAND-B7 The brain is asked once, with what the text agent was given

WHEN a question is handed over THE gateway SHALL ask the brain once, with the transcript as `text`, `voice` as `source`, the earlier exchanges that the agent's turn was given as `earlier` and a `conversation` name that is the same for every turn (BASK-B1).

- GIVEN a question handed over after two remembered exchanges WHEN the brain is asked THEN it receives the transcript and those two exchanges, one time
- GIVEN two handed-over questions WHEN the brain receives them THEN both name the same conversation

### HAND-B8 The brain has twelve seconds, or what the turn has left

WHEN the gateway asks the brain THE gateway SHALL give it as `wait_seconds` (BASK-B3) 12 seconds, or fewer when 12 would not let the reply's audio begin within the 20 seconds of TURN-B12.

- GIVEN a question handed over with 17 of the 20 seconds left WHEN the brain is asked THEN its wait is 12 seconds
- GIVEN a question handed over with 8 seconds left WHEN the brain is asked THEN its wait is shorter than 8 seconds

### HAND-B9 The gateway says that it is looking

WHEN a question is handed over THE gateway SHALL send the device the audio of `Let me check.`, made when the gateway started, without waiting for the brain's reply.

- GIVEN a brain that takes 8 seconds WHEN a question is handed over THEN the device plays `Let me check.` while the brain works
- GIVEN a text-to-speech that has stopped working since the gateway started WHEN a question is handed over THEN the device still plays `Let me check.`

### HAND-B10 The words delay no question

WHEN a question is handed over THE gateway SHALL ask the brain without waiting for any audio of `Let me check.` to be sent or played.

- GIVEN words that take a second to be played WHEN a question is handed over THEN the brain receives the question before they have ended

### HAND-B11 Only a handed-over question is told so

WHEN the question of a spoken turn is not handed over THE gateway SHALL send the device no audio of `Let me check.`.

- GIVEN a question about the time WHEN the text agent answers it THEN the device plays that answer and nothing before it

### HAND-B12 What follows the words waits for their end

WHEN the gateway speaks the reply, the answer of HAND-B15 or the apology in a handed-over turn THE gateway SHALL send that audio only after the whole of `Let me check.`.

- GIVEN a brain that replies at once WHEN a question is handed over THEN the device plays `Let me check.` to its end and only then the reply

### HAND-B24 What is ready follows the words with no silence

WHEN the audio of the reply, of the answer of HAND-B15 or of the apology is ready before `Let me check.` has been sent to its end THE gateway SHALL have the device play it right after those words, with no silence between the two.

- GIVEN a brain that replies at once WHEN `Let me check.` ends THEN the reply's audio follows without a pause
- GIVEN a brain that replies 8 seconds later WHEN the reply arrives THEN its audio is sent as soon as it is made

### HAND-B13 The reply's spoken words are spoken as they are

WHEN the reply to a handed-over question arrives that is not pending and does not say that the brain cannot be reached THE gateway SHALL speak the reply's `spoken` on the device, unchanged and whole.

- GIVEN a reply with a `spoken` of 40 words and a longer `text` WHEN it arrives THEN the device plays all 40 words and not the `text`
- GIVEN a brain still at work on two earlier questions by voice (BRAIN-B23) WHEN another is handed over THEN the sentence saying so is spoken
- GIVEN a reply saying that the brain could not answer (BASK-B9) WHEN it arrives THEN that sentence is spoken

### HAND-B14 A pending reply is told and nothing more

WHEN the reply to a handed-over question is pending (BASK-B3) THE gateway SHALL speak the reply's `spoken`, or its `text` when `spoken` is empty, as the last thing that the device plays for that question.

- GIVEN a pending reply WHEN it arrives THEN the device plays what it says about the delay and the turn ends
- GIVEN a pending reply whose run ends a minute later WHEN the brain sends the result (BASK-B4) THEN the device speaks nothing of it

### HAND-B15 A brain that cannot be reached leaves the text agent to answer

WHEN the brain cannot be reached for a handed-over question THE gateway SHALL ask the text agent about that transcript a second time, with the same earlier exchanges and with neither the hand-over tool nor the line of HAND-B5.

- GIVEN no brain running WHEN a question about today's news is asked THEN the text agent's answer to it is spoken and no apology
- GIVEN a brain whose service stops while it works on a question WHEN the connection breaks THEN the text agent is asked about the transcript without the tool
- GIVEN a question that was answered in this second way WHEN the next question is asked THEN the agent is given the tool and the line (HAND-B1, HAND-B5)

### HAND-B16 A brain that cannot be reached is logged

WHEN the brain cannot be reached for a handed-over question THE gateway SHALL log a warning that names the stage and the kind of the failure and holds no word of the question (TURN-B20).

- GIVEN no brain running and `SPEAKER_LOG_LEVEL=INFO` WHEN a question is handed over THEN one warning names the stage and the kind, and no line holds a word of the question

### HAND-B17 An ended turn cancels the question

WHEN a spoken turn ends before the brain's reply to its question has arrived THE gateway SHALL cancel the question to the brain (BASK-B6).

- GIVEN a turn waiting for the brain WHEN "Hey Jarvis" is said THEN the brain's run is stopped and nothing of its answer is spoken (TURN-B15)
- GIVEN a brain that sends no reply at all WHEN the 20 seconds of TURN-B12 are over THEN the apology is spoken and the question is cancelled
- GIVEN a turn whose reply was pending WHEN a wake word ends it THEN the brain's run goes on (BASK-B6)

### HAND-B18 An ended turn asks the brain nothing

WHEN the text agent's turn ends at the hand-over tool after the spoken turn has ended THE gateway SHALL ask the brain nothing.

- GIVEN a spoken turn that a wake word ends while the text agent's model is at work WHEN that model then asks for the hand-over THEN no brain is asked

### HAND-B19 The turn records what became of the hand-over

WHEN a question is handed over THE gateway SHALL keep in the turn's record, for other parts of `homespeaker` to read, that it was handed over, whether its reply was pending and whether the hand-over failed, with no word of the question or the answer.

- GIVEN a reply that names a failure WHEN the turn has ended THEN its record says that the question was handed over, the reply not pending and the hand-over failed
- GIVEN a pending reply WHEN the turn has ended THEN its record says that the question was handed over, the reply pending and the hand-over not failed
- GIVEN no brain running and an answer of the text agent WHEN the turn has ended THEN its record says that the question was handed over and the hand-over failed, while the spoken turn did not fail

### HAND-B20 How a hand-over ended is logged

WHEN the gateway has the reply to a handed-over question, or has cancelled the question, THE gateway SHALL log one line at INFO level that says it was handed over, how long the brain was waited for and whether the hand-over ended answered, pending, failed or cancelled, with no word of the question or the answer.

- GIVEN `SPEAKER_LOG_LEVEL=INFO` WHEN a handed-over question is answered THEN one line says so, with the time, and no line quotes the question or the reply
- GIVEN a wake word while the brain works WHEN the turn ends THEN the line says cancelled

### HAND-B21 The gateway's part of a handed-over turn's trace is the text agent's work

WHEN the gateway has a handed-over turn traced (TURN-B21) THE gateway SHALL give the trace the question, every model call and tool call that the text agent made for it and any answer that the agent gave, and no word of the brain's reply.

- GIVEN `PHOENIX_API_KEY` set WHEN the brain answers a question THEN what the gateway sends holds the question and the call of `ask_smart_agent`, and no answer
- GIVEN that answered question WHEN its whole trace is read THEN the brain's answer is on the run's own entry (BREC-B29) and on no entry that the gateway sent
- GIVEN both keys set and no brain running WHEN a question is handed over and then answered by the text agent THEN one trace holds the model calls of both askings and that answer

### HAND-B25 The brain is told where the turn's trace is

WHEN a question is handed over while `PHOENIX_API_KEY` is set THE gateway SHALL give the brain with it a trace context (`agent-traces.spec.md`) that names the turn's trace and in it the entry of the call of `ask_smart_agent` that handed the question over.

- GIVEN the key set WHEN a question is handed over THEN the brain gets a trace context that names the trace which the gateway sends later for this turn, and in it the entry of that call
- GIVEN two handed-over questions one after the other WHEN the brain receives them THEN their trace contexts name two different traces

### HAND-B26 The brain is told the conversation's session

WHEN a question is handed over while `PHOENIX_API_KEY` is set THE gateway SHALL give the brain with it the session name of the turn's spoken conversation (TRACE-B8).

- GIVEN two handed-over questions of one spoken conversation WHEN the brain receives them THEN both come with the same session name
- GIVEN a handed-over question asked after the quiet time WHEN the brain receives it THEN it comes with another session name than the one before

### HAND-B22 The documents say what is handed over

WHEN `README.md`, or a guide of the repository that describes how the speaker answers, is read THE repository SHALL say in it which spoken questions are handed to the brain, that the text of such a question then goes to the brain and to web searches, and what a hand-over costs.

- GIVEN `README.md` WHEN its account of the voice gateway is read THEN it says that questions needing current information are handed over, that their text goes to the brain and to the web, and what that costs beside an answer of the text agent

### HAND-B23 The cost that the journal's sum leaves out is documented

WHEN a document of HAND-B22 describes what the speaker's questions cost THE repository SHALL say in it that the sum added up from the journal leaves out the text agent's model calls of a question whose reply was pending or that was cancelled while the brain worked on it.

- GIVEN the document that describes the costs WHEN it is read THEN it says that those calls are missing from the sum

## Acceptance criteria

- HAND-AC1 (HAND-B1, HAND-B2, HAND-B3, HAND-B4): The model calls of the first asking about a spoken question offer `ask_smart_agent` with no argument and a description that says what it is, when to use it and when not to
- HAND-AC2 (HAND-B5): The instructions of the model calls of the first asking about a spoken question end with the line that asks for the hand-over
- HAND-AC3 (HAND-B6): `homespeaker ask` and `voice-check` offer no `ask_smart_agent`, send no line about it and ask no brain
- HAND-AC4 (HAND-B7): A handed-over question reaches the brain once, with the transcript, the source `voice`, the earlier exchanges of the agent's turn and a conversation name that is the same for every turn
- HAND-AC5 (HAND-B8): The brain is given a wait of 12 seconds, and a shorter one that ends before the 20 seconds do when less than that is left
- HAND-AC6 (HAND-B9, HAND-B10): `Let me check.` is sent from audio made at the start, without waiting for the brain, and the brain receives the question without waiting for the words
- HAND-AC7 (HAND-B11): A question that the text agent answers itself brings no `Let me check.`
- HAND-AC8 (HAND-B12, HAND-B24): The audio that follows `Let me check.` begins only after its end, and with no silence between them when it is ready by then
- HAND-AC9 (HAND-B13): The `spoken` of an answered reply and of one that names a failure is spoken unchanged and whole, also the sentence that the brain is still at work on an earlier question
- HAND-AC10 (HAND-B14): A pending reply is spoken as its `spoken`, or its `text` when `spoken` is empty, and nothing of the later result is spoken
- HAND-AC11 (HAND-B1, HAND-B5, HAND-B15): With no brain running, with a connection that breaks before the reply or with a reply that says the brain cannot be reached, the text agent answers the transcript without the tool and its line and that answer is spoken, and the next question is given both
- HAND-AC12 (HAND-B16): With no brain running, one warning names the stage and the kind, and no log line at INFO or above holds a word of the question
- HAND-AC13 (HAND-B17): A turn that a wake word, a stop request, a lost connection or the apology ends before the reply cancels the question, and a wake word after a pending reply leaves the brain's run going
- HAND-AC14 (HAND-B18): A turn that ends before the text agent asks for the hand-over asks no brain
- HAND-AC15 (HAND-B19): The record of an answered, a pending and a failed hand-over says that the question was handed over, whether the reply was pending and whether the hand-over failed, a brain that cannot be reached counting as a failed hand-over, and holds no word of the question or the answer
- HAND-AC16 (HAND-B20): An answered, a pending, a failed and a cancelled hand-over each leave one INFO line with the duration and the outcome, and no line holds a word of the question or the answer
- HAND-AC17 (HAND-B21): What the gateway gives the trace of a handed-over turn holds the question and the text agent's calls and no word of the brain's reply, and one trace holds both askings when the brain cannot be reached
- HAND-AC20 (HAND-B25): With `PHOENIX_API_KEY` set, the trace context that the brain gets with a handed-over question names the trace that the gateway sends for the turn and in it the entry of the call of `ask_smart_agent`
- HAND-AC21 (HAND-B26): With `PHOENIX_API_KEY` set, the session name that the brain gets with a handed-over question is the one that the turn's own entry holds
- HAND-AC18 (HAND-B22): `README.md` and the guides that describe the speaker's answers say what is handed over, where its text goes and what it costs
- HAND-AC19 (HAND-B23): The documents that describe the costs say that the journal's sum leaves out the text agent's calls of pending and cancelled questions
