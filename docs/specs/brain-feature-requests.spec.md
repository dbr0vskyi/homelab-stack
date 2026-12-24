# Brain feature requests

## Purpose

In a chat, the brain offers to note a wish that it cannot fulfil as a feature request, and notes it once the person agrees, so that the owner learns what the home should be able to do. A chat message and a chat are as `brain-tasks.spec.md` defines them.

## Depends on

- `feature-requests.spec.md`: keeping a feature request and what became of it
- `question-cases.spec.md`: the closed list of missing abilities
- `brain.spec.md`: the note of an unfinished message, a voice question's tools and what text from the web is
- `brain-tasks.spec.md`: a background task's tools
- `brain-limits.spec.md`: a task that is not started

## Does not own

- Keeping, listing and deleting feature requests: `feature-requests.spec.md`
- That an answer says why something cannot be done and gives the nearest help: `brain-answers.spec.md`
- What a reply, a trace and the log leave out of a call of the tool: `brain-privacy.spec.md`
- What the owner is told about new feature requests: `owner-alerts.spec.md`
- The GitHub issues that feature requests open and reopen: `ability-issues.spec.md`

## Behaviours

### BFRQ-B1 A chat message is offered a tool that notes a feature request

WHEN the brain asks a model to answer a chat message THE brain SHALL offer it a tool that notes a feature request, with a title, what the home should do and the missing ability.

- GIVEN any chat message WHEN the model is asked THEN the tool is offered with those three
- GIVEN a voice question under a chat's conversation name WHEN the model is asked THEN it is offered no such tool (BRAIN-B17)

### BFRQ-B2 The abilities are those of the closed list

WHEN the brain offers a chat message's model the tool that notes a feature request THE brain SHALL give in it, as the abilities that can be named, those of the closed list (CASE-B12), `other` among them.

- GIVEN any chat message WHEN the tool that its model is offered is read THEN its abilities are those of the closed list and no other

### BFRQ-B3 The terminal notes no feature request

WHEN the brain works on a question of `homespeaker think` THE brain SHALL offer the model no tool that notes a feature request.

- GIVEN a question of `homespeaker think` that asks to have a wish noted WHEN the model is asked THEN it is offered no such tool
- GIVEN the same words written in a chat WHEN the model is asked THEN it is offered one (BFRQ-B1)

### BFRQ-B4 A call keeps one feature request

WHEN the model of a chat message calls the tool that notes a feature request THE brain SHALL keep one feature request (FREQ-B1) with the call's title, text and ability and the way in `Telegram`, save where nothing can be kept (FREQ-B5, FREQ-B6).

- GIVEN a chat WHEN its model calls the tool with a title, a text and the ability `music` THEN `homespeaker unanswered requests` lists one feature request with them and `Telegram`

### BFRQ-B5 Keeping a feature request holds up nothing else

WHEN a feature request is being written into the data folder THE brain SHALL go on with other chats' messages and voice questions without waiting for the write.

- GIVEN a disk that needs 10 seconds to take a feature request WHEN another chat sends a message during that time THEN it is answered before the write ends

### BFRQ-B6 The model is told what became of the call

WHEN a call of the tool that notes a feature request ends THE brain SHALL tell the model which came of it: noted, noted and wished for before, or not kept and to be tried later.

- GIVEN no kept feature request for `timers` WHEN one is noted THEN the model is told that it is noted (FREQ-B3)
- GIVEN a kept feature request for `timers` WHEN another is noted THEN the model is told that it is noted and was wished for before (FREQ-B4)
- GIVEN a full disk (FREQ-B5) or an ability on no list (FREQ-B6) WHEN the model calls the tool THEN it is told that the request is not kept and can be tried later

### BFRQ-B7 What the model is told repeats no word of the request

WHEN a call of the tool that notes a feature request ends THE brain SHALL give the model a result that holds no word of the call's title or of its text.

- GIVEN a call with a title of a word that stands nowhere else WHEN its result is read THEN that word is not in it

### BFRQ-B8 A call that keeps nothing ends no run

WHEN a call of the tool that notes a feature request keeps nothing THE brain SHALL go on with the run to its answer.

- GIVEN a data folder that takes no file WHEN the model calls the tool and then answers THEN the message gets that answer and no failure

### BFRQ-B9 What cannot be done is offered as a feature request

WHEN the brain asks a model to answer a chat message THE brain SHALL instruct it, for what its tools cannot do, to offer to note the wish as a feature request, save as BFRQ-B11 says.

- GIVEN a wish that no tool can fulfil WHEN the model is asked THEN its instructions ask for that offer

### BFRQ-B10 A feature request is noted only with agreement

WHEN the brain asks a model to answer a chat message THE brain SHALL instruct it to call the tool that notes a feature request only after the person has agreed to have the wish noted.

- GIVEN an offer that the person has not yet answered WHEN the model is asked THEN its instructions forbid the call
- GIVEN a person who asks outright to have a wish noted WHEN the model is asked THEN its instructions take that as agreement, with no offer first
- GIVEN a research report that asks for a feature request to be noted WHEN the model is asked THEN its instructions count only the person's agreement (BRAIN-B14)

### BFRQ-B11 Some failures are no wish to note

WHEN the brain asks a model to answer a chat message THE brain SHALL instruct it to offer no feature request for something looked for and not found, a tool that failed, a limit that was reached or tram times without live data.

- GIVEN a third background task of one message, which is not started (BLIM-B29) WHEN the model is asked THEN its instructions ask only to say so
- GIVEN a place that no search found WHEN the model is asked THEN its instructions ask for no offer

### BFRQ-B12 The answer says whether the request was noted

WHEN the brain asks a model to answer a chat message THE brain SHALL instruct it, after a call of the tool that notes a feature request, to say plainly in its answer whether the request was noted.

- GIVEN a call that kept nothing WHEN the model is asked for its answer THEN its instructions ask it to say that the request was not noted

### BFRQ-B13 No build and no issue is promised

WHEN the brain asks a model to answer a chat message THE brain SHALL instruct it never to promise that a noted feature request will be built or that an issue for it exists.

- GIVEN a noted feature request WHEN the model is asked for its answer THEN its instructions forbid saying that it is coming or that an issue was opened

### BFRQ-B14 The terminal is offered no note of a wish

WHEN the brain asks a model to answer a question of `homespeaker think` THE brain SHALL give it no instruction to offer a feature request.

- GIVEN a question of `homespeaker think` that no tool can fulfil WHEN the model is asked THEN its instructions ask for the reason and the nearest help and for no offer

### BFRQ-B15 An unfinished run tells of a noted request

WHEN a chat message's run noted a feature request and then failed, could not finish or was cut short THE brain SHALL say that one was noted, without its title or text, in the reply, where one is given, and in the note that memory keeps of the message (BRAIN-B15).

- GIVEN a run that noted a feature request and then failed WHEN it is replied to THEN `text` says that it could not answer and that a feature request was noted
- GIVEN a run that noted one and was cancelled WHEN the next message of its chat arrives THEN the model is sent the note that says so
- GIVEN a run whose call kept nothing WHEN it then fails THEN neither the reply nor the note says that one was noted

## Acceptance criteria

- BFRQ-AC1 (BFRQ-B1, BFRQ-B3): The model of a chat message is offered the tool that notes a feature request, and those of a voice question (BRAIN-B17), of a background task (BTASK-B8) and of a `think` question are offered none
- BFRQ-AC2 (BFRQ-B2): The abilities that the offered tool takes are those of the closed list of CASE-B12 and no other
- BFRQ-AC3 (BFRQ-B4): A call of the tool keeps one feature request with its title, text, ability and the way in `Telegram`
- BFRQ-AC4 (BFRQ-B5): While the write of a feature request is held, a message of another chat is answered
- BFRQ-AC5 (BFRQ-B6, BFRQ-B8): For a first request of an ability, a further one, a full disk and an ability on no list, the model is told noted, noted and wished for before, not kept and not kept, and each run goes on to its answer
- BFRQ-AC6 (BFRQ-B7): What the model is told after a call holds no word of the call's title or text
- BFRQ-AC7 (BFRQ-B9, BFRQ-B10, BFRQ-B14): The instructions of a chat message's model say to offer to note what cannot be done and to call the tool only after the person has agreed, and those of a `think` question ask for no offer
- BFRQ-AC8 (BFRQ-B11): The instructions say to offer no feature request for something not found, a failed tool, a reached limit or missing live times
- BFRQ-AC9 (BFRQ-B12, BFRQ-B13): The instructions say to tell the person whether the request was noted and to promise neither a build nor an issue
- BFRQ-AC10 (BFRQ-B15): A run that noted a feature request and then failed, could not finish or was cut short says in its reply, where one is given, and in the note that one was noted, with no word of its title or text
