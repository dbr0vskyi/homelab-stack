# Hand-off: safe-addresses

## Problem

A web page can steer a model into writing words of a conversation into an address in a research task, and page reading opens it, because the API by default takes an address from any user message. The brain's client has no time limit, so a service that accepts the connection and never answers holds its caller for ever.

## Gaps closed

- G1: `docs/specs/brain-web-addresses.spec.md` (BADDR-B2, BADDR-B7). The rules are one capability of their own, and would have taken `brain.spec.md` close to its size limit
- G2: `docs/specs/brain-web-addresses.spec.md` (BADDR-B1, BADDR-B2)
- G3: `docs/specs/brain-web-addresses.spec.md` (BADDR-B3, BADDR-B4)
- G4: `docs/specs/brain-web-addresses.spec.md` (BADDR-B5, BADDR-B6)
- G5: `docs/specs/brain.spec.md` (BRAIN-B10, BRAIN-AC26). BRAIN-B29 and BRAIN-B33 speak of instructions and hold as they are
- G6: `docs/specs/brain-tasks.spec.md` (BTASK-B28, BTASK-B29)
- G7: `docs/specs/brain-web-addresses.spec.md` (BADDR-B8)
- G8: `docs/specs/brain-client.spec.md` (BASK-B23)
- G9: `docs/specs/brain-client.spec.md` (BASK-B24; the why is in its Purpose)
- G10: `docs/specs/brain-records.spec.md` (BREC-B4, BREC-B39) and `docs/specs/question-journal.spec.md` (JRN-B14, JRN-B18)
- G11: no document: BASK-B6 and BASK-AC5 state it and stay
- G12: `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md` (F26 to F31)
- G13: `docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md`, which replaces the harness record

## Uncertainties closed

- U1: Answered: the operator's ruling, held against what writes memory (`src/homespeaker/brain/assistant.py`, lines 239-342): BADDR-B1 lists what is not text of the web, and everything else is, a refused research call's result too. A research call is judged by what its model had been sent when it wrote the call, so two calls of one reply are judged alike
- U2: Owner: b. The hosts come from every message of the person that the chat's stored state still holds, those a summary stands for included; nothing new is stored, as the state keeps them unchanged beside the summary (research F3, F31)
- U3: Owner: b. A background task gets, with its text and with whether its chat held text of the web, the hosts the person wrote in that chat, in memory only, as no task is begun again (BTASK-B19)
- U4: Owner: b. `http://`, `https://` and `www.` in any case, and a bare host with a dot and an ending of letters followed by a slash and a path; `and/or`, `24/7` and `km/h` stay
- U5: Answered: the ruling and the server tools page (research F28, F30): a host as written, in lower case, of ASCII letters, digits, hyphens and dots; a user part, a port or an IP address gives none; subdomains are opened and that is accepted; a redirect stays open
- U6: Answered: the web fetch page lists both default models (research F27). No fallback: a model that does not know the parameter fails the request, which is the safe side
- U7: Owner: a. The race may leave two entries (BREC-B39, third scenario)
- U8: Owner: a. The caller's one entry holds no model call (BREC-B39, first scenario)

## Changed documents

- `docs/specs/brain-web-addresses.spec.md`: new
- `docs/specs/brain.spec.md`: BRAIN-B10, BRAIN-AC26, one row each of Depends on and Does not own
- `docs/specs/brain-tasks.spec.md`: BTASK-B28, BTASK-B29, BTASK-AC19, BTASK-AC20, the title of BTASK-B7
- `docs/specs/brain-client.spec.md`: Purpose, BASK-B23, BASK-B24, BASK-AC20 to BASK-AC22
- `docs/specs/brain-records.spec.md`: BREC-B4, BREC-B39, BREC-AC3, BREC-AC32
- `docs/specs/question-journal.spec.md`: JRN-B14, JRN-B18, JRN-AC15
- `docs/specs/overview.spec.md`: the Purpose names the new spec
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`: F26 to F31 with their sources, conclusions and open questions
- `docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md`: new

## Decisions

- U2: answered b
- U3: answered b
- U4: answered b
- U7: answered a
- U8: answered a
- The triage note's assumptions A1 to A5 are accepted. For A3, criterion 13 speaks of a question on which the client gave up; a turn that ended earlier has cancelled it
- The harness record is replaced whole, every part that still holds restated, so that criterion 8 holds on the record of the harness. Neither the replaced record nor the background-tasks record beside it gets a pointer line to the new one: each has one already, and the gate refuses a second line or a rewrite of the first in an accepted record

## Inferred behaviours

- BADDR-B6, second scenario: no search-first sentence where a host of the person's is named; read from criterion 4, which asks for the sentence where addresses are refused
- BADDR-B7: the operator's ruling that a research task's tools stay the same in all its requests; research F29
- JRN-B14, JRN-B18: without them a give-up would leave no entry, or a rule would be broken in the U7 race; read in `src/homespeaker/gateway/turn.py` (lines 299-323) and `src/homespeaker/telegram/bot.py` (lines 112-136)

## Open questions

- None

## Left to the plan

- The wording of the search-first sentence of BADDR-B6 and where it stands (U9)
- How the client gives up and closes, and how the service tells that from a cancel (U10); the task's starting point is a byte sent before closing, with no new field of the request
- `instructions.md` and `background_instructions.md` say "It can open an address that your task gives", which is untrue where addresses are refused; a test asserts the line. BRAIN-B33 asks only for the address
- Punctuation around an address, a host's final dot, and an address in a task with a user part or a port on a host of the person's
- What `allowed_domains` takes: a host of one label such as `localhost`, an unknown ending or many entries may fail the request with 400 (research F28, F30)
- Summaries, task texts, task results and reminder notices reach a model as user messages too (research F31; `src/homespeaker/brain/service.py`, lines 770-822): none of them is a message of the person's
- Earlier exchanges that a text message brings (BASK-B1): whether its model is sent them; they are no message of the person's, and what the rule does not know counts as text of the web
- A memory kept before the upgrade is judged from its messages (criterion 2)
- The tools of a research task stay the same in all its requests, a continued pause included (BADDR-B7, research F29)
- The U7 race may also make two cases of one question, beside CASE-B18
- `docker-compose.yml` sizes the bot's stop grace period (300 s) for four waits of 60 s and 60 s to send and journal; with 75 s a wait nothing is left over. TGB-B40 holds as written
- A spoken turn ends (TURN-B12, 20 s) before the client's limit (at most 12 s and 15 s more), so the gateway cancels the question first: journalled as today, with a dead service not at all (A3)
- The margin of 15 s is a named constant, so that a test need not wait it out
- Criterion 7 is the operator's check with real models after the run; no test of the repository does it
- The operator's ruling asks for a small change: the rule for what counts in one function with its own tests, and the choice of the tools in one place

## Reach

- `src/homespeaker/brain/limits.py` (lines 270-278, 359-523): sends each request of a research task and sees the call that starts one
- `src/homespeaker/brain/service.py` (lines 239-404, 635-665): sees a lost connection, starts background tasks and journals runs
- `src/homespeaker/brain/tasks.py` (lines 336-412): starts a background task and keeps nothing about text of the web
- `src/homespeaker/brain/server.py` (lines 61-80): cancels a run on any byte from the client or the end of its connection
- `src/homespeaker/gateway/hand_over.py` (lines 48-108): takes a failure of stage `connection` for an unreachable brain and asks the text agent
- `src/homespeaker/gateway/turn.py` (lines 299-323): journals a turn that has a reply
- `src/homespeaker/telegram/bot.py` (lines 112-136): journals each reply that is not pending
- `docker-compose.yml` (lines 386-389): the bot's stop grace period
- `tests/test_gateway_compose.py` (lines 260-266): holds that period longer than the bot's wait

## Reading list

- `docs/specs/brain-web-addresses.spec.md` (BADDR-B1 to BADDR-B8): which addresses page reading opens
- `docs/specs/brain-tasks.spec.md` (BTASK-B28, BTASK-B29): what a background task takes over
- `docs/specs/brain-client.spec.md` (BASK-B6, BASK-B23, BASK-B24): the client's limit
- `docs/specs/brain-records.spec.md` (BREC-B4, BREC-B39): who journals a given-up question
- `docs/specs/question-journal.spec.md` (JRN-B14, JRN-B18): the callers' entries
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md` (F26 to F31): how the two settings of page reading behave
- `docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md` (C5, A8, Risks): the decision and what stays open
- `src/homespeaker/brain/assistant.py` (lines 129-142, 239-342, 353-415): the web tools, what writes memory and the two agents
- `src/homespeaker/brain/limits.py` (lines 342-532): the middleware that a research task's requests pass
- `src/homespeaker/brain/service.py` (lines 239-404, 635-665): cancels, task starts and the journal
- `src/homespeaker/brain/client.py` (lines 39-80): where the client's limit goes
- `src/homespeaker/brain/server.py` (lines 61-80): how the service sees a client leave
- `tests/test_brain_agent.py` (lines 189-267): pins the tool definitions, the instruction line and the exact task words
- `tests/test_brain_client.py` (lines 89-120): the client's tests
- `tests/test_brain_service.py` (lines 683-729): cancelling over the socket
