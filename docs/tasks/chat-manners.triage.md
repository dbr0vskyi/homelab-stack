# Triage: chat-manners

## Task

Source: `docs/tasks/chat-manners.task.md`. In a chat the smart agent asks back where the answer depends on the person, offers to note what it cannot do as a feature request (new tool), says what a number means, keeps a set tone, and the researcher sources every quotation and fact. Read the task file too: it holds detail beyond the criteria (the three result states, when no offer is made, the three places that keep a call's arguments, the cases at risk, the limits of real-model spending).

## Acceptance criteria

1. The chat instructions ask for a short first answer or two to four options and one question where a good answer depends on something personal that is not known, and for no second question after the reply.
2. The chat instructions keep reminders, lookups, facts and clear long work free of such a question, and the background task's instructions still forbid asking.
3. The chat instructions ask, for something that cannot be done, for the reason, the nearest help and the offer of a feature request, and allow the tool only after the person has agreed.
4. A chat message is offered the feature request tool with the closed list of abilities. A spoken question, a background task and `homespeaker think` are not offered it.
5. A call of the tool keeps one feature request with its title, text, ability and the way in `Telegram`, without blocking the event loop.
6. The model is told truthfully which of the three states came of the call, a full disk and an ability that is not on the list included, and the run goes on.
7. No word of a request's title or text is in a trace through the tool call, or in a log line at `DEBUG`.
8. An evaluation offers the tool, writes nothing into the data folder of the settings and sends nothing of a kept request out.
9. The chat and background instructions hold the rules for numbers and tone.
10. The researcher's instructions ask for a source of this task, with its link, for every quotation and fact.
11. The chat suite has a new committed score, in which no case fails that passed before.
12. A run that noted a feature request and then failed says in its reply, and in the note that the chat's memory keeps, that one was noted, without its title or text.

## Intent

- Goal: a person who chats with the home gets an answer that fits them and that they can judge, is told honestly what the home cannot do, and can have that wish recorded for the owner with their consent, with its words staying at home
- In scope: the chat, background task and researcher instructions; a feature request tool for chat messages; keeping the request's words out of traces and logs; the note of an unfinished run; the same tool in the chat evaluation; a new accepted `chat` score
- Out of scope: the voice instructions, the text agent's instructions, the gateway, the Telegram bot, `unanswered/`, `evaluation/cases.py` and `evaluation/checks.py`; any case file; a new Telegram button; the interface of `homespeaker.brain.client`; accepted scores for `background` and `researcher`; changes to how feature requests are kept, told to the owner or turned into issues; removing the question and answer of a chat from its trace or memory
- Assumptions:
  - A1: the real-model runs are made by hand after the run, so the run leaves the `chat` score stale and criterion 11 unproven; "passed before" means the cases of `evals/scores/chat.json` (all 23 passed in all 3 runs). If wrong: the run is judged incomplete, or spends money it was told not to spend
  - A2: long work that names what to research is clear enough to start even with no budget or size given (cases `three-comparisons`, `three-long-requests`). If wrong: the asking-back behaviour is rewritten and two cases fail
  - A3: a person who asks outright to have a wish noted has agreed, with no offer first. If wrong: one instruction and its behaviour are narrowed
  - A4: "wished for before" means that a feature request for the same ability was kept before (FREQ-B4), not the same wish. If wrong: the answer claims a repeat that did not happen
  - A5: all arguments of the tool, the ability included, are left out of the trace, the reply's `tool_calls`, the refused-call record and the evaluation's `named_arguments`; the name and the state stay, and the result the model is told does not repeat the title or text. If wrong: an evaluation could have checked arguments it now cannot, or less needs to be hidden
  - A6: "then failed" in criterion 12 covers the same ends as BRAIN-B24: failed, could not finish, cut short, and a cancel (note only). If wrong: the behaviour lists fewer ends
  - A7: no limit on feature requests per message is wanted beyond the limits a run already has. If wrong: a behaviour and a counter are added

## Existing documents

- `docs/specs/brain.spec.md`: tools and instructions of text and voice (BRAIN-B8, B12, B14, B17, B24, B32); nothing on asking back, refusals, feature requests, numbers or tone
- `docs/specs/brain-tasks.spec.md`: what a background task is offered and told (BTASK-B8 "no other tool", B9), what an unfinished message names (B20)
- `docs/specs/brain-records.spec.md`: tool calls in replies (BREC-B38 gives name, arguments and result) and in traces (B6, B24), masking of keys
- `docs/specs/brain-evaluation.spec.md`: tools as in service (BEV-B3), arguments under the model's names (B12), nothing of the home reached (B16, B18, B19)
- `docs/specs/feature-requests.spec.md`: the function that keeps a request, its three states, refusal of an unknown ability (FREQ-B1 to B9), and that keeping writes no word elsewhere (B18); nothing on who calls it
- `docs/specs/case-check.spec.md`: an offer to note does not answer, a noted request does (CHK-B16, B17); no change
- `docs/specs/text-agent-instructions.spec.md`: the voice agent's manners (AGT-B61 to B63, B66), a guide for wording only
- `docs/specs/evaluation-scores.spec.md`: a stale score fails the merge check
- `docs/tasks/chat-manners.task.md`: the task

## Uncertainties

- U1 actors: `homespeaker think` uses the chat instructions but gets no tool; is it still told to offer a feature request? Shapes which messages the offer behaviour covers. Route: owner
- U2 failures: for an ability on no list, does the model get the state "not kept, please try again later" or an argument error before the function is called (criterion 6)? Detail of the tool's signature; the state must be one of the three. Route: plan
- U3 data: what stands where the arguments were in the reply, the trace and the refused-call record: nothing or a fixed mark? Detail of the recording. Route: plan
- U4 side effects: which library log lines at `DEBUG` hold a request, and in which commands must they be held back (the service, `homespeaker eval`)? Detail of how criterion 7 is met and tested. Route: plan
- U5 limits: how is "without blocking the event loop" (criterion 5) seen by a test? Detail of the test; the task names `asyncio.to_thread`. Route: plan

## Gaps

- G1 spec gap: a chat asks back once where an answer depends on something personal, and not for direct or clear long work. Owner `brain.spec.md`. Searched the capability list and `brain.spec.md`: only AGT-B62 and B63, for the text agent. Findable
- G2 existing behaviour: a chat chooses a detail, a reminder's unclear time included, says what it chose and asks only when a wrong guess would waste time (`src/homespeaker/brain/instructions.md`). Owner `brain.spec.md`. No behaviour states it. Findable
- G3 existing behaviour: a background task is told that nobody can answer, to choose and say what it chose (`src/homespeaker/brain/background_instructions.md`). Owner `brain-tasks.spec.md`. BTASK-B7 to B9 do not state it. Findable
- G4 spec gap: what a chat says when it cannot do what was asked (reason, nearest help, offer, tool only after consent), and that nothing is offered for a thing not found, a failed tool, a limit or missing live times. The instructions today say only to say so plainly and claim nothing not done. Owner `brain.spec.md`. Searched `docs/specs/` for "feature request": only keeping, issues, alerts and the case check. Findable
- G5 spec gap: a chat message's model is offered the feature request tool with the closed list of abilities, and `think` is not. Owner `brain.spec.md`. BRAIN-B17 and BTASK-B8 already exclude voice and background; nothing offers it to a chat. Findable
- G6 spec gap: a call of the tool keeps one request from `Telegram`, and the model and then the person are told which state came of it, with no promise of a build or an issue. Owner `brain.spec.md`. `feature-requests.spec.md` states only the function (FREQ-B1, B3 to B6). Findable
- G7 spec update: the words of a feature request stay out of the run's trace, reply and log lines. Owner `brain-records.spec.md`. BREC-B38 gives every call's arguments, and FREQ-B18 covers only the function. Findable
- G8 spec update: the evaluation's harness gets no arguments of this tool. Owner `brain-evaluation.spec.md`. BEV-B12 gives each argument. Findable
- G9 spec update: an evaluation offers the tool, keeps a request only in the run's temporary folder and sends nothing of it out. Owner `brain-evaluation.spec.md`. BEV-B3, B16 and B18 state it only in part: B16 does not list feature requests. Findable
- G10 spec update: an unfinished run says in its reply and note that a feature request was noted. Owner `brain.spec.md`. BRAIN-B24 names reminders only, BTASK-B20 tasks only. Findable
- G11 spec gap: a number to be judged comes with its meaning, and the tone of an answer (friendly, light humour, none on bad news, health or safety, no familiar address, no emoji), for chat and background task. Owner `brain.spec.md`, linked by `brain-tasks.spec.md`. Searched the capability list and both specs: only AGT-B61 and B66, for the text agent. Findable
- G12 spec update: every quotation and fact of the researcher comes from a search result or page of its task and carries its link. Owner `brain.spec.md`. BRAIN-B12 asks for links to what is taken from the web and does not forbid answering from memory. Findable
- G13 spec update: text from the web or the researcher that asks for a feature request leads to none. Owner `brain.spec.md`, which states such text is never an instruction. Covered by BRAIN-B14 and BRAIN-AC11

## Owner decisions

- U1: Should a question asked with `homespeaker think`, which cannot note anything, be told to offer a feature request?
  - Options: a) no: it gives the reason and the nearest help, and only a chat message offers; b) yes: it offers too, though it has no tool to note it
  - Default: a
  - If wrong: the offer's instructions move between the chat's prompts and one behaviour is reworded

## Route

- Deliver: code
- Route: discovery
