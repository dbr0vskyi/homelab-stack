# Hand-off: checked-claims

## Problem

The smart agent believes a false claim, answers from memory what can change, leaves the direction out of a tram answer, and can run two sentences of a research report together. The fix is in the four prompts of `src/homespeaker/brain/` and in the joining of the researcher's text blocks before the formatting signs are taken out.

## Gaps closed

- G1: `docs/specs/brain-answers.spec.md` (BANS-B18, BANS-B19, BANS-B20)
- G2: `docs/specs/brain.spec.md` (BRAIN-B46, BRAIN-B47)
- G3: `docs/specs/brain.spec.md` (BRAIN-B50)
- G4: `docs/specs/brain-research.spec.md` (BRES-B2). The triage note names Brain as owner; `brain.spec.md` was at its size budget, so the researcher's behaviours moved to a spec of their own
- G5: `docs/specs/brain-research.spec.md` (BRES-B4)
- G6: `docs/specs/brain-research.spec.md` (BRES-B1, BRES-B3)
- G7: `docs/specs/brain.spec.md` (BRAIN-B48, BRAIN-B49). "Answer simple questions directly" is not a behaviour of its own: BRAIN-B47 takes its place

## Uncertainties closed

- U1: Assumed: option a, the default of the triage note: the mark applies as the task describes it, also to a block that ends in an abbreviation. If wrong: a report now and then gets a full stop in the middle of a sentence, until BRES-B2 is narrowed

## Changed documents

- `docs/specs/brain-research.spec.md`: new. BRAIN-B29 to B32, B36, B38 to B45 and BRAIN-AC21 to AC24, AC29, AC31, AC32 moved in from `brain.spec.md`, unchanged; new BRES-B1 to B4 and BRES-AC1 to AC5
- `docs/specs/brain.spec.md`: new BRAIN-B46 to B50 and BRAIN-AC33 to AC37; the moved behaviours and criteria taken out; a Does-not-own row
- `docs/specs/brain-answers.spec.md`: new BANS-B18 to B20 and BANS-AC8 to AC10; Purpose and Does-not-own rows
- `docs/specs/brain-formatting-signs.spec.md`: Does-not-own rows, for the moved BRAIN-B38
- `docs/specs/brain-web-addresses.spec.md`: Does-not-own rows, for the moved researcher behaviours
- `docs/specs/overview.spec.md`: the Purpose names `brain-research.spec.md`

## Decisions

- U1: default taken a
- The researcher's behaviours moved by capability to `brain-research.spec.md` and keep their ids (size budget of `brain.spec.md`)

## Inferred behaviours

- BRAIN-B48: read in `src/homespeaker/brain/instructions.md` (line 10), `src/homespeaker/brain/background_instructions.md` (line 10) and `src/homespeaker/brain/voice_instructions.md` (line 10), sent as the system text (`src/homespeaker/brain/assistant.py`, lines 286-334 and 472-483); no test
- BRAIN-B49: read in the "Tram results" line of the same three files (lines 32, 26 and 23), sent the same way; no test
- BRES-B1: tested (`tests/test_brain_formatting_signs.py`, lines 71-101, the replies of a paused turn joined, then the signs taken out) and read (`src/homespeaker/brain/limits.py`, lines 597-614)
- BRES-B3: tested (`tests/test_brain_evaluation.py`, lines 480-501) and read (`src/homespeaker/brain/limits.py`, lines 514-523 and 605-607)
- BANS-B20: the task's "What to build" (`docs/tasks/checked-claims.task.md`, line 12); no criterion asks for it

## Open questions

- A closing request answered without words gives the fixed line of BRES-B3 also when an earlier, paused reply of that turn held words, which are then dropped (`src/homespeaker/brain/limits.py`, lines 515-523 and 606-607). No test pins that case, so no behaviour states it. Options: a) leave it as it is; b) keep the earlier words as the report. Until answered: a

## Left to the plan

- U2: which characters are a sentence end, a bracket and a quotation mark, and whether a block that ends with a closing quotation mark or bracket after its full stop ends a sentence
- U3: two or more whole-sentence blocks before the block that begins with the sign (BRES-B2 speaks of one block; what has no mark stays joined)
- U4: naming directions for several trams, or for no tram, within the 25 words of the spoken part (BRAIN-B20)
- U5: what names the direction when a tram result holds none (unknown stop, no timetable, more than three directions, no direction at all); the result's own message is what the model has (TTOOL-B17)
- Words that end in a comma, semicolon or dash satisfy the task's mark and would leave ",." before the moved sentence. BRES-B2 follows the task's list; excluding them means changing BRES-B2 first
- A moved comma, semicolon or colon leaves the words behind it in lower case ("Members pay nothing. others pay"), since the task changes no other block; no criterion asks for a capital
- A block with formatting signs at its start or end is no whole sentence by BRES-B2, which reads blocks as written
- What "begins with" takes when the next block starts with white space or with "..."
- Words written before a search and after it are joined with nothing between (`src/homespeaker/brain/limits.py`, line 603), so two sentences can run together with no mark to find
- The terminal gets the chat instructions but no reminder or background-task tool (`src/homespeaker/brain/assistant.py`, lines 290-298 and 489-499): the claim rule must read true there
- A claim that the tools cannot show: the reminder list holds only those still to come (`src/homespeaker/brain/reminders.py`, lines 69 and 154-160) and the task list only running or waiting ones (`src/homespeaker/brain/tasks.py`, lines 390-395)
- A check whose tool fails or has nothing to say (weather not available, unknown stop): the answer cannot say whether the claim holds
- A wrong claim about a reminder or a task is corrected without setting, moving or cancelling anything; no criterion asks, and `evals/chat.yaml` (lines 444-449) expects it
- What can change: an earlier answer in the chat about it, a lookup that fails or finds nothing, and several such facts in one message under the limits of BLIM-B2
- CI's `eval-check` (`.github/workflows/ci.yml`, line 40) fails on the pull request until the new scores are committed by hand; `make check` does not run it
- Rewording line 14 of the researcher's instructions can fail the BRAIN-AC31 test (`tests/test_brain_agent.py`, lines 480-492)
- The size of the chat instructions is counted against a request before it is sent (`src/homespeaker/brain/assistant.py`, lines 299-301)

## Reach

- `src/homespeaker/prompts.py` (lines 25-31): maps the prompt names to the four instruction files
- `src/homespeaker/brain/assistant.py` (lines 286-302, 325-336, 390-395 and 441-483): sends the instructions to each model and orders the researcher's middleware
- `src/homespeaker/brain/assistant.py` (lines 336-355 and 508-544): the lone researcher and the spoken answer join blocks again; the stand-in researcher of an evaluation gives its report without the join
- `src/homespeaker/brain/limits.py` (lines 514-523): the closing reply is judged by the same blocks joined
- `src/homespeaker/brain/formatting_signs.py` (lines 55-74): takes the signs out of the joined report line by line
- `src/homespeaker/agent_evaluation.py` (lines 57-75): names these prompts as the parts that a suite measures
- `src/homespeaker/brain/chat_tasks_instructions.md` (line 17): names tram times without live data for feature requests, beside the line of BRAIN-B49

## Reading list

- `docs/specs/brain-research.spec.md` (BRES-B1 to BRES-B4, BRES-AC1 to BRES-AC5): the report's joining and the researcher's quotation rule
- `docs/specs/brain.spec.md` (BRAIN-B46 to BRAIN-B50, BRAIN-AC33 to BRAIN-AC37): the lines for what can change, facts from tools, live times and direction
- `docs/specs/brain-answers.spec.md` (BANS-B18 to BANS-B20, BANS-AC8 to BANS-AC10): the claim rules of the chat instructions
- `docs/specs/text-agent-instructions.spec.md` (AGT-B68, AGT-B69): the voice agent's wording of the direction rule, to carry its sense
- `src/homespeaker/brain/instructions.md` (lines 10, 12, 18, 21 and 32): where the chat rules go and which lines they replace or sit beside
- `src/homespeaker/brain/background_instructions.md` (lines 10 and 26): the direction rule goes beside the tram line
- `src/homespeaker/brain/voice_instructions.md` (lines 10, 18 and 23): the direction rule and the 25-word limit
- `src/homespeaker/brain/researcher_instructions.md` (lines 11-16): where the quotation-mark line goes
- `src/homespeaker/brain/limits.py` (lines 100-110 and 581-614): `ReportWords`, where the blocks are joined
- `src/homespeaker/brain/formatting_signs.py` (lines 55-74): what runs on the joined words afterwards
- `src/homespeaker/brain/assistant.py` (lines 441-463): the middleware order around `ReportWords`
- `tests/test_brain_manners.py` (lines 37-80 and 156-178): the pattern of the instruction tests
- `tests/test_brain_agent.py` (lines 465-508): the tests of the researcher's instructions
- `tests/test_brain_formatting_signs.py` (lines 55-101): how a paused report is scripted and read
- `tests/fake_claude_brain.py` (lines 43-117): how the fake builds replies of several text blocks
