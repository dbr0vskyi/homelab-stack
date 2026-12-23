# Review: ask-the-smart-agent

## Findings

1. `src/homespeaker/gateway/turn.py:366` not blocking: the apology waits for `Let me check.` to be sent whole, so when the hand-over is decided less than the length of those words before the 20 seconds end, the apology begins after the 20 seconds; `play` (line 272) waits in the same way before it checks the deadline, so an answer that is ready just before the deadline can be replaced by the apology. It needs a first model call that takes nearly all of the turn's time, and the wait follows the rule that nothing starts before the words have ended (criterion 3)
2. `src/homespeaker/agent_evaluation.py:55` not blocking: the model of `homespeaker eval` is offered `ask_smart_agent` with the gateway's own description, while criterion 1 says no other program's model is offered the tool. Criterion 11 and AEV-B3 need the stand-in, and the specs name it, so the two criteria are worth reading together
3. `docs/speaker-guide.md:107` not blocking: "An answer that takes longer comes by Telegram instead, while the bot runs" leaves out the case with no `TELEGRAM_ACCOUNTS` set, where the brain ends the run and says it could not finish in time (BASK-B5)
4. `docs/setup-guide.md:66` not blocking: the documents say the text of the handed-over question goes to the brain and to web searches, but not that the earlier questions and answers of the conversation are sent to the brain with it (HAND-B7)
5. `firmware/speaker.yaml:652` not blocking: `speech_playing` is set by the audio of `Let me check.` and is cleared only by an interruption or the end of the turn, so the ring keeps showing speaking through the silent wait for the brain, which can last 12 seconds. This is read from the configuration only; nothing was run on a device
6. `tests/test_gateway_hand_over.py:241` not blocking: the test asserts on real elapsed time (`0.5 < ... < 1.0`, where the pacer's expected value is about 0.78 s), so a stall of about 0.2 s on a loaded machine fails it

## Examined


1. `src/homespeaker/gateway/turn.py:473` the gateway's first asking passes `ask_smart_agent` and the instruction line; the second asking (`hand_over.py:95`), `ask`, `voice-check` and the bot pass neither; `homespeaker eval` passes the tool without the line (finding 2). Tests: `tests/test_gateway_hand_over.py:159`, `tests/test_stages.py:74`
2. `src/homespeaker/gateway/hand_over.py:57` the brain is asked with the transcript, `voice` and the turn's earlier exchanges, and `src/homespeaker/agent.py:181` ends the turn with no further model call. Test: `tests/test_gateway_hand_over.py:177`
3. `src/homespeaker/gateway/hand_over.py:87` the words are started right after the task for the brain, only on the hand-over path; `play` waits for them and the same pacer goes on with the answer. Tests: `tests/test_gateway_hand_over.py:198`, `tests/test_gateway_hand_over.py:215`
4. `src/homespeaker/gateway/hand_over.py:103` `spoken` is used as it is, `text` only for a pending reply with no `spoken`; nothing in the gateway reads a later result. Test: `tests/test_gateway_hand_over.py:258`
5. `src/homespeaker/gateway/hand_over.py:93` only the client's `connection` stage leads to the second asking without the tool; the warning holds stage and kind; other failures are spoken from the reply. Test: `tests/test_gateway_hand_over.py:277`
6. `src/homespeaker/gateway/hand_over.py:80` the wait is the smaller of 12 s and the time left less 2 s; the words do not reschedule the deadline (see finding 1 for the last second). Tests: `tests/test_gateway_hand_over.py:311`, `tests/test_gateway_hand_over.py:329`
7. `src/homespeaker/gateway/turn.py:336` the task for the brain is cancelled however the stages end, and a finished pending reply is left alone; `firmware/speaker.yaml:345` lets "Hey Jarvis" interrupt during the wait because `speech_playing` stays set. Tests: `tests/test_gateway_hand_over.py:343`, `tests/test_gateway_hand_over.py:367`, `tests/test_gateway_hand_over.py:385`
8. `src/homespeaker/gateway/hand_over.py:106` only a reply with no failure is noted for the conversation, and the words do not count as sent answer audio (`turn.py:403`). Test: `tests/test_gateway_hand_over.py:423`
9. `src/homespeaker/gateway/turn.py:209` no entry when the reply is pending or never arrived, otherwise the calls of both agents and the reply, with a failed reply's stage and kind. Test: `tests/test_gateway_hand_over.py:468`
10. `src/homespeaker/gateway/hand_over.py:69` the INFO line holds the duration and the outcome only, the record holds three flags, and the reply is logged at DEBUG. Test: `tests/test_gateway_hand_over.py:515`
11. `src/homespeaker/evaluation/cases.py:141` a case with both values is refused; `agent_evaluation.py:55` reports the hand-over and reaches no brain; `evals/golden.yaml` is not in the change. Tests: `tests/test_agent_evaluation.py:264`, `tests/test_agent_evaluation.py:300`
12. `README.md:71` this, `docs/setup-guide.md:64` and `docs/speaker-guide.md:107` say what is handed over, where its text goes and what it costs (findings 3 and 4). Test: `tests/test_readme.py:69`
13. `src/homespeaker/instructions.md:10` the line about units and minus is replaced and the other weather lines are unchanged. Test: `tests/test_agent.py:296`
