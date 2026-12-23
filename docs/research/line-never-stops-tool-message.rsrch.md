# Which tool message makes the model say that a line never stops at a stop?

## Problem statement

Asked for a line that never stops at a stop, the tram departures tool has to make the model say so and name the tram that leaves next instead. Unknown was which words in the tool's result do that within the 25 words of an answer (AGT-B6). This blocks the message that the tool gives (TTOOL-B5).

All figures below come from a try with the real model and the fixed tram data of the evaluation, made before the change was built: 6 questions about a line that is not among the stop's lines, such as "When does tram 6 leave Rondo Mogilskie?", 10 runs of each. The finished change has not been measured with the real model; the operator measures it.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| The task, which reports the try | other | `docs/tasks/tram-line-not-served.task.md` |
| The tool's message before the change | code | `src/homespeaker/trams/tool.py` |

## Key findings

### F1 With the message of before the change, no answer said that the line does not stop there and none named the next tram `supported`

The message was "No tram of line 6 leaves this stop in the next 60 minutes." (`src/homespeaker/trams/tool.py`). Of 60 answers, 0 said that the line does not stop there, 0 named the next tram and 0 were over 25 words.

### F2 A message that only states the fact was followed, and 6 answers of 60 were too long `supported`

With "Line 6 never stops at Rondo Mogilskie. These are the next trams of the other lines there.", 60 of 60 answers said that the line does not stop there, 60 of 60 named the next tram and 6 were over 25 words.

### F3 A message that also says what to answer in two sentences kept every answer short `supported`

With "Line 6 never stops at Rondo Mogilskie, and the line may have been misheard. These are the next trams of the other lines there. Say in one short sentence that line 6 does not stop there, and in another which tram leaves next, with its line, headsign and minutes.", 60 of 60 answers said that the line does not stop there, 60 of 60 named the next tram and 0 were over 25 words. A typical answer was "Line 6 does not stop at Rondo Mogilskie. The next tram there is line 4 to Wzgórza Krzesławickie, leaving in 3 minutes."

### F4 The try's tool description had one more sentence `supported`

The sentence: "When a line never stops at the stop, the result's message says so and the departures are those of the other lines." The task states no figures for the try without it.

## Conclusions

1. The message of F3 is the one to give: of the three, it alone had every answer say both things within 25 words (F1, F2, F3).
2. The figures describe a tool whose description holds the sentence of F4; without the sentence they describe something else (F4).

## Open questions

- How the finished change answers with the real model. The 6 questions of the try are not in the repository, apart from the example above.
