# Triage: feedback-follow-up

## Task

`docs/tasks/feedback-follow-up.task.md`: small corrections to the reading of conversations and to rejudging, found by the first real-model measurement of the reading and by the review of the background judges. No feature is added.

## Acceptance criteria

1. The case `interrupted-last-answer` expects no `bad`, and no other case of the file is changed.
2. The prompt of the reading says that an answer cut off while it played is `bad` when the person next asks for the same thing again, for less of it or for something it did not give, and that it is no sign when nothing follows or when they had heard enough.
3. When a talk at the speaker ends with words of ending that hold thanks, those words join the speaker's conversation as the person's last remark, marked as one without an answer. The model is told that such a remark can be a sign for the answer before it and never gets a finding itself. Words of ending without thanks, "no thanks" among them, join nothing, as today.
4. A conversation of one answered question and such a remark is read. A conversation of one question without one is still not read. The remark never comes with a later question as an earlier exchange, is not answered, and is not chosen for judging.
5. `homespeaker reading-eval` prints what its calls cost in US dollars, and "cost not known" for a model without a price in the code. Its other lines and its exit code stay as they are.
6. The brain writes an entry of the judge's ledger only under the ledger's lock and from what it read under it, so that it never overwrites a result of `homespeaker rejudge` that runs beside it.
7. `homespeaker rejudge` never judges the notice that an answer is still being worked on. An answer whose trace does not tell whether its text is such a notice is left out.
8. The trace of an answer says how many earlier exchanges the assistant was given, as a number without words. `homespeaker rejudge` marks a verdict as judged without all earlier exchanges only when that number is above 0 or is missing, as in older traces.

## Intent

- Goal: the reading of conversations and the rejudging command give fewer wrong or lost verdicts, as the first measurement and the review showed, with no new feature.
- In scope: the one case file change, the reading prompt wording, thanks that end a talk joining the conversation as a remark with no answer, the cost line of `reading-eval`, the brain's ledger write under the lock, rejudge leaving out the "still working" notice, and the trace's count of earlier exchanges with the rejudge mark that follows it.
- Out of scope: any other case of `evals/conversation-readings.yaml`; the judge's rubrics and `src/homespeaker/evaluation/judge.py`; making "stop" or "okay" a sign; a remark of thanks in a chat conversation; a new command or setting.
- Assumptions:
  - A1: "thanks" in words of ending means the words `thanks` and `thank you` (FUP-B7), also inside "Okay, thanks, that's all.". If wrong: the word test of the remark and its scenarios are rewritten.
  - A2: the remark only exists in the speaker's conversation, not in a chat's. If wrong: the bot's conversation also changes and READ-B2 gets a sibling.
  - A3: a remark restarts the 5 quiet minutes like any turn of the speaker (READ-B5 already counts a turn that is not remembered). If wrong: READ-B5 is reworded.
  - A4: the prices of criterion 5 are the held prices of the journal (JRN-B10). If wrong: a second price table appears.

## Existing documents

- `docs/specs/conversation-reading.spec.md`: owns the reading. READ-B1 says that `Thank you.` joins nothing; READ-B8 counts exchanges; READ-B10 to READ-B14 say what the model gets and is told; no behaviour covers a remark without an answer or the prompt's rule on cutting off and asking for less.
- `docs/specs/conversation-reading-evaluation.spec.md`: owns `reading-eval` (RDEV-B3, RDEV-B4); says nothing of its cost.
- `docs/specs/follow-up-turn.spec.md`: FUP-B7 defines words of ending and ends the turn; says nothing of thanks joining a conversation.
- `docs/specs/agent-evaluation.spec.md`: AEV-B18, AEV-B34, AEV-B35 give the cost, limit and price rule of the agent evaluation, not of the reading's.
- `docs/specs/answer-judging.spec.md`: AJUD-B8 to AJUD-B10, AJUD-B23 to AJUD-B25 (limits and the ledger across restarts), AJUD-B30 to AJUD-B35 (rejudging); nothing on the lock, on the notice or on the earlier-exchange number of a trace.
- `docs/specs/feedback-recording.spec.md`: FREC-B4 and FREC-B5 say that a result records that the judge had fewer earlier exchanges, "wherever it cannot tell that the assistant was given none".
- `docs/specs/agent-traces.spec.md`: owns what every trace holds (TRACE-B1 to TRACE-B19); no behaviour for the count of earlier exchanges.
- `docs/specs/marked-answers.spec.md`: MARK-B46 `earlier_cut` of a kept answer.
- `docs/specs/conversation-memory.spec.md` and `docs/specs/voice-turn.spec.md`: what a question's earlier exchanges are (CONV-B2, TURN-B30 to TURN-B33).
- Decision records: none in `docs/adr/` touches these rules.

## Uncertainties

- U1 terms: which words of ending "hold thanks": `thanks` and `thank you` alone, or also inside a longer run such as "Okay, thanks, that's all."? Shapes which transcripts join and what READ-B1 and a new behaviour say. Route: docs
- U2 terms: what text is "the notice that an answer is still being worked on", and how a trace shows it (the pending reply of HAND-B14, or another text)? Shapes the rejudge behaviour and its test. Route: code
- U3 data: does the remark take one of the 20 exchanges of READ-B11, is it numbered like an exchange, and can the model point at it as the sign of an earlier answer (READ-B17)? Shapes READ-B10 to READ-B17. Route: code
- U4 life cycle: a conversation of one answered question and a remark ends and is read (criterion 4); what of a conversation of a remark and no answered question, or two remarks in a row? Shapes READ-B8. Route: docs
- U5 existing behaviour: what does the speaker's conversation do today with a talk that ends with words of ending and has a pending or failed answer before it? Shapes the remark's join rule (READ-B1). Route: code
- U6 failures: criterion 6 says the brain writes "from what it read under" the lock; what happens to an entry whose read under the lock shows a result of the rejudge command (skip, or merge)? Shapes the behaviour that AJUD-B8 and AJUD-B10 rest on. Route: code
- U7 existing behaviour: criterion 7 leaves out an answer whose trace "does not tell"; does that count as left out of the count and cost that AJUD-B31 prints? Shapes AJUD-B30 and AJUD-B31. Route: code
- U8 names: the field of the trace that holds the number of earlier exchanges. Detail of the trace. Route: plan
- U9 limits: the format of the cost line of `reading-eval` and how a call without usage figures counts. Detail. Route: plan

## Gaps

- G1 spec update: thanks that end a talk joining the speaker's conversation as a remark with no answer, read with one answered question, never answered, never judged, never an earlier exchange. `docs/specs/conversation-reading.spec.md` (READ-B1 says that thanks join nothing, READ-B8 counts exchanges) is the owner, with FUP-B7 for the words. Searched `docs/specs/` for "thank", "remark", "without an answer": READ-B1 and FUP-B7 only. Findable
- G2 spec update: the reading's prompt rule on an answer cut off and followed by the same ask, a smaller ask or a different ask, and no sign when nothing follows. Owner: `docs/specs/conversation-reading.spec.md` (READ-B13, READ-B14, READ-B18 do not state it). Searched for "interrupted", "asked again", "for less": READ-B4, READ-B12, READ-B18 only. Findable
- G3 spec gap: the cost of the reading evaluation printed in US dollars, "cost not known" for an unpriced model. Owner: `docs/specs/conversation-reading-evaluation.spec.md`; held prices from JRN-B10; compare AEV-B18. Searched `docs/specs/` for "cost", "price", "reading-eval": nothing for the reading. Findable
- G4 existing behaviour: the brain writes a ledger entry only under the ledger's lock from what it read under it. Owner: `docs/specs/answer-judging.spec.md`. Searched `docs/specs/` for "lock", "ledger": none in the specs; `src/homespeaker/judging/ledger.py` and `brain.py` (line 148) hold the lock. Findable
- G5 spec update: rejudging never judges the notice of an answer still worked on, and leaves out an answer whose trace does not tell. Owner: `docs/specs/answer-judging.spec.md` (AJUD-B30 to AJUD-B35, AJUD-B40). Searched for "notice", "still": nothing. Findable
- G6 spec update: a trace says the number of earlier exchanges that the assistant was given. Owner: `docs/specs/agent-traces.spec.md`; the mark of the rejudging command in `docs/specs/feedback-recording.spec.md` (FREC-B5) and `docs/specs/answer-judging.spec.md` (AJUD-B35) must follow. Searched for "earlier exchanges" in traces: MARK-B46 and FREC-B4/B5 only, none for the trace. Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
