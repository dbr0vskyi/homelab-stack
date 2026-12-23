# Review: fair-answer-check

## Findings

1. `src/homespeaker/brain/recorder.py:222` blocking: wrong result in a reply. A research task that the money limit refuses before its first request (`brain/limits.py:439`, `_NoRoomForTaskError`) has started the `task` tool, so `on_tool_error` records `_NoRoomForTaskError` as its output, and the reply and the check get that class name. The model is told it was not run (`brain/limits.py:521`), a task refused by the count limit says `not run`, and BREC-B34 and BREC-AC27 say that a refused call's result says it was not run. No test covers this refusal in a reply.
2. `src/homespeaker/brain/reply_parts.py:71` not blocking: when the memory ends with a reminder or a background task's result, the reply holds no previous exchange, although the chat has an earlier question and answer. A follow-up sent right after such a message is checked without it. BRAIN-B35 states this on purpose; criterion 2 ("late answers included") can also be read as wanting it.
3. `docs/specs/brain-records.spec.md:64` not blocking: BREC-B35 says "a fixed number of characters" and never says which, so a reader cannot check the boundary of BREC-AC28 (the code uses 2000).
4. `src/homespeaker/unanswered/notes.py:40` not blocking: `Question.earlier` is not `repr=False`, unlike `question`, `answer` and `tool_calls` beside it, and the bot now puts the chat's previous question and answer in it. `Reply.earlier` (`brain/messages.py:65`) is the same. No line that prints either was found.
5. `src/homespeaker/brain/reply_parts.py:39` not blocking: the branch of `_argument` for a value that is not text cannot be reached from a run, as the recorder turns every argument into text (`brain/recorder.py:254`). Only its own unit test uses it.
6. `evals/case-checks.yaml:234` not blocking: the case gives the check a tool named `research`, but the smart agent's research tool is named `task`, so the measured input is not one the program sends.
7. `evals/case-checks.yaml:229` not blocking: no new case has a tool result that contradicts the answer, so the operator's measurement does not exercise the new "contradicts" rule of the instructions.

## Examined


1. `src/homespeaker/brain/reply_parts.py:102` `with_basis` masks, cuts and adds the run's tool calls, then drops the last ones if the line would be too long; `Reply.tool_calls` is empty by default (`brain/messages.py:61`), and `tests/test_brain_reply.py` covers researcher calls, cutting and the line limit (see finding 1 for the refused task)
2. `src/homespeaker/telegram/bot.py:143` the bot passes the reply's `tool_calls`, `every_tool_call` and `earlier` on and stores none; also read `gateway/hand_over.py` (`given` appends the brain's calls) and `brain/service.py` (a late result of a message gets `run.earlier`, a background task none, as CHK-B4 says)
3. `src/homespeaker/unanswered/check.py:70` unknown tools are sent as `null`, or with `tools_incomplete`, and `[]` means none; the log line says `unknown` (`unanswered/notes.py:263`)
4. `src/homespeaker/unanswered/instructions.md:19` the instructions say that the assistant knows things by itself and from the chat, that a missing tool result is no reason to doubt, and name the two grounds for not answered
5. `evals/case-checks.yaml:229` 15 new `smart-` cases of the named kinds, with refusals and half answers among them; the diff only adds cases, so no expected verdict changes
6. `tests/test_unanswered_eval.py:168` this test runs the command with a fake model that returns the expected verdicts; the measurement with the real model, 3 times, is the operator's and was not examined here
7. `tests/test_unanswered_telegram.py:266` the basis of a reply reaches the check and neither the journal nor a log line above DEBUG; no new log line in the changed code holds a text, and the person gets the same message
