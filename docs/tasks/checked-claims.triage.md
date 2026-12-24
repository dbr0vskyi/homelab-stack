# Triage: checked-claims

## Task

Source: `docs/tasks/checked-claims.task.md`. Four faults of the smart agent (`src/homespeaker/brain/`): a false claim is believed, what can change is answered from memory, tram answers leave out the direction, and two sentences run together in research reports.

## Acceptance criteria

1. The chat instructions ask to check a claim about trams, the weather, reminders or background tasks with the agent's own tools before a reason is looked for, and to correct it when it is wrong.
2. The chat instructions ask to look up what can change, and leave what cannot change to a direct answer.
3. The instructions for the chat, the background task and a spoken question ask to name the direction or destination in every answer about trams, "no tram" included.
4. A report whose blocks hold a whole sentence inside another one, with the next block beginning with a full stop, a comma, a semicolon or a colon, reads as whole sentences one after the other, with every word kept. Blocks that belong to one sentence, also with a name or a quotation in capitals, are joined without a change.
5. The researcher's instructions ask to put the words of a page in quotation marks as a part of its own sentence.

## Intent

- Goal: what the smart agent tells a person is checked against what its tools or the web say today, a tram answer says where the tram goes, and a research report reads as whole sentences
- In scope: the prompts of `src/homespeaker/brain/` (the chat, the background task, the spoken question, the researcher); joining the researcher's text blocks before the formatting signs are taken out, over all replies of a paused turn; a reason for a claim is looked for on the web only when the claim holds and the person wants it; a wrong claim is corrected kindly with what is true; a line that a new one replaces is removed
- Out of scope: `src/homespeaker/trams/`, `agent.py`, `fixed_trams.py`, `src/homespeaker/instructions.md` (the voice agent), `gateway/`, `telegram/`, `unanswered/` and the case files; the tram tool's result, which already gives directions; joining the blocks of a spoken question's answer (`assistant._answer`); joining a split that has no punctuation mark after it, which only the researcher's instructions address; checking claims in the background task or a spoken question; checking claims that trams, weather, reminders and background tasks cannot tell
- Assumptions:
  - A1: the run changes prompts and code only; the real-model measurements and the new committed scores are made by hand after the run, and `homespeaker eval-check` fails for the changed suites until then, as the task says. If wrong: the run needs model calls with a key and a cost limit of 2.50 dollars
  - A2: the new rules are instructions to the models, proven by tests of the instructions' text, not of the models' behaviour. If wrong: the criteria need real-model runs as their proof
  - A3: the tram tool's directions are already on this branch (TTOOL-B15 to TTOOL-B17 state them). If wrong: the direction rule names directions that no result holds
  - A4: the direction rule carries the sense of the voice agent's AGT-B68 and AGT-B69 only, not the next-tram and named-direction rules of AGT-B70 and AGT-B71. If wrong: two more instructions and their behaviours are missing

## Existing documents

- `docs/specs/brain.spec.md`: the researcher and what its instructions ask of a report (BRAIN-B10, B29 to B32, B36, B38 to B45), the weather tool for every weather question (BRAIN-B25), the voice answer in two parts (BRAIN-B20); nothing about claims, things that can change, tram directions or how the report's blocks are joined
- `docs/specs/brain-answers.spec.md`: how a chat answer asks back, chooses, gives a number and sounds; nothing about a false claim
- `docs/specs/brain-formatting-signs.spec.md`: signs taken out of reports and answers (BSIGN-B1 to B6); nothing about joining
- `docs/specs/brain-tasks.spec.md`: what a background task is told (BTASK-B8, B9, B31); nothing about trams
- `docs/specs/text-agent-instructions.spec.md`: the voice agent's direction rules (AGT-B68 to AGT-B71); it covers the voice agent, not the brain
- `docs/specs/tram-departures-tool.spec.md`: which directions a tool result holds and what its message says (TTOOL-B15 to B17)
- `docs/specs/brain-evaluation.spec.md`: the brain's suites, their cases and prompts, used for the measuring by hand

## Uncertainties

- U1 failures: a split sentence can also meet the mark of criterion 4, when the cited block starts with a capital or a digit, ends in the full stop of an abbreviation such as "Inc." or "p.m." and is followed by a comma; the task's rule would add a stray full stop there, while criterion 4 says blocks of one sentence are joined without a change. Is that case accepted, or must it be left as it is? Shapes the condition under which the code moves the sign. Route: owner
- U2 terms: which characters count as a sentence end, a bracket and a quotation mark in the rule of "What the code says", and does a block that ends with a closing quotation mark or bracket after its full stop end a sentence? Detail of the joining code. Route: plan
- U3 failures: what happens when two or more whole-sentence blocks follow one another before the block that begins with the sign? Detail, the task's mark looks at one block and what has no mark stays joined. Route: plan
- U4 limits: the spoken part is at most 25 words (BRAIN-B20); how does it name directions for several trams or a "no tram" answer within that? Detail of the instruction's wording. Route: plan
- U5 failures: what names the direction when the tram result holds none (unknown stop, no timetable, more than three directions, no direction at all)? Detail, the result's own message is what the model has. Route: plan

## Gaps

- G1 spec gap: checking a claim with the agent's own tools before a reason for it is looked for, and correcting a wrong one. Owner: Brain answers (`docs/specs/brain-answers.spec.md`), next to how an answer treats the person. Searched the brain specs for "claim": nothing. Findable
- G2 spec gap: looking up what can change and answering directly what cannot. Owner: Brain (`docs/specs/brain.spec.md`). Searched the brain specs for "from memory", "can change", "office", "answer simple", "directly from": nothing. Findable
- G3 spec gap: naming the direction or destination in every answer about trams, in the instructions for the chat, the background task and the spoken question. Owner: Brain (`docs/specs/brain.spec.md`). Searched the brain specs for "direction": nothing; AGT-B68 and AGT-B69 state it for the voice agent only. Findable
- G4 spec gap: keeping a whole sentence that stands inside another apart when a report's blocks are joined. Owner: Brain (`docs/specs/brain.spec.md`), which owns the research report. Searched `docs/specs/` brain specs for "block", "join", "sentence": no behaviour on joining. Findable
- G5 spec gap: putting a page's own words in quotation marks as a part of the report's sentence. Owner: Brain (`docs/specs/brain.spec.md`). Searched the brain specs for "quotation marks": nothing; BRAIN-B32, B36 and B38 speak of quotations but not of their form. Findable
- G6 existing behaviour: a report is the words of all text blocks of all replies of a paused turn, joined with nothing between, then stripped of formatting signs (`limits.ReportWords`, `src/homespeaker/brain/limits.py` lines 581-614). Owner: Brain (`docs/specs/brain.spec.md`). BRAIN-B11 says only the report is kept and BSIGN-B1 that its signs are taken out; neither says how it is made from the replies. Findable
- G7 existing behaviour: the lines the new rules sit beside or replace: "Answer simple questions directly" and "Never guess a fact that a tool can give you" (`src/homespeaker/brain/instructions.md`), "Never guess" also in the background and spoken-question instructions, and in all three except the researcher's the rule to speak of missing live times only when `live_data_unavailable` is true. Owner: Brain (`docs/specs/brain.spec.md`). Searched `docs/specs/` for "guess" and "live_data_unavailable" in the brain specs: nothing. Findable

## Owner decisions

- U1: A sentence the page citation splits can end its cited part in an abbreviation ("Acme Inc." followed by ", which ..."), which looks like an inserted sentence. What should the code do there?
  - Options: a) apply the mark exactly as the task describes it and accept a stray full stop in this rare case; b) also leave the blocks as they are when the block ends in a listed abbreviation; c) move the sign only when it is a full stop, so that a comma, semicolon or colon changes nothing
  - Default: a
  - If wrong: a report now and then gets a full stop in the middle of a sentence, against the second sentence of criterion 4, until the condition is narrowed in a later change

## Route

- Deliver: code
- Route: discovery
