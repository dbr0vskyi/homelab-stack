# Small corrections to the reading of conversations and to rejudging

The first measurement of the conversation reading with the real model (`homespeaker reading-eval`, two runs over 40 made-up conversations) and the review of the background judges (`docs/tasks/background-judges.review.md`) showed a few small faults. This task corrects them. It adds no feature.

## Builds on

- `src/homespeaker/reading/instructions.md`, `evals/conversation-readings.yaml` and `src/homespeaker/reading/evaluation.py`, with their specs `conversation-reading` and `conversation-reading-evaluation`
- `src/homespeaker/gateway/turn.py`, `src/homespeaker/voice/words.py` (the words of ending) and `src/homespeaker/reading/held.py`
- `src/homespeaker/judging/`: `brain.py`, `rejudge.py`, `traces.py` and `ledger.py`, with the spec `answer-judging`

## Decided

- **The owner decided:** cutting off the last answer and saying nothing more is no sign. Only the case `interrupted-last-answer` changes in `evals/conversation-readings.yaml`. Any other change of a case needs the owner's yes.
- **Both runs missed `interrupted-too-long`:** the person cuts an answer off and then asks for less ("Just the temperature."). The prompt has to say more clearly that this is a sign. It is worded as a general rule and holds no text of a case.
- **Thanks that end a talk at the speaker count.** "Thank you." ends the talk today and joins no conversation, so the most common thanks is never seen. It becomes a remark that can be a sign for the answer before it. A word that only ends or stops, such as "stop" or "okay", stays no sign.
- The rubrics of the judge and `src/homespeaker/evaluation/judge.py` stay as they are.

The repository is public: tests, examples and commits use made-up words. Tests never touch the network and call no model. The owner is learning Python, so keep the code plain and the change small. `make check` has to pass at the end.

## Acceptance criteria

1. The case `interrupted-last-answer` expects no `bad`, and no other case of the file is changed.
2. The prompt of the reading says that an answer cut off while it played is `bad` when the person next asks for the same thing again, for less of it or for something it did not give, and that it is no sign when nothing follows or when they had heard enough.
3. When a talk at the speaker ends with words of ending that hold thanks, those words join the speaker's conversation as the person's last remark, marked as one without an answer. The model is told that such a remark can be a sign for the answer before it and never gets a finding itself. Words of ending without thanks, "no thanks" among them, join nothing, as today.
4. A conversation of one answered question and such a remark is read. A conversation of one question without one is still not read. The remark never comes with a later question as an earlier exchange, is not answered, and is not chosen for judging.
5. `homespeaker reading-eval` prints what its calls cost in US dollars, and "cost not known" for a model without a price in the code. Its other lines and its exit code stay as they are.
6. The brain writes an entry of the judge's ledger only under the ledger's lock and from what it read under it, so that it never overwrites a result of `homespeaker rejudge` that runs beside it.
7. `homespeaker rejudge` never judges the notice that an answer is still being worked on. An answer whose trace does not tell whether its text is such a notice is left out.
8. The trace of an answer says how many earlier exchanges the assistant was given, as a number without words. `homespeaker rejudge` marks a verdict as judged without all earlier exchanges only when that number is above 0 or is missing, as in older traces.
