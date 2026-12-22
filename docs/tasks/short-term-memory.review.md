# Review: short-term-memory

## Findings

1. `src/homespeaker/gateway/turn.py:383` blocking: missing result under criterion 2. The conversation is read only after the next question has been recorded and transcribed, so the 5 minutes run up to the agent call and not up to the moment the question is asked. A wake word at 4 min 55 s after an answered turn, with a few seconds of speech and speech-to-text after it, gets no earlier exchange, although the question was asked within 5 minutes. No test moves the clock between the wake word and the transcript to show this boundary; taking the exchanges when the turn starts (after the old turn was remembered) would keep it.
2. `src/homespeaker/instructions.md:7` not blocking: the two sentences on this line pull against each other. "what about line 4?" is given as an example of a question that refers to earlier ones, and the next sentence says that a question that names its own line stands on its own. The model may answer that follow-up without the stop of the earlier question.
3. `docs/adr/cut-short-answers-are-remembered-whole.adr.md:15` not blocking: `Current state` says that a wake word ends the turn without noting whether any answer audio was sent (`service.py` `barge_in`, `turn.py` `end`). This change makes that false: the turn now notes it (`_audio_sent`) and `_end_turn` calls `remember` on a wake word. The sentence does not say that it describes the code before the change.

## Examined


1. `src/homespeaker/agent.py:95` each earlier exchange is appended as a user and then an assistant message, in the given order, before the question; with none, the question is the only message; `tests/test_agent.py:211` shows both cases and a tool round
2. `src/homespeaker/gateway/service.py:89` one conversation with a quiet time of 300 s for the device; it is read at `src/homespeaker/gateway/turn.py:383` (finding 1); `tests/test_gateway_memory.py:55` covers 300 s, 301 s and a lost connection, with the clock moved before the wake word only
3. `src/homespeaker/conversation.py:35` a deque with a maximum of 4 keeps the latest, oldest first; `tests/test_gateway_memory.py:78` shows it through the gateway
4. `src/homespeaker/gateway/turn.py:155` nothing is added for a failed turn or without a finished answer and sent audio; `turn.py:394` leaves out `COULD_NOT_FINISH`; `tests/test_gateway_memory.py:92` and `tests/test_gateway_memory.py:269` cover the unfinished answer, a failed model call, no speech, no words and a speech failure after part of the audio
5. `src/homespeaker/gateway/service.py:199` a wake word, reported or starting a turn, remembers before the turn is ended; `firmware/speaker.yaml:449` the script `interrupt` triggers `barge_in` and sends no stop request of its own first; `tests/test_gateway_memory.py:127`, `:151` and `:182` cover after some audio, before any and after all of it
6. `src/homespeaker/instructions.md:7` lines 7 and 8 say what the criterion lists (see finding 2); `tests/test_agent.py:196` asserts the sentences
7. `src/homespeaker/conversation.py:22` `repr=False` on both texts, no file or log call in the module, the answer is logged at DEBUG only (`src/homespeaker/gateway/turn.py:393`); `tests/test_conversation.py:110` and `tests/test_gateway_privacy.py:69` show it
8. `src/homespeaker/conversation.py:49` `clear` empties at once and each conversation has its own deque; `tests/test_conversation.py:81` shows two that share nothing
9. `src/homespeaker/evaluation/cases.py:120` the strict `earlier` list defaults to empty; `src/homespeaker/evaluation/runner.py:13` and `src/homespeaker/agent_evaluation.py:40` pass it to the turn; `evals/README.md:31` explains it with an example; `tests/test_agent_evaluation.py:80` shows it through `homespeaker eval`
10. `evals/golden.yaml:1` the file is not in the file list of the change; `tests/test_golden_cases.py:133` still expects its 20 cases
