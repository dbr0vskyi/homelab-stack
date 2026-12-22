# Short-term memory: follow-up questions

Every question to the agent stands alone today, so "and the one after that?" or "what about line 4?" cannot be answered. This task gives a conversation a short memory: the last few questions with their answers go to the model with the next question, and are forgotten after a quiet time.

The memory is a small module of its own, `src/homespeaker/conversation.py`, because a chat program will use it too, with one conversation for each chat. It holds two types. `Exchange` has a `question` and an `answer`, both text; another program reads exactly these two names. `Conversation` keeps the latest exchanges in memory. The caller sets its quiet time, and tests replace its clock. `agent.run_turn` gets one optional argument, `earlier: Sequence[Exchange] = ()`, the oldest first. The speaker's gateway has one conversation with a quiet time of 5 minutes. `homespeaker ask` and `homespeaker voice-check` have none.

Other work changes `src/homespeaker/gateway/turn.py`, `src/homespeaker/gateway/service.py` and `src/homespeaker/gateway/control.py` at the same time, so the change to `turn.py` and `service.py` stays small and `control.py` stays as it is.

What a try with the real model showed, 8 runs of each of 10 questions with an earlier exchange:

- Without a word about earlier answers in the agent's instructions, 64 of 80 answers were right. The model apologised for earlier answers that it "did not check", also when asked for seven times six, because the tool calls of an earlier turn are not kept.
- With these two sentences in the instructions, 80 of 80 were right: "Use the earlier questions and answers only to understand a question that refers to them, such as "and the one after that?" or "what about line 4?". A question that names its own stop or line, or is about something else, stands on its own." and "Trams have left since an earlier answer, so call the tool again for every question about trams, and never repeat a time from an earlier answer."
- With 1 or 3 unrelated exchanges before the one that the question refers to, 80 of 80 were right; with 5 it was 77 and with 9 it was 78. The time did not change, and an exchange costs about 50 input tokens.

So the conversation keeps 4 exchanges, and those two sentences are the starting point for the instructions. The run itself cannot call the real model: the operator measures the finished change, so the documents quote the numbers above and say that they come from a try before the change was built.

An answer that a wake word cuts short is a decision to record. The proposal: it is remembered with its question, whole, once some of it has been played, because the user has heard part of it and may ask about it, and answers are two short sentences at most. An answer of which nothing was played is not remembered.

The evaluation asks each case one question. It needs cases with earlier exchanges, written in the case file, so that a case can hold an earlier answer whose times are out of date. The golden cases themselves are the owner's: `evals/golden.yaml` and what it demands stay exactly as they are.

Tests never touch the network, a sound device or a real model.

Acceptance criteria:

1. A turn that is given earlier exchanges sends them to the model before the question, as the user's questions and the agent's answers, the oldest first; a turn without them sends what it sends today.
2. On the speaker, a question asked within 5 minutes of the end of an answered turn is given that turn's question and answer; after 5 minutes without an answered turn it is given none.
3. At most the 4 latest exchanges are given.
4. A turn that failed, a turn in which nobody spoke or no words were heard, and an answer that says the agent could not finish are not remembered.
5. An answer that was cut short by a wake word is remembered with its question when some of it had been played, and not when none had.
6. The agent's instructions say that earlier exchanges serve only to understand a question that refers to them, that a question with its own stop or line or about something else stands on its own, and that the tool is called again for every question about trams, without repeating a time from an earlier answer.
7. A conversation exists in memory only: no file holds it, no log line above DEBUG quotes it, and printing an exchange or a conversation does not show what was said.
8. Two conversations share nothing, and a conversation can be emptied at once.
9. A case of a case file may list earlier exchanges, each with a question and an answer; `homespeaker eval` gives them to the agent's turn, a case without them runs as today, and a wrong format is refused like any other. `evals/README.md` explains the field with an example.
10. `evals/golden.yaml` is unchanged.
