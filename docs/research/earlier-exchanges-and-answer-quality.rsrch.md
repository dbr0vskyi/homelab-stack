# How do earlier exchanges affect the agent's answers?

## Problem statement

A follow-up question can be answered only when earlier questions and answers go to the model with it. Unknown were what that does to the other answers and how many exchanges can be kept. This blocks what the instructions say about them and how many a conversation keeps.

All figures below come from a try with the real model before the change was built: 8 runs of each of 10 questions with an earlier exchange. The finished change has not been measured with the real model; the operator measures it.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| The task, which reports the try | other | `docs/tasks/short-term-memory.task.md` |
| The instructions before the change | code | `src/homespeaker/instructions.md` |

## Key findings

### F1 Without a word about earlier answers in the instructions, 64 of 80 answers were right `supported`

The model apologised for earlier answers that it "did not check", also when it was asked for seven times six. The source explains it: the tool calls of an earlier turn are not kept.

### F2 With two sentences about earlier answers, 80 of 80 answers were right `supported`

The sentences: "Use the earlier questions and answers only to understand a question that refers to them, such as "and the one after that?" or "what about line 4?". A question that names its own stop or line, or is about something else, stands on its own." and "Trams have left since an earlier answer, so call the tool again for every question about trams, and never repeat a time from an earlier answer." `src/homespeaker/instructions.md` held neither when this note was written.

### F3 Unrelated exchanges before the one referred to cost no right answer with 1 or 3, and some with 5 or 9 `supported`

With 1 or 3 unrelated exchanges before the one that the question refers to, 80 of 80 answers were right; with 5 it was 77, and with 9 it was 78.

### F4 The answers took no longer, and an exchange costs about 50 input tokens `supported`

The report of the try says: "The time did not change, and an exchange costs about 50 input tokens." (`docs/tasks/short-term-memory.task.md`, line 13).

## Conclusions

1. The instructions need to say what earlier exchanges are for and that trams are looked up again (F1, F2). The two sentences of F2 are the starting point.
2. A conversation of 4 exchanges puts at most 3 unrelated ones before the one that a question refers to; the try showed no loss with 1 or 3 of them and a loss with 5 (F3).
3. What a kept exchange costs is input tokens and no time that the try could measure (F4).

## Open questions

- How the finished change answers with the real model. The 10 questions of the try are not in the repository.
