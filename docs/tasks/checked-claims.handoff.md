# Hand-off: checked-claims

## Problem

The smart agent believes a false claim, answers from memory what can change, leaves the direction out of a tram answer, and can run two sentences of a research report together. The fix is in the four prompts of `src/homespeaker/brain/` and in the joining of the researcher's text blocks before the formatting signs are taken out. The review of the code (`docs/tasks/checked-claims.review.md`) rejected the earlier wording of BRES-B2 against criterion 4, so BRES-B2 is rewritten and BRES-B5 is new.

## Gaps closed

- G1: `docs/specs/brain-answers.spec.md` (BANS-B18, BANS-B19, BANS-B20)
- G2: `docs/specs/brain.spec.md` (BRAIN-B46, BRAIN-B47)
- G3: `docs/specs/brain.spec.md` (BRAIN-B50)
- G4: `docs/specs/brain-research.spec.md` (BRES-B2, BRES-B5). The triage note names Brain as owner; `brain.spec.md` was at its size budget, so the researcher's behaviours moved to a spec of their own
- G5: `docs/specs/brain-research.spec.md` (BRES-B4)
- G6: `docs/specs/brain-research.spec.md` (BRES-B1, BRES-B3)
- G7: `docs/specs/brain.spec.md` (BRAIN-B48, BRAIN-B49). "Answer simple questions directly" is not a behaviour of its own: BRAIN-B47 takes its place

## Uncertainties closed

- U1: Answered: the case is left as it is. Criterion 4 (`docs/tasks/checked-claims.task.md`, line 48) says that blocks of one sentence, also with a name or a quotation in capitals, are joined without a change, and a criterion ranks above the default of the triage note. BRES-B5 says how a name, a time or an amount is told from a sentence. If wrong: a sentence with no word of its own in small letters (`NO SMOKING.`) stays joined, and a part of a sentence that has such a word (`Open until 5 p.m.`) gets a full stop in front of it

## Changed documents

- `docs/specs/brain-research.spec.md`: new. BRAIN-B29 to B32, B36, B38 to B45 and BRAIN-AC21 to AC24, AC29, AC31, AC32 moved in from `brain.spec.md`, unchanged; new BRES-B1 to B5 and BRES-AC1 to AC6
- `docs/specs/brain.spec.md`: new BRAIN-B46 to B50 and BRAIN-AC33 to AC37; the moved behaviours and criteria taken out; a Does-not-own row
- `docs/specs/brain-answers.spec.md`: new BANS-B18 to B20 and BANS-AC8 to AC10; Purpose and Does-not-own rows
- `docs/specs/brain-formatting-signs.spec.md`: Does-not-own rows, for the moved BRAIN-B38
- `docs/specs/brain-web-addresses.spec.md`: Does-not-own rows, for the moved researcher behaviours
- `docs/specs/overview.spec.md`: the Purpose names `brain-research.spec.md`

## Decisions

- U1: default a not taken: it gives the stray full stop that criterion 4 and finding 2 of the review refuse. Option b is not taken either, because a list of abbreviations would still move a name or a number that ends with a full stop (`Museum of Clouds.`, `12.`). The mark is BRES-B5
- A sign moves only behind words that end with a letter, a digit or a percent, degree or currency sign (BRES-B2). This is narrower than the endings that the task lists (`docs/tasks/checked-claims.task.md`, line 23), by which a comma, semicolon or dash lets the sign move and gives `,.` (finding 3)
- Blocks of whole sentences in a row count together (finding 1), and a line break before the sentences stays (finding 5); both are in BRES-B2
- The researcher's behaviours moved by capability to `brain-research.spec.md` and keep their ids (size budget of `brain.spec.md`)

## Inferred behaviours

- BRAIN-B48: read in `src/homespeaker/brain/instructions.md` (line 10), `src/homespeaker/brain/background_instructions.md` (line 10) and `src/homespeaker/brain/voice_instructions.md` (line 10), sent as the system text (`src/homespeaker/brain/assistant.py`, lines 286-334 and 472-483)
- BRAIN-B49: read in the "Tram results" line of the same three files (lines 34, 26 and 23), sent the same way
- BRES-B1: tested (`tests/test_brain_formatting_signs.py`, lines 71-101, the replies of a paused turn joined, then the signs taken out) and read (`src/homespeaker/brain/limits.py`, lines 582-629)
- BRES-B3: tested (`tests/test_brain_evaluation.py`, lines 480-501) and read (`src/homespeaker/brain/limits.py`, lines 514-523 and 620-622)
- BANS-B20: the task's "What to build" (`docs/tasks/checked-claims.task.md`, line 12); no criterion asks for it

## Open questions

- A closing request answered without words gives the fixed line of BRES-B3 also when an earlier, paused reply of that turn held words, which are then dropped (`src/homespeaker/brain/limits.py`, lines 515-523 and 621-622; finding 7 of the review). No test pins that case, so no behaviour states it. Options: a) leave it as it is; b) keep the earlier words as the report. Until answered: a

## Left to the plan

- The plan's R1, the two lines of its first table on U3 and on words that end in a comma, semicolon or dash, and its rows 1.1 to 1.3 rest on the earlier BRES-B2. The case `two-sentences-before-the-sign` is now moved, not joined; BRES-AC6 and the new endings of BRES-AC3 need cases; so does the line break of BRES-AC2
- U2: which characters are a sentence end, a bracket, a quotation mark, a dash and a percent, degree or currency sign, and whether a block that ends with a closing quotation mark or bracket after its full stop ends a sentence
- U3: settled by BRES-B2, blocks of whole sentences in a row count together
- U4: naming directions for several trams, or for no tram, within the 25 words of the spoken part (BRAIN-B20)
- U5: what names the direction when a tram result holds none (unknown stop, no timetable, more than three directions, no direction at all); the result's own message is what the model has (TTOOL-B17)
- How the punctuation around a word is set aside before BRES-B5 looks at it (`p.m.,`, `etc.`)
- An empty or white-space-only text block among the sentences or before the sign
- A moved comma, semicolon or colon leaves the words behind it in lower case ("Members pay nothing. others pay"), since the task changes no other block; no criterion asks for a capital (finding 4)
- A block that begins with a formatting sign is no whole sentence by BRES-B2, and words that end with one move nothing: blocks are read as written
- What "begins with" takes when the next block starts with white space or with "..."
- Words written before a search and after it are joined with nothing between (`src/homespeaker/brain/limits.py`, line 618), so two sentences can run together with no mark to find
- The instructions give `a capital` as a thing that cannot change (`src/homespeaker/brain/instructions.md`, line 11), the task's own example; BRAIN-AC34 names a sum only (finding 6)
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

- `docs/specs/brain-research.spec.md` (BRES-B1, BRES-B2, BRES-B5, BRES-AC2, BRES-AC3, BRES-AC6): the rule that changed and its criteria
- `docs/plans/checked-claims.plan.md` (section 0's table, R1, rows 1.1 to 1.3): what rests on the earlier BRES-B2
- `docs/tasks/checked-claims.review.md` (findings 1 to 5): the cases that the new rule answers
- `src/homespeaker/brain/report_sentences.py` (lines 11-48): the endings and the condition that change
- `tests/test_brain_research.py` (lines 38-176): the helper, the moved cases and the cases joined as written
- `src/homespeaker/brain/limits.py` (lines 582-629): the text blocks that are handed to the joining
- `src/homespeaker/brain/formatting_signs.py` (lines 55-74): what runs on the joined words afterwards
- `tests/fake_claude_brain.py` (lines 43-125): how the fake builds replies of several text blocks
- `tests/test_brain_formatting_signs.py` (lines 55-101): how a paused report is scripted and read
- `docs/specs/brain.spec.md` (BRAIN-B46 to BRAIN-B50, BRAIN-AC33 to BRAIN-AC37): the rules of the built rows of the second phase
- `docs/specs/brain-answers.spec.md` (BANS-B18 to BANS-B20, BANS-AC8 to BANS-AC10): the claim rules of the built rows
- `src/homespeaker/brain/instructions.md` (lines 10-12 and 34-35): the chat lines that are built
- `src/homespeaker/brain/background_instructions.md` (lines 26-27): the built direction line
- `src/homespeaker/brain/voice_instructions.md` (lines 23-24): the built direction line
- `src/homespeaker/brain/researcher_instructions.md` (lines 14-15): the built quotation-mark line
- `tests/test_brain_manners.py` (lines 39-90 and 176-225): the built instruction tests
