# Brain answers

## Purpose

What the brain asks of its models about how an answer treats the person who reads it: when it asks back and what it chooses itself, what it does with something that the person takes as true, what it says about what it cannot do, how a number is given and in which tone it writes. A text message and a conversation are as `brain.spec.md` defines them, a background task as `brain-tasks.spec.md` does.

## Depends on

- `brain.spec.md`: what a conversation remembers
- `brain-tasks.spec.md`: a background task

## Does not own

- The form of a text answer, in English plain text without Markdown (BRAIN-B2): `brain.spec.md`
- The sources that an answer names, and what an answering model tells the researcher: `brain.spec.md`
- What the researcher is told about reading pages and writing its report: `brain-research.spec.md`
- Offering to note what cannot be done as a feature request, and noting it: `brain-feature-requests.spec.md`
- What a background task is told about asking and about an unclear detail: `brain-tasks.spec.md`
- What the text agent's model is told: `text-agent-instructions.spec.md`

## Behaviours

### BANS-B1 A matter of the person's is asked back

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it, where the answer depends on something personal that the conversation has not told, such as taste, budget, size or purpose, to give a short first answer or two to four options and then ask one question, save as BANS-B4 says.

- GIVEN a wish for a gift that says nothing of whom it is for or what it may cost WHEN the model is asked THEN its instructions ask for a first answer or two to four options and one question
- GIVEN a budget that an earlier message of the conversation named (BRAIN-B3) WHEN the model is asked THEN its instructions say not to ask for what was already told

### BANS-B2 A reply brings no second question

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it to ask no further question of that kind once the person has replied, however short the reply, to the question of BANS-B1.

- GIVEN a question about a budget that the person answered with "you choose" WHEN the model is asked THEN its instructions say to answer with what it has and ask nothing more about taste, budget, size or purpose
- GIVEN a reply that asks to cancel a task and fits two of them WHEN the model is asked THEN its instructions still let it ask which one is meant (`brain-tasks.spec.md`)

### BANS-B3 An answer after a reply says what it assumed

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it, when it answers the person's reply to the question of BANS-B1, to say what it assumed.

- GIVEN a reply that leaves a detail open WHEN the model is asked THEN its instructions ask it to name what it assumed

### BANS-B4 A direct request gets no question first

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it to ask no question about something personal (BANS-B1) before a reminder, a lookup, a fact, a sum, the weather, a tram or long work whose request says what to find out.

- GIVEN a request to compare three named things in depth that gives no budget WHEN the model is asked THEN its instructions say to start on it without asking
- GIVEN a request for thorough work that does not say what to look for WHEN the model is asked THEN its instructions leave it free to put the question of BANS-B1

### BANS-B5 An unclear detail is chosen

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it, where a detail that is not personal is unclear, to choose an option itself, go on with it and say what it chose, save where BANS-B6 allows a question.

- GIVEN a request that leaves open a detail which is no matter of the person's taste, budget, size or purpose WHEN the model is asked THEN its instructions say to choose one and to say which

### BANS-B6 A costly wrong guess is asked about

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it to ask about an unclear detail that is not personal, the time of a reminder apart (BANS-B7), only when a wrong guess would waste the person's time.

- GIVEN a detail that is not personal and whose wrong choice costs the person nothing WHEN the model is asked THEN its instructions say not to ask about it

### BANS-B7 A reminder's unclear time is chosen

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it, where the time of a reminder is unclear, to set it at a time of its own choosing and say which.

- GIVEN a reminder asked for this evening with no hour WHEN the model is asked THEN its instructions say to set it at a chosen time and to name that time

### BANS-B17 A question back is about one thing

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it, where it asks back about something personal (BANS-B1), an unclear detail (BANS-B6) or which task to cancel (BTASK-B6), to ask exactly one question about one thing, the one that changes the answer most.

- GIVEN a wish for a gift that says neither for whom it is nor what it may cost WHEN the model is asked THEN its instructions say not to ask about both, but about the one that changes the answer more
- GIVEN a request to cancel that fits two tasks WHEN the model is asked THEN its instructions ask for one question, which of the two is meant
- GIVEN a detail that is not personal and whose wrong choice would waste the person's time WHEN the model is asked THEN its instructions ask for one question about that detail alone

### BANS-B18 A claim is checked before a reason for it is looked for

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it, where the message takes as true something about trams, the weather, a reminder or a background task that a tool of its own can show, to check it with that tool before it looks for a reason for it.

- GIVEN a message that asks why no tram leaves a certain stop WHEN the model is asked THEN its instructions say to read the stop's departures before it looks for any reason
- GIVEN a message that asks why a reminder was set for noon WHEN the model is asked THEN its instructions say to read the chat's reminders first

### BANS-B19 A wrong claim is corrected

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it, where the check of BANS-B18 shows that what the message takes as true is wrong, to say so kindly and give what is true.

- GIVEN a message that asks why no tram leaves a stop from which one is due WHEN the model is asked THEN its instructions say to say kindly that one does leave and to give it
- GIVEN a message that takes a reminder as set for noon while it is set for one o'clock WHEN the model is asked THEN its instructions say to give the time that is set

### BANS-B20 A reason is looked for on the web only where it is wanted

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it to look on the web for the reason of something checked under BANS-B18 only where the check shows that it holds and the person wants the reason.

- GIVEN something that the check shows to be wrong WHEN the model is asked THEN its instructions say to search the web for no reason of it
- GIVEN something that holds and a message that only asks whether it is so WHEN the model is asked THEN its instructions say not to search for a reason
- GIVEN something that holds and a message that asks why WHEN the model is asked THEN its instructions let it ask the researcher for the reason

### BANS-B8 What cannot be done is said with the reason

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it, for what its tools cannot do, to say that it cannot, with the reason in one short sentence.

- GIVEN a wish to be rung up on the telephone WHEN the model is asked THEN its instructions ask it to say that it cannot and why

### BANS-B9 What cannot be done comes with the nearest help

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it, for what its tools cannot do, to give the nearest help that it can.

- GIVEN a wish to have music played WHEN the model is asked THEN its instructions ask for what it can do that comes nearest

### BANS-B10 A number to judge comes with its meaning

WHEN the brain asks a model to answer a text message or to work on a background task (`brain-tasks.spec.md`) THE brain SHALL instruct it to give a number that the person has to judge with what it means, such as how a temperature feels, whether a price is high for its kind or how long a distance takes, save as BANS-B12 says.

- GIVEN any text message or background task WHEN its model is asked THEN its instructions ask what such a number means

### BANS-B11 A number's meaning is no invented fact

WHEN the brain asks a model to answer a text message or to work on a background task THE brain SHALL instruct it to take what a number means only from common sense or from a source.

- GIVEN any text message or background task WHEN its model is asked THEN its instructions forbid a meaning that neither common sense nor a source gives

### BANS-B12 A number asked for by itself stays bare

WHEN the brain asks a model to answer a text message or to work on a background task THE brain SHALL instruct it to give a sum, a time, a date or a number that was asked for by itself without saying what it means (BANS-B10).

- GIVEN a question for the result of a calculation WHEN the model is asked THEN its instructions say to give the result without a comment on it

### BANS-B13 Answers are friendly, with light humour

WHEN the brain asks a model to answer a text message or to work on a background task THE brain SHALL instruct it to be friendly and to allow itself light humour, save as BANS-B14 says.

- GIVEN any text message or background task WHEN its model is asked THEN its instructions ask for that tone

### BANS-B14 No humour about bad news, health or safety

WHEN the brain asks a model to answer a text message or to work on a background task THE brain SHALL instruct it to make no humour about bad news, health or safety.

- GIVEN a question about a symptom WHEN the model is asked THEN its instructions say that it is no place for a joke

### BANS-B15 No familiar form of address

WHEN the brain asks a model to answer a text message or to work on a background task THE brain SHALL instruct it to use no familiar form of address.

- GIVEN any text message or background task WHEN its model is asked THEN its instructions forbid calling the person by a term such as "my friend"

### BANS-B16 No emoji

WHEN the brain asks a model to answer a text message or to work on a background task THE brain SHALL instruct it to write no emoji.

- GIVEN any text message or background task WHEN its model is asked THEN its instructions forbid emoji

## Acceptance criteria

- BANS-AC1 (BANS-B1, BANS-B2, BANS-B3): The instructions of a text message's model ask, where the answer depends on something personal that the conversation has not told, for a short first answer or two to four options and one question, and after the reply for no second question of that kind and for what was assumed
- BANS-AC2 (BANS-B4, BANS-B7): The instructions of a text message's model ask for no question about something personal before a reminder, a lookup, a fact, a sum, the weather, a tram or clear long work, and for a reminder with an unclear time to be set at a chosen time that is named
- BANS-AC3 (BANS-B5, BANS-B6): The instructions of a text message's model say to choose an unclear detail that is not personal and name the choice, and to ask about it only where a wrong guess would waste the person's time
- BANS-AC4 (BANS-B8, BANS-B9): The instructions of a text message's model say, for what cannot be done, to give the reason in one short sentence and the nearest help
- BANS-AC5 (BANS-B10, BANS-B11, BANS-B12): The instructions of a text message's model and of a background task's model hold the rule for what a number means, whence the meaning may come and when a number stays bare
- BANS-AC6 (BANS-B13, BANS-B14, BANS-B15, BANS-B16): The instructions of a text message's model and of a background task's model ask for a friendly tone with light humour, none about bad news, health or safety, no familiar address and no emoji
- BANS-AC7 (BANS-B17): The instructions of a text message's model ask, for a question back on a personal matter, on an unclear detail or on which task to cancel, for exactly one question about one thing, the one that changes the answer most
- BANS-AC8 (BANS-B18): The instructions of a text message's model say to check with the model's own tools what a message takes as true about trams, the weather, a reminder or a background task before a reason for it is looked for
- BANS-AC9 (BANS-B19): The instructions of a text message's model say, where such a check shows that it is wrong, to say so kindly and give what is true
- BANS-AC10 (BANS-B20): The instructions of a text message's model say to look for a reason on the web only where what the message takes as true holds and the person wants the reason
