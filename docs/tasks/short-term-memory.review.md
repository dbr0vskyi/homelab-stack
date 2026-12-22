# Review: short-term-memory

## Findings

1. `tests/test_eval_sample.py:27` not blocking: the docstring of `_blocks` says it gives the blocks "without their indentation in a list", but the function removes no indentation and matches only fences that start at column 0
2. `src/homespeaker/gateway/turn.py:398` not blocking: `_AgentStage` writes the private attribute `turn._answer` of another class, while the stages otherwise act on a turn through its public names (`fail`, `question`, `agent`)
3. `evals/README.md:31` not blocking: writing `earlier` is added as step 6, after step 5 that loads the file to check its format and after the example of steps 1 to 4, so a reader who follows the steps in order checks the file before adding the field
4. `CHANGELOG.md:16` not blocking: the Unreleased section names neither the speaker's memory of earlier exchanges nor the case field `earlier`, though it lists the other features of the gateway and the evaluation
5. `docs/adr/cut-short-answers-are-remembered-whole.adr.md:15` not blocking: "Current state" says in the present tense that a wake word ends the turn without noting whether any answer audio was sent, which this same change makes false (`src/homespeaker/gateway/turn.py`, `remember`)

## Examined


1. `src/homespeaker/agent.py:95` earlier exchanges become user and assistant messages, in the order given, before the question, and an empty sequence leaves only the question; `tests/test_agent.py:210` reads the messages sent, with and without them and after a tool call
2. `src/homespeaker/gateway/turn.py:117` the exchanges are read when the turn is made, from one conversation with a quiet time of 300 seconds (`src/homespeaker/gateway/service.py:89`); `tests/test_gateway_memory.py:55` covers 300 seconds, 301 seconds, another conversation id and a lost connection
3. `src/homespeaker/conversation.py:35` the deque holds at most 4 exchanges and drops the oldest; `tests/test_gateway_memory.py:83` shows that of six turns the sixth question is given the second to the fifth exchange
4. `src/homespeaker/gateway/turn.py:397` an answer equal to the could-not-finish text is never kept, `remember` refuses a failed turn, and a turn without speech or words has no answer to keep; `tests/test_gateway_memory.py:97` and `tests/test_gateway_memory.py:278` show these cases
5. `src/homespeaker/gateway/turn.py:164` `remember` needs both a finished answer and audio sent, and a wake word calls it before the turn ends (`src/homespeaker/gateway/service.py:199`); the firmware's `interrupt` script reports `barge_in` and sends no stop request; `tests/test_gateway_memory.py:132` and `tests/test_gateway_memory.py:160` cover both ways of a wake word, after and before audio
6. `src/homespeaker/instructions.md:7` lines 7 and 8 say what earlier answers are for, that a question with its own stop or line or about something else stands on its own, and that the tool is called again for trams without repeating a time; `tests/test_agent.py:195` asserts the sentences
7. `src/homespeaker/conversation.py:44` both texts of an exchange are left out of its printed form, the module writes no file and logs nothing, and the gateway logs the answer at DEBUG only; `tests/test_conversation.py:94`, `tests/test_conversation.py:110` and `tests/test_gateway_privacy.py:71` show it
8. `src/homespeaker/conversation.py:49` each conversation has a deque of its own and `clear` empties it at once; `tests/test_conversation.py:68` and `tests/test_conversation.py:81` show both
9. `src/homespeaker/evaluation/runner.py:13` a case's `earlier` items are turned into exchanges and passed to the function, which `src/homespeaker/agent_evaluation.py` gives to `run_turn`; the strict case model refuses a wrong format (`tests/test_eval_cases.py`), `tests/test_agent_evaluation.py:81` shows the messages of an eval run, and `evals/README.md:31` explains the field with an example
10. `evals/golden.yaml:1` the file is not in the change's file list or diff

## Earlier review

1. `src/homespeaker/gateway/turn.py:383` blocking: missing result under criterion 2. The conversation is read only after the next question has been recorded and transcribed, so the 5 minutes run up to the agent call and not up to the moment the question is asked. A wake word at 4 min 55 s after an answered turn, with a few seconds of speech and speech-to-text after it, gets no earlier exchange, although the question was asked within 5 minutes. No test moves the clock between the wake word and the transcript to show this boundary; taking the exchanges when the turn starts (after the old turn was remembered) would keep it. Visit: built
2. `src/homespeaker/instructions.md:7` not blocking: the two sentences on this line pull against each other. "what about line 4?" is given as an example of a question that refers to earlier ones, and the next sentence says that a question that names its own line stands on its own. The model may answer that follow-up without the stop of the earlier question.
3. `docs/adr/cut-short-answers-are-remembered-whole.adr.md:15` not blocking: `Current state` says that a wake word ends the turn without noting whether any answer audio was sent (`service.py` `barge_in`, `turn.py` `end`). This change makes that false: the turn now notes it (`_audio_sent`) and `_end_turn` calls `remember` on a wake word. The sentence does not say that it describes the code before the change.
