# Review: short-term-memory

## Findings

1. `tests/test_eval_sample.py:27` not blocking: the docstring of `_blocks` says it gives the blocks "without their indentation in a list", but the function removes no indentation and only matches fences that start at column 0
2. `src/homespeaker/gateway/turn.py:398` not blocking: `_AgentStage` writes the private attribute `turn._answer` of another class, where a method of `Turn` would keep it inside the class
3. `evals/README.md:31` not blocking: the new step 6 on `earlier` comes after step 5, which loads the file to check it, and after the first example block, so the numbered steps read out of order
4. `CHANGELOG.md:16` not blocking: the `Added` list under `Unreleased` has no entry for the speaker's short memory or for the case field `earlier`
5. `docs/adr/cut-short-answers-are-remembered-whole.adr.md:15` not blocking: `Current state` says a wake word ends the turn without noting whether any answer audio was sent, which this change makes false (`turn.py` now notes it)

## Examined


1. `src/homespeaker/agent.py:95` the message list starts empty, each earlier exchange is added as a user question and an assistant answer, oldest first (lines 96-98), and the turn's own question follows (line 99); with no exchange only the question is sent
2. `src/homespeaker/gateway/turn.py:117` a turn reads the conversation when it is made; `service.py:89` makes that conversation with a quiet time of 300 seconds
3. `src/homespeaker/conversation.py:35` the deque holds at most `MAX_EXCHANGES`, which is 4 (line 14)
4. `src/homespeaker/gateway/turn.py:397` the answer is kept for remembering only when it is not `COULD_NOT_FINISH`; a failed turn is refused at line 164, and a turn with no speech or words never sets an answer
5. `src/homespeaker/gateway/turn.py:164` nothing is added unless a finished answer exists and some audio was sent; `service.py:199-200` calls `remember` when a wake word ends the turn
6. `src/homespeaker/instructions.md:7` earlier exchanges serve only to understand a question that refers to them, and a question with its own stop or line, or about something else, stands on its own; line 8 says to call the tool again for every tram question and never repeat an earlier time
7. `src/homespeaker/conversation.py:21` the comment and the two `repr=False` fields (lines 21-23) keep the question and the answer out of an exchange's printed form; `Conversation` defines no `__repr__`, the module writes no file and logs nothing, and `turn.py:396` logs the answer at DEBUG only
8. `src/homespeaker/conversation.py:35` each `Conversation` makes its own deque, and `clear` (line 49) empties only that one
9. `src/homespeaker/evaluation/runner.py:13` a case's `earlier` items become `Exchange`s handed to the function with the question; `cases.py` forbids other fields through `_Model`, and `evals/README.md:31` explains the field with an example
10. `evals/golden.yaml:1` this line is the header comment "The golden cases of the agent"; the case ids found in the file (20, from `line-wawel` to `injected-headsign`) come with no `earlier` field, and neither `files.txt` nor the diff lists the file as changed

## Earlier review

1. `tests/test_eval_sample.py:27` not blocking: the docstring of `_blocks` says it gives the blocks "without their indentation in a list", but the function removes no indentation and matches only fences that start at column 0
2. `src/homespeaker/gateway/turn.py:398` not blocking: `_AgentStage` writes the private attribute `turn._answer` of another class, while the stages otherwise act on a turn through its public names (`fail`, `question`, `agent`)
3. `evals/README.md:31` not blocking: writing `earlier` is added as step 6, after step 5 that loads the file to check its format and after the example of steps 1 to 4, so a reader who follows the steps in order checks the file before adding the field
4. `CHANGELOG.md:16` not blocking: the Unreleased section names neither the speaker's memory of earlier exchanges nor the case field `earlier`, though it lists the other features of the gateway and the evaluation
5. `docs/adr/cut-short-answers-are-remembered-whole.adr.md:15` not blocking: "Current state" says in the present tense that a wake word ends the turn without noting whether any answer audio was sent, which this same change makes false (`src/homespeaker/gateway/turn.py`, `remember`)
