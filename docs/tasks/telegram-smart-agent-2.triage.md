# Triage: telegram-smart-agent-2

## Task

`docs/tasks/telegram-smart-agent.task.md`: the Telegram bot stops answering with the speaker's text agent (`voice_agent`) and asks the smart agent (`homespeaker brain`) over its socket with `homespeaker.brain.client.ask`.

The task also says, outside its criteria: where behaviour changes, change the spec first; the bot keeps approved accounts only, one question at a time in each chat, alerts to the owner and no port; buttons, confirmations and quiet hours are not part of it; the repository is public; tests never touch the network, and Telegram and the agent's socket are replaced at their boundary.

## Acceptance criteria

1. A text of an approved account is answered by the smart agent: `ask(Incoming(text, conversation, Source.TELEGRAM), wait_seconds=60)` of `homespeaker.brain.client`, with the chat's conversation id as before. `voice_agent` and what only it used are removed, also the bot's own `Incoming` and `Reply`.
2. When the smart agent is not there, stops during a question, or fails, the person gets a short message that says so, and the bot goes on answering later messages.
3. The model calls of a question are in the journal once. The bot writes a line for every reply it waited for, and none for a pending one, whose line the smart agent writes (BREC-B4). When the smart agent is stopped during a question that the bot waits for, a second line that counts the failure is allowed, but no model call is in both.
4. The spending alert uses `homespeaker.costs.entries_cost`, so that cached tokens and web searches count, and the bot's own `cost` is removed. TGB-B10 says so, and a test with cache reads, cache writes and web searches proves it.
5. The Compose service `telegram` has the folder of the smart agent's socket and no home position. It gets no `PHOENIX_API_KEY` and no `PHOENIX_URL` unless something that stays in the bot sends traces. It keeps the Claude key only for the check of unanswered questions (`question-cases.spec.md`), which stays in the bot; no question of a person is sent to Claude by the bot itself. A test holds this.
6. The bot waits 60 seconds for an answer. One that takes longer comes back as pending: its text is sent as it is, and the result reaches the same chat through the outbox, also after a restart of the bot. When the bot is stopped, it still finishes a wait under way, and the stop grace period leaves time for that.
7. The setup guide says that the bot needs the smart agent to run and how to start both, and no longer says that the bot does not ask it yet or that alerts leave out web searches and cached tokens. The README and the overview spec are true too.
8. What the bot does for unanswered questions stays: each question is noted at most once, a failure of the smart agent is a case with its stage and kind, and a pending one is handed on as pending (CASE-B19, CASE-B23). That the smart agent notes its late results, and gives its tool calls with a reply, is not part of this task.
9. `src/homespeaker/telegram/brain.py` is not needed any more. A step of the run that cannot delete a file leaves it empty, and that is no failure: the operator deletes it after the run.

## Intent

- Goal: a person who writes to the bot on Telegram gets the larger agent, with its memory of the chat, its reminders, research and background tasks, while the bot stays as safe and observable as before: each question's cost counted once, failures said to the person and told to the owner, and nothing of the person's words sent anywhere new by the bot
- In scope: asking the smart agent from the bot and handling its replies (answered, pending, failed, not there); the bot's journal lines, unanswered-question notes and spending alert; the `telegram` service's keys, mounts and stop grace period; removing the bot's old agent; the specs, setup guide, README and overview that this makes false
- Out of scope: buttons, confirmations and quiet hours; the smart agent noting its late results or giving its tool calls with a reply; a change to what the smart agent does, to its socket protocol or to the voice gateway; better checking of follow-up questions, which the check sees without the chat's earlier messages
- Assumptions:
  - A1: the smart agent's abilities for a text message (memory, reminders, background tasks, web research) become the Telegram chat's with no further opt-in. If wrong: the bot has to limit what a message may do, and the smart agent's specs change
  - A2: the setup scripts do not turn the smart agent on because the bot is enabled; the setup guide says to enable both (criterion 7). If wrong: `overview.spec.md` gains a behaviour and the scripts change
  - A3: the bot starts and runs without the smart agent, and no Compose dependency ties the two services. If wrong: the Compose file and a behaviour of the bot's service change
  - A4: a chat starts with no memory in the smart agent after the upgrade, since the old agent kept none. If wrong: nothing can be carried over, as there is nothing kept

## Existing documents

- `docs/specs/telegram-bot.spec.md`: what the bot asks, sends, traces and is given as a service
- `docs/specs/brain-client.spec.md`: asking over the socket, pending and late results through the outbox, replies for an absent service and a failed run, a stop of the service
- `docs/specs/brain-records.spec.md`: model calls in a reply, which runs the smart agent journals, its traces, which never hold a conversation's name (BREC-B8)
- `docs/specs/brain.spec.md`: the memory of a conversation, one text message of a conversation at a time
- `docs/specs/brain-service.spec.md`: the `brain` service, its socket and its keys
- `docs/specs/question-journal.spec.md`: the entry a question of the bot adds, the full cost of model calls
- `docs/specs/owner-alerts.spec.md`: the spending alert and how it prices calls
- `docs/specs/question-cases.spec.md`: cases, checks and pending questions
- `docs/specs/ability-issues.spec.md`: issues from repeated failures, with stages and kinds from closed lists
- `docs/specs/outbox.spec.md`: messages left for the bot, kept while the bot is stopped
- `docs/specs/voice-hand-over.spec.md`: which programs offer the text agent's hand-over to the brain; HAND-B6 and HAND-AC3 name the bot as one that has the text agent answer and asks no brain
- `docs/specs/agent-traces.spec.md`: where a trace says its question came from; its `Does not own` points to the bot's spec for the trace of a bot question naming no account
- `docs/specs/trace-store.spec.md`: which services get an address of Phoenix
- `docs/specs/overview.spec.md`: the services and the setup scripts; its Purpose says the bot lets accounts "ask the same agent in text"
- `docs/adr/telegram-bot-with-python-telegram-bot.adr.md`: the bot's library and long polling; no criterion contradicts it

## Uncertainties

- U1 failures: a smart agent that holds the connection and never replies, not even `pending`, would block its chat and the bot's stop; does criterion 2 ask the bot for a limit of its own, or do the reply after the wait (BASK-B3) and the service's health check settle it? Shapes whether a behaviour on a client-side limit is written. Route: docs
- U2 existing behaviour: TGB-B19 promises answers of one account in the order of the questions, while a late result comes through the outbox and a later question's reply comes directly; which order does the bot still promise? Shapes how TGB-B19 and TGB-AC18 are reworded. Route: docs
- U3 failures: which words are the "short message" of criterion 2, the reply's own text for each case or a sentence of the bot's? Detail of the message, as TGB-B25 has the bot send the reply's text. Route: plan
- U4 limits: how long is the stop grace period, counting the 60-second wait, sending, the journal line and questions queued behind the one under way in a chat? Detail of the number. Route: plan
- U5 terms: "no question of a person is sent to Claude by the bot itself" stands beside the check, which sends the question to Claude; what does the test of criterion 5 observe? Detail: the sentence before it excepts the check, so the test sees no other model call. Route: plan
- U6 names: a reply's stages and kinds such as `brain`, `connection` and `limit` are not on the closed lists, so an issue names them `other` (ISS-B8); are they added? Detail of the lists in `src/homespeaker/unanswered/cases.py`. Route: plan

## Gaps

- G1 spec update: the bot asks the smart agent and waits 60 seconds for it. `docs/specs/telegram-bot.spec.md` owns it (TGB-B2, TGB-B24, Depends on, Does not own, Purpose); searched it for "wait_seconds", "pending", "smart", "brain": nothing. TGB-B24 already states the text, source and conversation. Findable
- G2 spec update: a pending answer on Telegram: its text is sent, the result follows through the outbox. `docs/specs/telegram-bot.spec.md` owns what the chat gets (TGB-B2, TGB-B19, TGB-B30, TGB-B39, TGB-B41 speak of one direct answer); BASK-B3 and BASK-B4 state the smart agent's side only. Findable
- G3 spec update: the late result reaches its conversation's outbox. `docs/specs/brain-client.spec.md` owns it. Covered by BASK-B4 and BASK-AC3
- G4 spec update: a message left while the bot is stopped waits for it. `docs/specs/outbox.spec.md` owns it. Covered by OUT-B1 and OUT-AC1
- G5 existing behaviour: a caller that waits for a result when the service stops gets no reply line, and the client turns the closed connection into its "can't be reached" reply. `docs/specs/brain-client.spec.md` owns it (`src/homespeaker/brain/service.py` lines 194-196, `src/homespeaker/brain/client.py` lines 63-71); BASK-B7 speaks only of callers told `pending`, BASK-B8 of a brain that cannot be reached. Findable
- G6 spec update: an absent, stopped or failing smart agent is said to the person and later messages are answered. `docs/specs/telegram-bot.spec.md` owns it (TGB-B5 says only that the bot cannot answer at the moment); BASK-B8 and BASK-B9 state the reply the client returns, not the bot going on. Findable
- G7 spec update: the chat's memory is the smart agent's; TGB-B26's second scenario and TGB-AC25 (the model is asked without the first question) become false. `docs/specs/telegram-bot.spec.md` owns it, BRAIN-B3 owns the memory. Findable
- G8 spec update: the bot traces nothing, as the smart agent traces its runs; TGB-B28, TGB-B29, TGB-B42 and TGB-AC27, TGB-AC28, TGB-AC44 lose their subject. `docs/specs/telegram-bot.spec.md` owns them; `send_trace` of the bot's process is called only in `src/homespeaker/telegram/brain.py`, and a check is not traced (CASE-B25). Findable
- G9 spec update: which services get an address of Phoenix. `docs/specs/trace-store.spec.md` owns it (TRC-B12 and TRC-AC11 name `telegram`). Findable
- G10 spec update: the bot adds a journal entry for each reply it waited for, with its failure, and none for a pending one. `docs/specs/question-journal.spec.md` owns it (JRN-B3 adds one for every reply; JRN-B12 names the text agent's unfinished answer). Findable
- G11 spec update: the smart agent journals a run that was answered `pending`, cancelled or cut short by a stop. `docs/specs/brain-records.spec.md` owns it. Covered by BREC-B4 and BREC-AC3
- G12 spec update: the month's cost for the alert counts cache reads, cache writes, long prompts and web searches. `docs/specs/owner-alerts.spec.md` owns it (TGB-B10 works from tokens; ALR-B8, ALR-B9 and ALR-AC11 say the opposite; ALR-B1 says a model without a price costs nothing, while `entries_cost` counts its searches); the sum itself is JRN-B9. Findable
- G13 spec update: what the `telegram` service is given: the bot's keys without the home's position and the Phoenix key, and the folder of the smart agent's socket. `docs/specs/telegram-bot.spec.md` owns it (TGB-B16, TGB-AC4 name five secrets); searched it for "socket", "folder": nothing. `docker-compose.yml` lines 395-396 already mount that folder into `telegram`, read-only, for the gateway's control socket. Findable
- G14 spec update: a stop of the service leaves time for the 60-second wait. `docs/specs/telegram-bot.spec.md` owns it (TGB-B40 and TGB-AC43 count the text agent's model calls). Findable
- G15 spec update: the setup guide says that the bot needs the smart agent and how to start both. `docs/specs/telegram-bot.spec.md` owns it (TGB-B35, TGB-AC36 say neither). Findable
- G16 spec update: what a check and the unfinished-answer rule get for a question of the bot, whose reply holds no tool calls and whose unfinished run names a failure. `docs/specs/question-cases.spec.md` owns it (CASE-B2 and CASE-B7 are stated for the text agent's turn). Findable
- G17 spec update: a pending question is not noted by the program that asked. `docs/specs/question-cases.spec.md` owns it. Covered by CASE-B19 and CASE-AC17
- G18 spec update: a pending question's one log line says `pending`. `docs/specs/question-cases.spec.md` owns it. Covered by CASE-B23 and CASE-AC20
- G19 spec update: which programs have the text agent answer and ask no brain. `docs/specs/voice-hand-over.spec.md` owns it: HAND-B6 names the Telegram bot among the programs that have the text agent answer, and HAND-AC3 says that the bot asks no brain, which criterion 1 makes false; `homespeaker ask` and `voice-check` keep the rule. Findable
- G20 spec update: what the system's overview says the bot is for. `docs/specs/overview.spec.md` owns it: its Purpose says the bot lets approved accounts "ask the same agent in text", and it has to name the smart agent (criterion 7). Findable
- G21 spec update: the trace of a bot question names no account, chat or conversation. `docs/specs/agent-traces.spec.md` line 20 points to `telegram-bot.spec.md` for it (TGB-B42, which G8 removes), so the pointer has to name `brain-records.spec.md`, whose rule keeps the conversation's name out of the smart agent's traces. Covered by BREC-B8 and BREC-AC7

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
