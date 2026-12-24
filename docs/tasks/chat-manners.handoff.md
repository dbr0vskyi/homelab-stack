# Hand-off: chat-manners

## Problem

The smart agent guesses where a good answer depends on the person, ends a wish it cannot fulfil with a plain "I can't", gives numbers without meaning and has no set tone, and its researcher sometimes quotes from memory. A chat shall ask back once, offer to note the wish as a feature request and note it on consent, keep the words of a request out of traces and logs, and treat an evaluation as apart from the home.

## Gaps closed

- G1: `docs/specs/brain-answers.spec.md` (BANS-B1 to BANS-B4)
- G2: `docs/specs/brain-answers.spec.md` (BANS-B5, BANS-B6, BANS-B7), extracted from the instructions and narrowed to details that are not personal
- G3: `docs/specs/brain-tasks.spec.md` (BTASK-B30, BTASK-B31)
- G4: `docs/specs/brain-answers.spec.md` (BANS-B8, BANS-B9) for the reason and the nearest help, `docs/specs/brain-feature-requests.spec.md` (BFRQ-B9, BFRQ-B10, BFRQ-B11, BFRQ-B14) for the offer, the consent and when none is made
- G5: `docs/specs/brain-feature-requests.spec.md` (BFRQ-B1, BFRQ-B2, BFRQ-B3)
- G6: `docs/specs/brain-feature-requests.spec.md` (BFRQ-B4 to BFRQ-B8, BFRQ-B12, BFRQ-B13)
- G7: `docs/specs/brain-privacy.spec.md` (BPRV-B1, BPRV-B2), with `docs/specs/brain-records.spec.md` (BREC-B38, BREC-B24, BREC-AC22) now excepting what BPRV-B1 leaves out
- G8: `docs/specs/brain-evaluation.spec.md` (BEV-B12, BEV-B33)
- G9: `docs/specs/brain-evaluation.spec.md` (BEV-B3, BEV-B16, BEV-B34)
- G10: `docs/specs/brain-feature-requests.spec.md` (BFRQ-B15), beside BRAIN-B15, BRAIN-B24 and BTASK-B20
- G11: `docs/specs/brain-answers.spec.md` (BANS-B10 to BANS-B16), one rule for text messages and background tasks
- G12: `docs/specs/brain.spec.md` (BRAIN-B36, BRAIN-AC29)
- G13: no new behaviour: BRAIN-B14 and BRAIN-AC11 in `docs/specs/brain.spec.md` cover it, and BFRQ-B10 (third scenario) says that only the person's agreement counts

## Uncertainties closed

- U1: Assumed: option a, the default of the owner decision, as the owner gave no answer. A question of `homespeaker think` gets the reason and the nearest help (BANS-B8, BANS-B9) and no offer and no tool (BFRQ-B3, BFRQ-B14). If wrong: the offer's instructions move between the chat's prompts and BFRQ-B14 is removed or reworded

## Changed documents

The new rules would have taken `docs/specs/brain.spec.md` past the size limit of 30 KB, and `docs/specs/brain-records.spec.md` was already over it, so the rules went into new specs and three behaviours moved.

- `docs/specs/brain-answers.spec.md`: new, how an answer treats the person (BANS)
- `docs/specs/brain-feature-requests.spec.md`: new, noting a feature request from a chat (BFRQ)
- `docs/specs/brain-privacy.spec.md`: new, what the brain never writes or sends (BPRV), with BREC-B7, BREC-B8, BREC-B36 and BREC-AC6, BREC-AC7, BREC-AC29 moved here unchanged from `docs/specs/brain-records.spec.md`
- `docs/specs/brain-records.spec.md`: BREC-B38, BREC-B24 and BREC-AC22 except what BPRV-B1 leaves out; the moved ids are gone; Purpose and the Depends and Does-not-own rows follow
- `docs/specs/brain.spec.md`: BRAIN-B36, BRAIN-AC29 and Does-not-own rows
- `docs/specs/brain-tasks.spec.md`: BTASK-B30, BTASK-B31, BTASK-AC21 and a Does-not-own row
- `docs/specs/brain-evaluation.spec.md`: BEV-B3, BEV-B12, BEV-B16 changed, BEV-B33, BEV-B34, BEV-AC22, BEV-AC23 and Depends rows
- `docs/specs/agent-traces.spec.md`: one Does-not-own row now names `docs/specs/brain-privacy.spec.md`
- `docs/specs/overview.spec.md`: names the three new specs

## Decisions

- U1: default taken a

## Inferred behaviours

- BANS-B3: asked by the task text (`docs/tasks/chat-manners.task.md` line 9), by no criterion
- BANS-B5, BANS-B6: read in `src/homespeaker/brain/instructions.md` (line 16); the task text (line 9) keeps them for details that are not personal
- BANS-B7: read in `src/homespeaker/brain/instructions.md` (line 15); kept by the task text (line 11)
- BTASK-B31: read in `src/homespeaker/brain/background_instructions.md` (line 14)
- BFRQ-B11: task text (line 19)
- BFRQ-B12, BFRQ-B13: task text (line 18)
- BFRQ-B14: the default of the owner decision U1
- BEV-B33: task text (line 21, `named_arguments`) and the triage assumption A5

## Open questions

- None

## Left to the plan

- U2: an ability on no list must end in the state "not kept" (BFRQ-B6); whether the tool's own signature lets the value through to `keep` is the plan's
- U3: what stands where the arguments were (nothing or a fixed mark), in the reply, the trace and the refused-call record (BPRV-B1)
- U4: which library log lines at `DEBUG` hold a request, and in which commands they are held back (the service and `homespeaker eval`; `think` goes through the service) (BPRV-B2)
- U5: how a test sees that keeping holds nothing up (BFRQ-B5). The adapter wraps a synchronous function and the registry calls it directly (`src/homespeaker/brain/assistant.py` lines 161-179, `src/homespeaker/tools.py` lines 72-73), so an `async def` tool would not be awaited as they stand
- Where the offer's instructions live: they must reach a chat message and not `think` (BFRQ-B9, BFRQ-B14), while the BANS rules must reach `think` too. `chat-tasks` is the only prompt added under exactly that condition (`assistant.py` lines 286-288); a new prompt file would need a suite to name it (BEV-B32), and no case file changes
- `instructions.md` line 17 also says never to claim a thing done that no tool result shows; no spec states it and no criterion changes it, so keep it when that line is rewritten
- A run cancelled while a request is being written (time limit, stop, cancel): the write may still finish, so the line that BFRQ-B15 needs is best recorded where the request is kept
- Two calls at once for one ability may both be told "noted", as keeping is not atomic (FREQ-B4); two calls in one message keep two requests (A7: no limit of their own)
- A declined offer, and a later, different matter after one asked-back question: no rule says whether the offer is made again; "once" is per question (BANS-B2)
- A crash or power cut after a request was noted is told to nobody (BASK-B13), as for reminders
- A voice question gets none of these rules (voice instructions are out of scope), and its researcher rule does not exist: the voice model searches by itself (BRAIN-B17)
- An unfinished note that names only a noted request holds fixed words, so BADDR-B1 keeps page reading open after it; `web_addresses.py` lines 111-113 count every note that goes on as text of the web, so that line must count as fixed
- The new tool's name belongs in `OWN_TOOLS` (`web_addresses.py` lines 28-40): its result is a fixed state, and BADDR-B1 keeps results of the brain's own tools free of the web
- The prompt edits make the accepted `chat` score stale, so the merge check fails until the owner's real-model run is committed (A1, SCORE-B11); the run itself makes no real-model call
- `docs/setup-guide.md` (lines 205-229) describes feature requests but not how one comes to be noted (in a chat, after the person agrees); no criterion asks for that text
- The cases the task names as at risk (`docs/tasks/chat-manners.task.md` line 45) bound the wording; in particular long work that names what to research must still start without a question (A2)

## Reach

- `src/homespeaker/brain/assistant.py` (lines 376-381): the memory graph is built with the tools of a chat, so it carries the new one
- `src/homespeaker/brain/assistant.py` (lines 471-491): where a text message's tools are built; `terminal` withholds reminders there
- `src/homespeaker/tools.py` (lines 59-79): the registry calls a tool's function and turns its value or exception into the model's result
- `src/homespeaker/brain/limits.py` (lines 534-563): records a refused call with its arguments, also of a tool the agent was not offered
- `src/homespeaker/brain/web_addresses.py` (lines 28-40, 101-118): which tool results and notes count as free of the web
- `src/homespeaker/brain/reminders.py` (lines 125-173): the tool that tells a run of a change, whose line holds the reminder's text, which a request's line must not
- `src/homespeaker/unanswered/notes.py` (lines 198-208): the case check reads each call's name and result, so the state must tell noted from not kept (CHK-B17)
- `src/homespeaker/logs.py` (lines 159-174): `withheld` already keeps named loggers quiet, a candidate for the library lines
- `src/homespeaker/unanswered/cases.py` (lines 38-54): the closed list `Ability`
- `src/homespeaker/prompts.py` (lines 23-32): the fixed list of prompt names, which a new prompt joins
- `src/homespeaker/agent_evaluation.py` (lines 58-64): the sets of prompts a suite may measure
- `tests/test_brain_agent.py` (lines 54-64, 498-552, 603): exact tool sets per agent, and a pattern on the researcher's instructions
- `tests/test_brain_records.py` (lines 986-1025): asserts the arguments in a trace's tool entries

## Reading list

- `docs/specs/brain-answers.spec.md` (BANS-B1 to BANS-B16): the rules for the chat and background instructions
- `docs/specs/brain-feature-requests.spec.md` (BFRQ-B1 to BFRQ-B15): the tool, the offer and the unfinished note
- `docs/specs/brain-privacy.spec.md` (BPRV-B1, BPRV-B2): what of a call never leaves the run
- `docs/specs/brain-records.spec.md` (BREC-B24, BREC-B38): the reply and trace entries that now except it
- `docs/specs/brain-evaluation.spec.md` (BEV-B3, BEV-B12, BEV-B16, BEV-B33, BEV-B34): what an evaluation must do with the tool
- `docs/specs/brain-tasks.spec.md` (BTASK-B30, BTASK-B31): what the background instructions must still say
- `docs/specs/brain.spec.md` (BRAIN-B14, BRAIN-B24, BRAIN-B36): the data rule, the unfinished note of reminders and the researcher's sourcing
- `docs/specs/feature-requests.spec.md` (FREQ-B1, FREQ-B3 to FREQ-B6, FREQ-B18): what `keep` does and returns
- `docs/specs/brain-web-addresses.spec.md` (BADDR-B1, BADDR-B2): when a note keeps page reading open
- `src/homespeaker/brain/instructions.md` (lines 7-26): the chat instructions to change
- `src/homespeaker/brain/chat_tasks_instructions.md` (lines 1-12): the chat-only part of the instructions
- `src/homespeaker/brain/background_instructions.md` (lines 7-24): where numbers and tone are added
- `src/homespeaker/brain/researcher_instructions.md` (lines 7-16): where the sourcing rule goes
- `src/homespeaker/brain/assistant.py` (lines 154-179, 259-301, 471-491): prompts and tools chosen per message, and the tool adapter
- `src/homespeaker/brain/service.py` (lines 317-339, 380-391, 884-888): the unfinished note, chat-only tools and the hold on library log lines
- `src/homespeaker/brain/recorder.py` (lines 85-87, 112-133, 249-260, 294-319): every place that keeps a call's arguments, and `changes`
- `src/homespeaker/brain/reply_parts.py` (lines 38-50): the calls as a reply holds them
- `src/homespeaker/tracing.py` (lines 363-381): a tool call's trace entry
- `src/homespeaker/brain/evaluation.py` (lines 124-166, 172-195, 221-227): the temporary data folder, the chat run and what the harness gets
- `src/homespeaker/unanswered/requests.py` (lines 32-45, 109-149): `keep` and its states
- `tests/test_brain_evaluation.py` (lines 226-268, 682-741): the harness arguments and that the home is untouched
- `tests/test_brain_tasks.py` (lines 269-301): what a background task is sent
- `tests/test_prompts_sent.py` (lines 86-93): chat text followed by chat-tasks text
- `evals/chat.yaml` (lines 58-116, 175-181, 227-235): the cases the manners must not break
- `evals/background.yaml` (lines 27-34): the case that wants no question back
