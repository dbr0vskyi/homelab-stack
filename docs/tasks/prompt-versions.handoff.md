# Hand-off: prompt-versions

## Problem

The home's seven prompts are files in Git, but a trace does not say which text of which prompt gave an answer, so two wordings cannot be compared in use. Each prompt gets YAML front matter, a name and a version made from its text, every trace names them, `homespeaker prompts` lists them, a guide explains them to the owner and a record says why there is no registry.

## Gaps closed

- G1: `docs/specs/prompts.spec.md` (PRM-B1 to PRM-B7, PRM-B10 to PRM-B14)
- G2: `docs/specs/prompts.spec.md` (PRM-B15, PRM-B16)
- G3: `docs/specs/agent-traces.spec.md` (TRACE-B14 to TRACE-B18); the attribute names are in `docs/research/openinference-and-phoenix-prompt-attributes.rsrch.md`
- G4: `docs/specs/agent-traces.spec.md` (TRACE-B19)
- G5: `docs/specs/text-agent-instructions.spec.md` (AGT-B5, AGT-AC5, a scenario of AGT-B60): the voice agent sends the text of the prompt `voice-agent`, which holds no front matter (PRM-B4)
- G6: `docs/specs/prompts.spec.md` (PRM-B6, PRM-B7) and `docs/specs/agent-evaluation.spec.md` (AEV-B8, AEV-AC8)
- G7: `docs/specs/prompts.spec.md` (PRM-B8)
- G8: `docs/specs/prompts.spec.md` (PRM-B9)
- G9: `docs/adr/prompts-stay-in-git-without-a-registry.adr.md`
- G10: `docs/specs/prompts.spec.md` (PRM-B17, PRM-B18)

## Uncertainties closed

- U1: Assumed: option a, as no owner answer reached this step: the hand-over line, the follow-up instruction and both closing lines of a limit are named (TRACE-B15). If wrong: a trace names a text the owner did not care about, and the two closing lines leave TRACE-B15 and its tests.
- U2: Assumed: option a: each added line has a fixed name and a version made from its words, and stays in code (TRACE-B15, TRACE-B16). If wrong: the lines move into prompt files later, or their versions are dropped.
- U3: Assumed: option a: a block that nothing closes reads as no file (PRM-B10); under a closed block that is not YAML the text is sent and the fields are empty (PRM-B11). If wrong: a typing mistake stops answers or sends front matter to the model until it is mended.
- U4: Assumed: option a: only prompts that a request carried are listed (TRACE-B19). If wrong: filtering by a version finds too few or too many traces.
- U5: Answered: `llm.prompt_template.version` holds a version and `prompt.id` an identifier, each one text, and Phoenix 23.2.0 filters a nested key of `metadata` (`docs/research/openinference-and-phoenix-prompt-attributes.rsrch.md`, F1 to F5). Assumed, as no source gives a form: several values on one call are comma-joined, and `metadata` holds an object `prompts`. If wrong: the form in TRACE-B14, TRACE-B19 and the guide changes.
- U6: Answered: a system text holds more than the prompt's body: the voice agent's added lines and follow-up instruction (`src/homespeaker/agent.py`, lines 128-131), a second prompt for `chat-tasks` (`src/homespeaker/brain/assistant.py`, lines 263-267) and, in the brain, Deep Agents' own text after ours (deepagents 0.7.55, `deepagents/graph.py`, which does not strip the caller's string). So criterion 2 is stated as the body held unchanged within the system text (PRM-B5), and as equality for the voice agent (AGT-B5).

## Changed documents

- `docs/specs/prompts.spec.md`: new
- `docs/specs/text-agent-instructions.spec.md`: new, split from the text agent's spec; AGT-B5, AGT-AC5 and a scenario of AGT-B60 are reworded, the other behaviours and criteria are moved
- `docs/specs/text-agent.spec.md`: what moved is gone; one `Does not own` row names its new owner
- `docs/specs/agent-traces.spec.md`: TRACE-B14 to TRACE-B19, TRACE-AC13 to TRACE-AC20, the Purpose and the two lists
- `docs/specs/agent-evaluation.spec.md`: AEV-B8, AEV-AC8 and the `Depends on` rows
- `docs/specs/overview.spec.md`: the Purpose names the two new specs
- `docs/specs/voice-hand-over.spec.md`: `Depends on` rows, for the split
- `docs/specs/follow-up-turn.spec.md`: list rows, for the split
- `docs/specs/conversation-memory.spec.md`: list rows, for the split
- `docs/specs/weather-forecast-tool.spec.md`: a list row, for the split
- `docs/adr/prompts-stay-in-git-without-a-registry.adr.md`: new
- `docs/research/openinference-and-phoenix-prompt-attributes.rsrch.md`: new

## Decisions

- U1: default taken a: a model call's entry names every instruction that code adds, the closing lines of a limit included
- U2: default taken a: an added line has a fixed name and a version made from its words, and stays in code
- U3: default taken a: a block that nothing closes fails as a file that cannot be read, and under a closed block that is not YAML the text is sent
- U4: default taken a: a turn's or a run's own entry lists the prompts that a request carried
- Prompts stay in Git with no registry (stated by the task; the decision record says when that changes)
- The text agent's instruction behaviours moved, with their ids, to `text-agent-instructions.spec.md`: their spec was over the limit of 400 lines and 30 KB before this task, which changes AGT-B5
- The added lines are named `hand-over`, `follow-up`, `closing-answer` and `closing-report`
- Several names or versions on one call are comma-joined; the own entry maps each prompt's name to its version under `metadata.prompts`

## Inferred behaviours

- PRM-B8: read in `src/homespeaker/agent.py` (lines 127-131), `src/homespeaker/brain/assistant.py` (lines 263-291, 367, 408, 437-439) and `src/homespeaker/unanswered/check.py` (lines 71-77); tested for the voice agent (`tests/test_agent.py`, lines 161-178)
- PRM-B9: tested for the voice agent (`tests/test_stages.py`, lines 145-194); read for the rest in `src/homespeaker/cli.py` (lines 73-89, 139), `src/homespeaker/brain/assistant.py` (lines 253-296, 331-337, 367, 408), `src/homespeaker/brain/service.py` (lines 291-351, 404-423) and `src/homespeaker/unanswered/notes.py` (lines 158-190); that no model is asked first is read in `src/homespeaker/agent.py` (lines 127-145) and `src/homespeaker/unanswered/check.py` (lines 71-77)
- PRM-B10: the default of U3
- PRM-B13, its part on an added line's name, and PRM-B14: follow from criterion 4 with the names and the comma of TRACE-B14 and TRACE-B15
- PRM-B18, its scenario on running services: read in `config/gateway/Dockerfile` (lines 15-16), which copies the prompts into the image
- TRACE-B17: the triage note's assumption A3; read in `src/homespeaker/brain/assistant.py` (lines 210-226) and `src/homespeaker/voice/stages.py` (lines 91-101)
- TRACE-B19, two texts of one prompt: criterion 6 with the second asking of a hand-over, read in `src/homespeaker/gateway/hand_over.py` (lines 95-101, 125-131)

## Open questions

- None

## Left to the plan

- Where the body starts after the closing line, and how line endings and a byte order mark are read, so that the text is what was sent before and two machines give one version (U7)
- What `load` and `homespeaker prompts` do outside `make check` with a missing or unknown field, a repeated name or a file that cannot be read, and the order and layout of the listing (U8)
- `homespeaker eval` reads the text of its fingerprint once at the start, while turns read it again (U9)
- How `load` finds a file by name (front matter or one registry): `make check` must still see a file with no front matter (PRM-B12), and a file whose YAML cannot be read is still asked for by name (PRM-B11)
- Empty field values, the form of `used_by`, a `model_setting` that names no setting, an empty text
- One read per use gives text, version and fields together, so that a file replaced mid-way cannot give another text's version (TRACE-B18)
- The task's names are not in the specs: `homespeaker.prompts` is the only reader of a prompt file, with `load`, `text`, `version` and `fingerprint`
- No test counts or lists the prompts, and the lasting test of criterion 2 pins no wording or hash; the one comparison with the base commit goes in the code report
- PRM-B9 holds today because a run reads every prompt that its requests can carry before the first request (`src/homespeaker/brain/assistant.py`, lines 263-271, 287-292, 367, 408), the researcher's also where no researcher is asked. Loading a prompt only when it is first sent would break it
- A missing brain `instructions.md` or researcher file also keeps sent results and reminders out of a chat's memory, because the graph that only writes and reads memory reads both (`src/homespeaker/brain/assistant.py`, lines 298-337; `src/homespeaker/brain/service.py`, lines 602-614, 775-785). No behaviour states it, as such a note is no turn, run, check or evaluation, and no test pins it; criterion 9 says "as today"
- A new field of a call record needs a default: kept tasks build records from stored JSON (`src/homespeaker/brain/tasks.py`, line 223), and older code cannot read a record that holds a field it does not know
- How a brain call's record learns what its request carried: the recorder ignores the messages it is given today, and a closing line is added by the limits
- A voice request that got no reply is recorded in the agent, which knows what it carried (`src/homespeaker/agent.py`, lines 234-242); the catch-all of a turn (`src/homespeaker/voice/stages.py`, lines 93-101) also records errors where nothing was sent
- Whether `metadata` of a turn or run whose requests carried no prompt holds an empty `prompts` or none
- A further line that code adds and that arrives from `main` needs its own name in TRACE-B15 (criterion 4)
- `homespeaker prompts` shows the settings of the process that runs it, which may differ from those of a running service
- The guide: short and plain; its steps to change a prompt include seeing the new version with `homespeaker prompts`, `make check` and rebuilding the images on the server; `README.md` lists the guides by hand
- Keep changes outside `homespeaker.prompts` small: other work changes `tracing.py`, `gateway/turn.py` and `gateway/hand_over.py`

## Reach

- `src/homespeaker/cli.py` (lines 73-89, 93-162, 395-452): `ask` catches only a failed model call, `eval` reads the voice prompt for its fingerprint, and the subcommands are declared here
- `src/homespeaker/brain/recorder.py` (lines 117-184): builds the brain's call records
- `src/homespeaker/brain/limits.py` (lines 88-101, 360-459): holds the closing lines and adds them to requests
- `src/homespeaker/brain/tasks.py` (lines 212-223): stores call records and builds them again
- `src/homespeaker/brain/messages.py` (lines 47-88): a run's reply carries its call records over a socket, ignoring unknown keys
- `src/homespeaker/brain/service.py` (lines 298-343, 588-615, 775-784): reads and writes memory through a graph that reads prompt files
- `src/homespeaker/records.py` (lines 30-57): the records of a call, with no field for a prompt
- `src/homespeaker/unanswered/check.py` (lines 23, 71-77): reads and sends the check's prompt
- `src/homespeaker/unanswered/notes.py` (lines 139-190): keeps no case when the check fails
- `src/homespeaker/voice/stages.py` (lines 79-102): records a failed call for any error of a turn
- `src/homespeaker/evaluation/report.py` (lines 142-154): makes the fingerprint of the instructions
- `config/gateway/Dockerfile` (lines 15-16): copies `src` into the image of the gateway, the bot and the brain

## Reading list

- `docs/specs/prompts.spec.md` (PRM-B1 to PRM-B18): what a prompt, its name and its version are
- `docs/specs/agent-traces.spec.md` (TRACE-B14 to TRACE-B19): what a trace says of prompts
- `docs/specs/text-agent-instructions.spec.md` (AGT-B5, AGT-B60): what the voice agent sends
- `docs/specs/agent-evaluation.spec.md` (AEV-B8, AEV-AC8, AEV-B22): the report's fingerprint
- `docs/specs/voice-hand-over.spec.md` (HAND-B5, HAND-B15): the gateway's line and the second asking
- `docs/specs/brain-limits.spec.md` (BLIM-B9): the closing request
- `docs/adr/prompts-stay-in-git-without-a-registry.adr.md` (lines 1-67): why there is no registry, which the guide explains
- `docs/research/openinference-and-phoenix-prompt-attributes.rsrch.md` (F1 to F5): the attribute names and how Phoenix filters
- `src/homespeaker/instructions.md` (lines 1-11): the prompt `voice-agent`
- `src/homespeaker/brain/instructions.md` (lines 1-20): the prompt `chat-agent`
- `src/homespeaker/brain/chat_tasks_instructions.md` (lines 1-6): the prompt `chat-tasks`
- `src/homespeaker/brain/background_instructions.md` (lines 1-18): the prompt `background-task`
- `src/homespeaker/brain/researcher_instructions.md` (lines 1-10): the prompt `researcher`
- `src/homespeaker/brain/voice_instructions.md` (lines 1-17): the prompt `voice-research`
- `src/homespeaker/unanswered/instructions.md` (lines 1-63): the prompt `answer-check`
- `src/homespeaker/agent.py` (lines 31, 40-53, 99-145, 217-250): the voice prompt, the follow-up instruction and the call records
- `src/homespeaker/brain/assistant.py` (lines 185-226, 253-296, 331-337, 353-415, 437-439): where the brain's prompts are read and put together
- `src/homespeaker/brain/service.py` (lines 291-343, 404-429): a message reads memory before its run and a task does not, which the tests of a missing prompt meet (PRM-B9)
- `src/homespeaker/brain/limits.py` (lines 88-101, 360-459): the closing lines
- `src/homespeaker/brain/recorder.py` (lines 50-184): where a brain call is recorded
- `src/homespeaker/records.py` (lines 22-57): the call records
- `src/homespeaker/hand_over_tool.py` (lines 9-15): the gateway's line
- `src/homespeaker/gateway/turn.py` (lines 594-603): where the line is given to a turn
- `src/homespeaker/gateway/hand_over.py` (lines 93-131): the calls of a second asking join one trace
- `src/homespeaker/voice/stages.py` (lines 79-102): the failed call of a turn
- `src/homespeaker/tracing.py` (lines 113-188, 250-391): where entries get their attributes and `metadata`
- `src/homespeaker/unanswered/check.py` (lines 23, 71-77): the check's request
- `src/homespeaker/cli.py` (lines 29-51, 73-89, 134-148, 395-452): settings, `ask`, the fingerprint of `eval` and the subcommands
- `src/homespeaker/settings.py` (lines 140-182, 221-238): the model settings and how settings are shown without a secret
- `tests/test_agent.py` (lines 161-191, 318): compare the system text with the whole file
- `tests/test_agent_evaluation.py` (lines 453-468): patches the path of the voice prompt and compares the fingerprint
- `tests/test_eval_report.py` (lines 185-202): the fingerprint of the instructions
- `tests/test_stages.py` (lines 110, 145-194): a missing prompt file
- `tests/test_gateway_hand_over.py` (lines 361, 402): instructions with the gateway's line
- `tests/test_gateway_follow_up.py` (lines 471-476): instructions of a follow-up
- `tests/test_brain_agent.py` (lines 271-298): writes a brain prompt file
- `tests/test_brain_tasks.py` (lines 257-300): reads the system text of a task's requests
- `tests/test_tracing.py` (lines 175-198, 256-266, 815-906): exact attributes of entries, which new attributes change
- `tests/test_brain_records.py` (lines 996-1016): attributes of the brain's calls
- `tests/fake_claude_brain.py` (lines 144-146): joins the system blocks of a brain request
- `tests/test_readme.py` (lines 27-41): how a test checks a guide
- `docs/setup-guide.md` (lines 244-283): the part on traces, next to which the guide belongs
- `README.md` (lines 132-140): the list of guides
