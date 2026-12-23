# Review: fair-answer-check

## Findings

1. `src/homespeaker/brain/recorder.py:228` blocking: wrong result against BREC-B34 and BREC-AC27. A function tool or research `task` that is still at work when the run's time limit or a stop cuts it off does not say `no result`. LangChain's `arun` catches `BaseException` (`langchain_core/tools/base.py:1258`) and calls `on_tool_error` with the `CancelledError`, so the call leaves `_running` with the output `CancelledError`, and `all_tool_calls` never labels it. The reply then holds `CancelledError` as that tool's result. Only a web search left open, which has no such callback, reads `no result`, and it is the only cut-off case the tests cover (`tests/test_brain_reply.py:145`). The voice cut-short test (`tests/test_brain_reply.py:238`) holds a model request, not a tool. Found by reading the code, not by running it. A test that cuts a run while a function tool is at work would show it.
2. `evals/case-checks.yaml:234` not blocking: the made-up web case names a tool `research`, but the brain's reply names that call `task` (`tests/test_brain_reply.py` expects `start_background_task`, `task`, `web_search`, `web_fetch`). The measured set therefore does not show the check the tool name it will really see.
3. `docs/specs/brain.spec.md:293` not blocking: the change adds BRAIN-B34 and BRAIN-AC27, but no test carries `BRAIN-AC27`, although CLAUDE.md asks tests to carry the criterion id they prove.
4. `tests/test_trams_live.py:202` not blocking: the change loosens the timing of a tram test, which has nothing to do with this task.
5. `src/homespeaker/brain/reply_parts.py:39` not blocking: the branch of `_argument` for a value that is not text is never reached from a run, because the recorder stores every argument as `str` (`src/homespeaker/brain/recorder.py:260`). The code and its test (`tests/test_brain_reply.py:311`) add reading for a case that does not occur.

## Examined


1. `src/homespeaker/brain/reply_parts.py:102` `with_basis` puts masked and cut tool calls into the reply of an ended run and fits it to `LINE_BYTES`; the new fields of `Reply` have defaults (`messages.py`). The result text of a cut-off tool is wrong (finding 1).
2. `src/homespeaker/brain/service.py:314` the previous exchange is read from the chat's memory under the conversation's lock, before the run; `telegram/bot.py` passes it and the tool calls to the check, `gateway/hand_over.py` appends the brain's calls, and `_note_run` gives late results of messages the exchange. A background task's result is given none, as CHK-B4 says.
3. `src/homespeaker/unanswered/notes.py:263` the line says `unknown` when no call is known and not all are known to be listed; `unanswered/check.py` sends `tools: null` and `tools_incomplete`, which differs from `[]`.
4. `src/homespeaker/unanswered/instructions.md:19` the instructions say that the assistant knows things by itself and from the chat, that a missing tool result is no reason to doubt, and that only the answer or a contradicting tool result leaves a question unanswered.
5. `evals/case-checks.yaml:227` 15 new `smart-` cases of the named kinds, refusals and half answers among them; the diff only adds lines to the file, so no earlier verdict changes.
6. `tests/test_unanswered_eval.py:168` this test uses a fake model that returns each expected verdict, so it does not measure the check. I saw no result of the operator's 3 runs with the real model in the change.
7. `tests/test_brain_noting.py:614` this test and `tests/test_unanswered_telegram.py:266` look for the words in the journal and in log lines above DEBUG; in the code read, the new fields reach no log call, and the bot's answer and the brain's late message are sent without waiting for the check.

## Earlier review

1. `src/homespeaker/brain/recorder.py:222` blocking: wrong result in a reply. A research task that the money limit refuses before its first request (`brain/limits.py:439`, `_NoRoomForTaskError`) has started the `task` tool, so `on_tool_error` records `_NoRoomForTaskError` as its output, and the reply and the check get that class name. The model is told it was not run (`brain/limits.py:521`), a task refused by the count limit says `not run`, and BREC-B34 and BREC-AC27 say that a refused call's result says it was not run. No test covers this refusal in a reply. Visit: built
2. `src/homespeaker/brain/reply_parts.py:71` not blocking: when the memory ends with a reminder or a background task's result, the reply holds no previous exchange, although the chat has an earlier question and answer. A follow-up sent right after such a message is checked without it. BRAIN-B35 states this on purpose; criterion 2 ("late answers included") can also be read as wanting it.
3. `docs/specs/brain-records.spec.md:64` not blocking: BREC-B35 says "a fixed number of characters" and never says which, so a reader cannot check the boundary of BREC-AC28 (the code uses 2000).
4. `src/homespeaker/unanswered/notes.py:40` not blocking: `Question.earlier` is not `repr=False`, unlike `question`, `answer` and `tool_calls` beside it, and the bot now puts the chat's previous question and answer in it. `Reply.earlier` (`brain/messages.py:65`) is the same. No line that prints either was found.
5. `src/homespeaker/brain/reply_parts.py:39` not blocking: the branch of `_argument` for a value that is not text cannot be reached from a run, as the recorder turns every argument into text (`brain/recorder.py:254`). Only its own unit test uses it.
6. `evals/case-checks.yaml:234` not blocking: the case gives the check a tool named `research`, but the smart agent's research tool is named `task`, so the measured input is not one the program sends.
7. `evals/case-checks.yaml:229` not blocking: no new case has a tool result that contradicts the answer, so the operator's measurement does not exercise the new "contradicts" rule of the instructions.
