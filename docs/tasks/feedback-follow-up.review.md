# Review: feedback-follow-up

## Findings

1. `tests/test_tracing.py:940` not blocking: the criterion comment `# TRACE-AC22` stands inside the body of `test_the_own_entry_holds_the_number_of_earlier_exchanges`, not directly above its `def` (line 937), and it names no `AC 8`; ruling 3 asks for the ids directly above `def`
2. `tests/test_gateway_tracing.py:197` not blocking: the same for `test_a_turn_says_how_many_earlier_exchanges_the_agent_was_given` (line 196): `# TRACE-AC22` is the first line of the body, not above the `def`, and has no `AC 8`

## Examined


1. `evals/conversation-readings.yaml:369` the case `interrupted-last-answer` now has no `expect` (the field defaults to an empty tuple, `src/homespeaker/reading/evaluation.py:76`); the neighbouring cases keep theirs; `tests/test_conversation_reading_evaluation.py:61` proves it
2. `src/homespeaker/reading/instructions.md:35` the prompt says a cut-off answer is `bad` when the person next asks for the same thing, for less of it or for something it did not give, and no sign when nothing follows or they had heard enough; `tests/test_conversation_reading.py:1389` proves it
3. `src/homespeaker/gateway/turn.py:328` thanks kept from words of ending (`src/homespeaker/voice/words.py:1036`, `no thanks` counted apart) join through `Readings.say` as a remark with no answer; `src/homespeaker/reading/instructions.md:20` tells the model a remark can be a sign and gets no finding; `src/homespeaker/reading/call.py:157` drops a finding that names a remark as its answer; `tests/test_gateway_reading.py:1826` proves it
4. `src/homespeaker/reading/held.py:141` one exchange and a remark make two items and are read, one exchange alone is not; the remark is added to the readings only, never to the conversation memory, never answered or chosen for judging (`src/homespeaker/gateway/turn.py:401`); `tests/test_conversation_reading.py:1492` proves it
5. `src/homespeaker/reading/evaluation.py:145` the report adds a `Cost` line from the usage of each reply, in dollars at `PRICES`, or "not known" for a model with no price; `passed` and the other lines are unchanged; `tests/test_conversation_reading_evaluation.py:1671` proves it
6. `src/homespeaker/judging/brain.py:143` the brain ends a gone entry under `ledger.locked`, from the entry read again under it; `_take` (line 162) reads and writes under the lock; no other brain write of an entry is outside it; `tests/test_answer_judging.py:678` and `:718` prove it
7. `src/homespeaker/judging/traces.py:161` an answer whose trace holds a hand-over and no brain run is not returned, so `rejudge` neither judges nor counts it; `tests/test_answer_judging.py:1342` proves it
8. `src/homespeaker/tracing.py:327` the own entry holds `earlier_exchanges` as a number; the gateway passes `len(self.earlier)` (`src/homespeaker/gateway/turn.py:347`) and the brain counts its run's exchanges (`src/homespeaker/brain/service.py:862`); `src/homespeaker/judging/rejudge.py:146` marks a verdict fewer only when the number is above 0 or missing; `tests/test_feedback_recording.py:732` proves it
