# The speaker hands over what it cannot look up itself

The speaker's quick agent has tools for the time, the trams and the weather. A question about anything else that is current ends with "I can't look that up". The home also has a slower, larger agent (the brain) that searches the web. This task lets the quick agent hand such a question over, so that nobody has to predict every kind of question.

## What to build

### Which questions are handed over

The quick agent is offered one more tool, `ask_smart_agent`, without arguments. What it can answer quickly stays with it: the time, the trams, the weather and general knowledge. A question that needs current information that it does not surely know is handed over. A hand-over with one search costs 3 to 4 cents against 0.1 cent for a normal question. From `ask` to the reply it took 3.5 to 4.9 seconds on a Mac, 3.7 in the median; without a search it took 1.0 to 2.3 seconds. The Raspberry Pi may be slower.

By voice the brain can only look things up (BRAIN-B17). So a wish to do something, such as a reminder, music, a timer, a message or mail, is not handed over: the brain could not do it either, and the quick agent says so at once as it does today.

Measured with the real model and a tool that only noted its call, with this description of the tool:

> Look something up on the web with a slower and more thorough assistant.
>
> Use it when the answer needs information that you do not surely know or that may have changed since you were trained: news, opening hours, prices, results, events, traffic, who holds an office now, someone's age, a product, a search or a comparison. Use it instead of saying that you do not know or cannot look something up.
> Do not use it for what your other tools answer, for general knowledge, advice, ideas, sums or small talk, nor for doing something, such as music, lights, timers, reminders, messages, mail or a calendar: it cannot do that either.
> It is slow and costly. Its answer is given to the person directly.

and this line at the end of the instructions:

> When the answer needs information that you do not surely know, or that may have changed since you were trained, call ask_smart_agent. Never answer that you do not know something, cannot look it up or have no access to it before you have called it.

Of 25 questions that need looking up, 10 runs each, it handed over 230 of 250; the others were nearly all answered from memory ("How old is the king of Spain?") or asked back which thing was meant. Of 57 others, 10 runs each, it handed over 6 of 570, all of them "How many people live in Poland?", and none of the wishes to do something. The decision took 1.1 seconds, and other questions took no longer than before.

Only the voice gateway offers the tool, and only its instructions hold the line. `homespeaker ask`, `voice-check`, the Telegram bot and `homespeaker eval` keep the tools and instructions that they have; the evaluation gets the tool in the way described below.

### How a question is handed over

`homespeaker.brain.client` is the way to the brain (`brain-client.spec.md`):

    reply = await ask(Incoming(text, conversation, Source.VOICE, earlier), wait_seconds=...)

- `text` is the question as it was heard, `earlier` the exchanges that the quick agent got too, `conversation` a fixed name for the speaker.
- When the model calls the tool, the quick agent's turn ends there: no result goes back to the model and it makes no second call. What it did is kept in the turn's record as always, also when it used another tool first.
- `reply.spoken` is spoken as it is and never cut: 11 to 26 words in the first tries.
- `reply.pending`: the brain needs longer and sends the result by Telegram by itself. Its `spoken` says so, or its `text` when `spoken` is empty, and that is spoken.
- `reply.failure`: when the brain cannot be reached (stage `connection`), the quick agent is asked again without the tool, so that the speaker works as it does today and says that it cannot look it up. For any other failure its `spoken` is spoken, which says so honestly. That includes the brain that is still busy with an earlier question by voice (BRAIN-B23).
- Cancelling `ask` stops the brain's work. So a turn that "Hey Jarvis" ends, or that is over for another reason, cancels it.

### The time

Silence feels broken, and a search takes longer than an answer. As soon as the quick agent has handed over, the speaker says "Let me check." Its audio is made once at the start of the gateway, like the apology's, so that it starts at once and holds nothing up: the brain is asked at the same moment, not after it. An answer that is ready before the words have been spoken follows them directly; it neither cuts them off nor overlaps them, and one that comes later starts as soon as its audio is made.

`wait_seconds` is a named constant, 12 seconds. It is easy to change once the times on the Raspberry Pi are known. The 20 seconds that a turn has for its answer (TURN-B12) still hold for the answer, "Let me check." does not count as one, and the wait is cut to what is left of them with a little time to speak. The device ends a turn after 30 seconds without a sound (SPK-B8), which is longer. While it waits, its ring shows thinking again, as for every pause in what is spoken: that is the firmware's present behaviour, and the firmware is not changed.

### The memory and the record

- An answer of the brain is remembered with its question like any other, so that a follow-up question makes sense. For a pending one, the question is remembered with what was spoken. A failed one is not remembered.
- For every reply that was waited for, the gateway writes its one journal entry of the turn, with the model calls of the quick agent and those in `reply.model_calls`. For a pending reply, and for a question cancelled while the brain worked on it, the gateway writes none: the brain journals that question itself (BREC-B4), and a second entry would count it twice (JRN-B2 changes). The quick agent's own calls of such a turn, about 0.1 cent, are then missing from the sum; that is accepted, and written down where the cost is described. The trace of the quick agent is sent as always.
- A turn holds whether its question was handed over, whether the answer was pending and whether it failed. Other work reads this later to note the questions that nobody could answer, so it is part of the turn's record and holds no words of its own.
- Logs hold at INFO that a question was handed over, how long it took and how it ended, and never a word of it.

### The evaluation

`homespeaker eval` runs the quick agent alone. It gets the hand-over tool with a stand-in that hands nothing over but notes it, and a case can say in its file that a question is to be handed over, or is not to be. `evals/golden.yaml` is the owner's and stays as it is: the proposed cases go into the task's report, about six for each side, the border between them included.

### A small change beside it: no "minus zero"

An answer said "between minus zero and 4 degrees" for a lowest temperature of 0. The instructions' own example, "minus three degrees", invites it. In `src/homespeaker/instructions.md` the line about units becomes:

> For the weather, say only what was asked, with units in words, such as "three degrees". Say "minus" only for a temperature below zero, and "zero degrees" for 0.

Tried with the real model and invented weather around zero: 4 of 840 answers said "minus zero" with the old line, and none of 840 with the new one. No answer lost the minus of a temperature below zero or gained one. This line holds for every program that asks the quick agent.

## Limits

- Don't change `src/homespeaker/brain/`, `src/homespeaker/tracing.py`, `src/homespeaker/telegram/`, `firmware/` or `evals/golden.yaml`. Keep the signatures in `gateway/control.py`, and `Exchange.question` and `Exchange.answer`.
- The gateway keeps its memory limit and must not load the brain's libraries: only its client and messages.
- Another run changes the gateway's turn and conversation at the same time (talking on without the wake word). Keep the change to `gateway/turn.py` small, with the hand-over in a module of its own.
- In Docker Compose the gateway already shares the folder of the brain's socket; if it does not, it gets it. It does not depend on the brain's service and starts without it.
- Tests never touch the network, a sound device or a real model. No new dependency.

## Acceptance criteria

1. The voice gateway offers the quick agent the hand-over tool with the description and the line of the instructions above; no other program's model is offered it.
2. When the model calls it, the brain is asked once, with the question as heard, the earlier exchanges and the source `voice`, and the quick agent's model is not called again.
3. "Let me check." starts at once after the decision, without waiting for the brain and without delaying the question to it, and only for a question that is handed over. The answer follows it whole: not before it has ended, and directly after it when the answer is ready by then.
4. The `spoken` of the reply is spoken as it is. With `pending` it is what the reply says about it, and nothing more is spoken when the result comes later.
5. When the brain is not running, the question is answered as today, without the tool, and the failure is logged without a word of the question. Any other failure is said with the reply's own sentence.
6. The answer or the apology begins within the 20 seconds that a turn has, "Let me check." not counted as an answer; the brain is given 12 seconds, or less when less is left.
7. "Hey Jarvis" and the end of the turn for any other reason before the reply cancel the question to the brain; nothing of its answer is spoken afterwards. After a pending reply the work goes on.
8. An answered and a pending question are in the conversation for the next question; a failed or cancelled one is not.
9. The gateway writes one journal entry for a handed-over turn whose reply it waited for, with the calls of both agents, failed replies included, and none for a pending one or one cancelled while the brain worked on it.
10. The turn's record says whether it was handed over, pending or failed, and no log line at INFO or above holds a word of the question or the answer.
11. An evaluation case can demand that a question is handed over or is not, is refused when it demands both, and the evaluation asks no brain. The golden cases stay as they are and pass or fail as before.
12. The documents that describe the speaker's answers, the README among them, say what is handed over, that its text then goes to the brain and to web searches, and what it costs.
13. The instructions of the quick agent hold the new line about units and minus, in place of the old one, and nothing else about the weather changes.
