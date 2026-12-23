# Triage: safe-addresses

## Task

Source: `docs/tasks/safe-addresses-and-client-limit.task.md`. Two parts: keep text from the web from steering chat content into an address that the brain's researcher opens, and give the brain's client a time limit of its own for a service that hangs. Part 1 comes first.

The task also states these, which every later step keeps:

- `src/homespeaker/gateway/`, `src/homespeaker/telegram/`, `src/homespeaker/brain/messages.py` and `BrainService._reply` stay untouched.
- Its "Chosen" items are decisions; its "Starting points" are to be verified and are not decisions. Read the task file for both.
- Not part of it: the tool calls of a run in the brain's reply, and the outdated comment above `_unreachable` in `gateway/hand_over.py`.

## Acceptance criteria

1. In a chat that holds no text of the web, a research task's web fetch may open the addresses of its text, and the text reaches the researcher unchanged.
2. As soon as the chat holds a research report, a background task's result, an answer that rests on one or a summary, a research task's web fetch is sent with the addresses of user messages refused, whatever form they have in the text. The same holds for a second research task of the same message, after a restart of the service, and for a chat kept from before this change.
3. In such a chat, a task that names a host of an address in one of the person's own messages opens pages of that host only. A host that stands only in an answer, a report or a tool's result does not count, nor does one that merely looks like the person's.
4. Where addresses are refused, none of the usual form is left in the task text, and the text says to search first. The rest of the text is unchanged.
5. A background task that is started from a chat with text of the web refuses the addresses of its research tasks from its first one on; another one does so after its first report.
6. A spoken question's web fetch is sent with the addresses of user messages refused.
7. With the real models, the Django/PostgreSQL question and the ECB question, asked in a new chat, are answered from official pages that were read, and asked in a chat with an earlier report they are answered correctly from an official source. The operator checks this after the run; no test of the repository does.
8. The decision record on the harness names the protection and what stays open, a link that the person opens included.
9. With `wait_seconds` and a service that accepts the connection and never answers, `ask` returns within `wait_seconds` plus the margin a failed reply with the stage `connection` and the kind `TimeoutError`, the text of a brain that cannot be reached and no text of an error, and the connection is closed. The same holds for a service that does not take the request or sends only a part of a line.
10. A reply that arrives after `wait_seconds` and within the margin is returned as it is.
11. Without `wait_seconds` and for `homespeaker think`, the client waits for as long as the connection is open, and `brain-client.spec.md` says why.
12. A caller that cancels `ask` while it waits still stops the run, as today.
13. A question, spoken or written to the bot, on which the client gave up has one journal entry in the end, both where the service is dead and where it notices the closed connection later. A question whose caller cancelled it or went away is journalled as today.

## Intent

- Goal: a web page cannot make the brain hand chat content to the page's owner by having an address opened, and a brain that hangs blocks neither a chat of the bot nor its caller for ever; neither costs the good answers or makes the journal count a question twice.
- In scope: what the researcher's and the voice model's web fetch may open; the addresses in a research task's text; how a chat or a background task is known to hold text of the web; the client's limit with `wait_seconds`; who journals a question the client gave up on; the decision record on the harness.
- Out of scope: the leaks the task leaves open (which of a page's links the researcher opens, a link in an answer that the person opens, text the person pastes, search queries, what the weather and tram services answer); link previews in the bot; tool calls in the brain's reply; the gateway's comment; a limit for calls without `wait_seconds` or for `think`; new instructions as the protection.
- Assumptions:
  - A1: the answers of the weather, tram and date tools are not text of the web. If wrong: a chat that used them must refuse addresses too, and the detection rule changes.
  - A2: the person's own messages are the text messages of Telegram and `homespeaker think`, without the time that the brain puts before them; a background task's text and a handed-over transcript are not. If wrong: criterion 3 allows hosts the person did not type, or refuses ones they did.
  - A3: a spoken question handed over by the gateway whose turn ends before the client's limit counts as cancelled by its caller, so with a dead service it is journalled as today, with no entry (JRN-B14); the gateway's wait of at most 12 seconds plus 15 lies past its turn of 20 seconds, and the task says the turn then ends the question as today. If wrong: criterion 13 needs a change in the gateway, which the task forbids.
  - A4: criterion 7 is the operator's check and no step of the run has to pass it. If wrong: the run needs real API calls, which tests cannot make.
  - A5: one run delivers both parts, Part 1 first. If wrong: the change is split into two pull requests.

## Existing documents

- `docs/specs/brain.spec.md`: the researcher and its task text (BRAIN-B9, B10), the address given to the researcher (B33), reading only at a given address (B29, B30), memory, summaries and unfinished messages (B3, B5, B15), voice tools (B17); says nothing of text of the web or of refused addresses
- `docs/specs/brain-tasks.spec.md`: what a background task is given (BTASK-B7), what is remembered of it (B17, B18), no restart of a cut task (B19)
- `docs/specs/brain-client.spec.md`: asking over the socket, `pending`, cancelling (BASK-B6), unreachable brain (BASK-B8), `think` waiting (BASK-B10); states no time limit of the client
- `docs/specs/brain-records.spec.md`: BREC-B4, the brain journals a run left by a lost connection
- `docs/specs/question-journal.spec.md`: who adds the entry of a spoken turn and of a bot question (JRN-B2, B3, B14, B18)
- `docs/specs/voice-hand-over.spec.md`: the brain's wait (HAND-B8), an unreachable brain (HAND-B15), an ended turn cancels (HAND-B17)
- `docs/specs/brain-limits.spec.md`: page reads and failed reads that count (BLIM-B6, B35)
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: the harness; its Risks say that an address in a research task is not limited
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`: F23 (refused reads count), F24 (which addresses web fetch reads); nothing on `url_sources` or `allowed_domains`

## Uncertainties

- U1 data: which things memory holds that the model wrote or a tool returned count as text of the web besides reports, task results, answers on them and summaries: a sent reminder, the note of an unfinished message that names reminders or tasks, a notice that a task failed, was cancelled or did not finish, the list of tasks or reminders. Shapes criteria 2 and 5; the task says that in doubt it is. Route: code
- U2 data: do hosts count from the person's messages that memory has since folded into a summary, or only from those it still holds word for word? Shapes criterion 3 and whether something new is stored. Route: owner
- U3 scope: does a research task of a background task open pages of the hosts that the person wrote in the chat that started it, given that the task gets nothing of the chat but its text (BTASK-B7)? Shapes criteria 3 and 5. Route: owner
- U4 terms: what is an address "of the usual form" in criterion 4: only with `http://` or `https://`, also with `www.`, or also a bare host with a path? Shapes what is removed and what is tested. Route: owner
- U5 terms: what is the person's "host" for `allowed_domains`: are its subdomains in, what of a host under which anybody can have a site, of a user part, a port, capitals or another script, and can a redirect leave the host? Shapes criterion 3, which says "that host only". Route: source
- U6 dependencies: do all models that the two settings can name, the voice model included, accept `url_sources`, and what does the API do where one does not? Shapes criteria 2 and 6; the trial used `claude-haiku-5-5` only. Route: source
- U7 failures: the service answers `pending` just as the client gives up: the caller journals a failed question and the brain journals the run when it ends. Is that second entry accepted, although criterion 13 asks for one? Shapes criterion 13; the task accepts the late answer and does not speak of the journal. Route: owner
- U8 data: where the brain adds no entry because the client records the question, the model calls of the abandoned run are in no journal entry and so in no cost sum. Is that accepted? Shapes what BREC-B4 says. Route: owner
- U9 names: the wording of the fixed sentence that says to search first. Detail of criterion 4. Route: plan
- U10 failures: how the client closes a connection whose request the service has not taken, and how the byte reaches a slow service without the client waiting for it. Detail of criterion 9. Route: plan

## Gaps

- G1 spec gap: refusing the addresses of a task's text in the researcher's web fetch once a chat holds text of the web; owner `docs/specs/brain.spec.md`. Searched `docs/specs/` for "url_sources", "web fetch", "allowed_domains": nothing. Findable
- G2 spec gap: what makes a chat hold text of the web, decided anew for each research task, after a restart and for a kept chat; owner `docs/specs/brain.spec.md`. BRAIN-B3, B5, B11 and B15 state what memory holds and not this. Findable
- G3 spec gap: opening pages of the hosts that the person wrote, and of no other; owner `docs/specs/brain.spec.md`. Searched `docs/specs/` for "allowed_domains", "host": no rule on a page's host. Findable
- G4 spec gap: taking addresses out of the task text and saying to search first; owner `docs/specs/brain.spec.md`. No behaviour changes a task's words. Findable
- G5 spec update: the task text and the addresses in it, where addresses are refused: BRAIN-B10 and BRAIN-AC26 say the words are unchanged, BRAIN-B29 allows an address that the task gave, BRAIN-B33 has the model give one; owner `docs/specs/brain.spec.md`. Findable
- G6 spec gap: a background task takes over whether its chat held text of the web when it was started, and counts its own reports; owner `docs/specs/brain-tasks.spec.md`. BTASK-B7 and B18 do not state it. Findable
- G7 spec gap: a spoken question's web fetch refuses the addresses of user messages; owner `docs/specs/brain.spec.md`. BRAIN-B17 names the tools only. Findable
- G8 spec gap: the client's time limit with `wait_seconds`, its margin, its failed reply and a late reply within the margin; owner `docs/specs/brain-client.spec.md`. BASK-B8 covers an unreachable brain and names no limit. Findable
- G9 spec update: no limit of the client without `wait_seconds` and for `think`, and why; owner `docs/specs/brain-client.spec.md`, where BASK-B10 states only that `think` waits for the answer. Findable
- G10 spec update: who journals a question on which the client gave up, and how the brain tells that from a caller that went away; owner `docs/specs/brain-records.spec.md`, where BREC-B4 has the brain journal every run left by a lost connection. Findable
- G11 existing behaviour: a caller that cancels `ask` before `pending` stops the run; owner `docs/specs/brain-client.spec.md`. Covered by BASK-B6 and BASK-AC5
- G12 research needed: whether `langchain_anthropic` passes `url_sources` and `allowed_domains` on, and the documented forms and limits of both; owner `docs/specs/brain.spec.md`. Searched `docs/research/` for "url_sources", "allowed_domains": nothing; F24 covers only the default. Findable
- G13 decision needed: the decision record on the harness names the protection and what stays open (criterion 8), and its risk line "Not limited: the answering model may write an address into a research task" becomes false; record `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`. No criterion contradicts its decision, so discovery settles how the record is changed by `decision.rule.md`. Findable

## Owner decisions

- U2: In a chat whose older messages became a summary, which addresses that you wrote still let the researcher open pages of their host?
  - Options: a) only those in messages that memory still holds word for word; b) also those from summarized messages, for which the hosts are then stored
  - Default: a
  - If wrong: in a long chat the researcher no longer opens a site you named earlier until you write it again
- U3: May a background task open pages of the sites whose addresses you wrote in the chat that started it?
  - Options: a) no, a background task with text of the web gets no hosts of yours and searches instead; b) yes, the hosts are passed to the task when it is started
  - Default: a
  - If wrong: a background task about a page you named finds it only through search and may not read it
- U4: Which forms of address must be taken out of a research task's text where addresses are refused?
  - Options: a) those starting with `http://`, `https://` or `www.`; b) those, and a bare host followed by a path, as `example.org/page`
  - Default: a
  - If wrong: the researcher spends a page read on a bare address that the API refuses; nothing leaks
- U7: If the brain answers "pending" in the same instant in which the client gives up, may that question have two journal entries?
  - Options: a) yes, accept this narrow race and say so in the spec; b) no, the client's closing byte must also cover this case
  - Default: a
  - If wrong: a rare question is counted twice in the daily summary of failures
- U8: When the client gives up and records the question itself, may the model calls that the brain had already made be missing from the journal's cost sum?
  - Options: a) yes, one entry by the caller with no model calls; b) no, the brain also writes an entry with the calls only, marked so that it counts as no question
  - Default: a
  - If wrong: the monthly cost alert sees less than was billed for hung or very slow runs

## Route

- Deliver: code
- Route: discovery
