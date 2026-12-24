# Hand-off: plain-text

## Problem

The researcher leaves formatting signs of web pages in its reports and, when it finds nothing, adds opening hours that nobody asked for, and a chat's question back sometimes holds two questions. The brain is to take heading signs and paired signs of emphasis or code out of reports and written answers by code, and the check `no_markdown` is to report only what a reader sees as formatting, with a rule of its own.

## Gaps closed

- G1: `docs/specs/brain-formatting-signs.spec.md` (BSIGN-B1 to BSIGN-B6, BSIGN-AC1 to BSIGN-AC4), a new spec: `brain.spec.md` has no room for this capability beside the researcher's rules
- G2: `docs/specs/brain.spec.md` (BRAIN-B38 to BRAIN-B42, BRAIN-AC31)
- G3: `docs/specs/brain.spec.md` (BRAIN-B43 to BRAIN-B45, BRAIN-AC32)
- G4: `docs/specs/brain-answers.spec.md` (BANS-B17, BANS-AC7)
- G5: `docs/specs/evaluation.spec.md` (EVAL-B45, EVAL-B51, EVAL-B52, EVAL-AC47, EVAL-AC53)
- G6: `docs/specs/brain.spec.md` (BRAIN-B37, BRAIN-AC30)
- G7: `docs/specs/brain-privacy.spec.md` (BPRV-B3, BPRV-AC3)
- G8: `docs/specs/brain-evaluation.spec.md` (BEV-B8, BEV-AC6)

## Uncertainties closed

- U1: Assumed: the default a of the owner decision, as no owner answer came: two underscores on each side of one word stay (`__init__`), single ones around one word are taken out (`_rain_`), underscores inside a word stay. If wrong: an emphasis written `__word__` keeps its signs in an answer and passes the check, or a name of code loses or keeps its underscores against the owner's wish, and BSIGN-B4 and EVAL-B52 are rewritten

## Changed documents

- `docs/specs/brain-formatting-signs.spec.md`: new
- `docs/specs/brain.spec.md`: new BRAIN-B37 to BRAIN-B45 and BRAIN-AC30 to BRAIN-AC32; a row in Depends on and in Does not own
- `docs/specs/brain-answers.spec.md`: new BANS-B17 and BANS-AC7
- `docs/specs/evaluation.spec.md`: EVAL-B45 and EVAL-AC47 rewritten; new EVAL-B51, EVAL-B52 and EVAL-AC53; a row in Depends on
- `docs/specs/brain-evaluation.spec.md`: BEV-B8 and BEV-AC6; a row in Depends on
- `docs/specs/brain-privacy.spec.md`: new BPRV-B3 and BPRV-AC3; two rows in Depends on
- `docs/specs/brain-records.spec.md`: the third scenario of BREC-B29, which said that a trace holds the model's words
- `docs/specs/overview.spec.md`: the Purpose names the new spec

## Decisions

- U1: default taken a
- A run's trace holds the answer as the brain gives it, without its formatting signs: the task puts the removal in `Assistant.run` and `run_task`, and the service traces what they return (BREC-B29)

## Inferred behaviours

- BRAIN-B37: stated by the task under "What the code says"; read in `src/homespeaker/brain/assistant.py` (lines 301-310): memory keeps the graph's messages and only the returned string is changed
- BRAIN-B38: read in `src/homespeaker/brain/researcher_instructions.md` (line 14) and `src/homespeaker/brain/assistant.py` (lines 436-458); the clause on a quoted page is from the task under "What to build"
- BRAIN-B39, BRAIN-B40, BRAIN-B41, BRAIN-B42: the same line of the prompt, sent as the researcher's instructions (`src/homespeaker/brain/assistant.py`, lines 438-442)
- BSIGN-B4: the task under "What the code says" and the default of U1; no criterion asks for it
- BSIGN-B5, a pair around a whole address is taken out, and BSIGN-B6, links, table rows, quotations and code fences stay: the task under "What the code says" and "What to build" ("It changes nothing else"), beyond criterion 3
- BPRV-B3: read in `src/homespeaker/brain/assistant.py` (lines 310, 329, 350) and `src/homespeaker/redaction.py` (lines 20-26); no test asserts a masked answer. The order "signs out, then mask" is the task's
- EVAL-B45, the line that begins `* ` and the code fence: the task under "What to build"; criterion 6 does not name them
- EVAL-B52, the names of code: the default of U1; the address is criterion 6's
- BEV-B8: the task under "What the code says"; read in `src/homespeaker/brain/assistant.py` (lines 503-513): the stand-in's report does not pass the researcher's middleware
- BREC-B29, third scenario: read in `src/homespeaker/brain/service.py` (line 781)

## Open questions

- None

## Left to the plan

- U2: whether a heading sign after leading spaces counts. BSIGN-B2 says that the line begins with it; EVAL-B45 keeps "after spaces" for the check, as the check does now (`tests/test_eval_run.py`, line 251). A plan that lets the removal take spaces too changes BSIGN-B2
- U3: how an address is recognised. The specs use the word as `brain-web-addresses.spec.md` defines it (`http://`, `https://`, `www.`, or a name with a dot and an ending followed by `/` and a path)
- Criterion 6, "uses nothing of the cleaning function", is a rule of the code that nobody outside can see: the check and the removal share no function and no pattern
- An answer or a report made of signs only is empty once they are out; the test for "no words" runs before (`src/homespeaker/brain/assistant.py`, lines 534-537)
- Nested pairs (`**_x_**`), `## ## x` and a pair that appears once another is out: how often the removal is applied
- A long report full of lone signs must not make the patterns slow
- Three backticks on one line around words, and a fence of `~~~`, are named by no behaviour
- A late answer to a voice question reaches the owner's chat through the outbox with its signs, as voice answers are out of scope
- The request line of a task's message (BTASK-B16), a reminder's text and the lines that name a run's changes hold words of the model and are no answer: no behaviour takes signs out of them
- The kept end of a task from before the upgrade (BTASK-B21) and messages already in the outbox are sent as they were made
- The reply's previous exchange holds the signs (BRAIN-B37, triage A4) and the case check is given it
- The new `no_markdown` also judges the runs of the text agent's suite `voice-agent`, which has an accepted score
- The check reads voice answers and spoken parts, from which no sign is taken, and finds in a researcher's report the links, tables, quotations and fences that stay
- BRAIN-B44 and BRAIN-B12: the prompt must say whether the other thing that is named comes with a link
- `evals/scores/chat.json` is stale once a chat prompt changes; the owner measures after the run (triage A6)

## Reach

- `src/homespeaker/brain/service.py` (lines 361-372, 488-503, 742-748, 781): takes what `run` and `run_task` return into the reply, the task's message, the case note and the trace
- `src/homespeaker/brain/evaluation.py` (lines 155-157, 173-220): the stand-in's report and the four ways an evaluation asks the assistant
- `src/homespeaker/brain/reply_parts.py` (lines 53-76): reads the previous exchange from the memory
- `src/homespeaker/evaluation/runner.py` (line 151): adds the checks of every answer to each run of every suite
- `tests/test_eval_run.py` (lines 245-277): the cases of `no_markdown`; no case has a pair of underscores or a sum
- `tests/test_brain_manners.py` (lines 71-80): matches "then ask one question" in the chat prompt
- `tests/test_brain_agent.py` (lines 603-613): matches the researcher's prompt by patterns
- `tests/test_brain_evaluation.py` (lines 578-613): the stand-in gives the case's report as it is
- `tests/test_brain_reply.py` (lines 383-409): asserts masking in tool calls and the previous exchange only
- `evals/scores/chat.json` (lines 3-6): holds the hashes of `chat-agent` and `chat-tasks`
- `evals/README.md` (line 29): says that every run is checked for Markdown signs

## Reading list

- `docs/tasks/plain-reports.task.md` (lines 9-23): what to build and what the code says
- `docs/specs/brain-formatting-signs.spec.md` (BSIGN-B1 to BSIGN-B6, BSIGN-AC1 to BSIGN-AC4): what is taken out and what stays
- `docs/specs/brain.spec.md` (BRAIN-B37 to BRAIN-B45, BRAIN-AC30 to BRAIN-AC32): the memory and the researcher's instructions
- `docs/specs/brain-answers.spec.md` (BANS-B17, BANS-AC7): the one question
- `docs/specs/evaluation.spec.md` (EVAL-B45, EVAL-B51, EVAL-B52, EVAL-AC47, EVAL-AC53): the check
- `docs/specs/brain-evaluation.spec.md` (BEV-B8, BEV-AC6): the stand-in's report
- `docs/specs/brain-privacy.spec.md` (BPRV-B3, BPRV-AC3): masking after the removal
- `docs/specs/brain-web-addresses.spec.md` (Purpose, line 5): what an address is
- `src/homespeaker/brain/assistant.py` (lines 278-350, 417-458, 503-537): where answers and reports are returned and the stand-in is built
- `src/homespeaker/brain/limits.py` (lines 105, 579-606): `ReportWords`, which builds the researcher's report
- `src/homespeaker/redaction.py` (lines 20-26): the masking that the removal comes before
- `src/homespeaker/brain/evaluation.py` (lines 64-67, 153-220): the stand-in and the runs
- `src/homespeaker/brain/service.py` (lines 361-372, 488-503, 742-748): where the answers go
- `src/homespeaker/evaluation/checks.py` (lines 43-84): the check that gets a new rule
- `src/homespeaker/brain/researcher_instructions.md` (line 14): the form of the report
- `src/homespeaker/brain/instructions.md` (lines 16-19, 23): asking back and plain text
- `src/homespeaker/brain/chat_tasks_instructions.md` (line 12): the question on an unclear cancel
- `tests/test_eval_run.py` (lines 238-277): how the checks of a suite are tested
- `tests/test_brain_manners.py` (lines 60-80): how prompt rules are asserted
- `tests/test_brain_agent.py` (lines 556-613): a research run end to end
- `tests/test_brain_evaluation.py` (lines 578-613): the stand-in's test
- `evals/README.md` (line 29): the sentence on the checks
