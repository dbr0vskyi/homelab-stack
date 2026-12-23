# Telegram bot: the smart agent answers

The Telegram bot (`docs/specs/telegram-bot.spec.md`) answers with the agent of the speaker, `voice_agent` in `src/homespeaker/telegram/brain.py`. The smart agent now runs as a program of its own (`homespeaker brain`) and is asked over a socket with `homespeaker.brain.client.ask`. This task makes it the one that answers in Telegram. Where behaviour changes, change the spec first.

The bot stays what it is: approved accounts only, one question at a time in each chat, alerts to the owner, no port. Buttons, confirmations and quiet hours are not part of this task.

The repository is public: no real token, account number, name, place or message text in any file or commit. Tests never touch the network; Telegram and the agent's socket are replaced at their boundary.

Acceptance criteria:

1. A text of an approved account is answered by the smart agent: `ask(Incoming(text, conversation, Source.TELEGRAM), wait_seconds=60)` of `homespeaker.brain.client`, with the chat's conversation id as before. `voice_agent` and what only it used are removed, also the bot's own `Incoming` and `Reply`.
2. When the smart agent is not there, stops during a question, or fails, the person gets a short message that says so, and the bot goes on answering later messages.
3. The model calls of a question are in the journal once. The bot writes a line for every reply it waited for, and none for a pending one, whose line the smart agent writes (BREC-B4). When the smart agent is stopped during a question that the bot waits for, a second line that counts the failure is allowed, but no model call is in both.
4. The spending alert uses `homespeaker.costs.entries_cost`, so that cached tokens and web searches count, and the bot's own `cost` is removed. TGB-B10 says so, and a test with cache reads, cache writes and web searches proves it.
5. The Compose service `telegram` has the folder of the smart agent's socket and no home position. It gets no `PHOENIX_API_KEY` and no `PHOENIX_URL` unless something that stays in the bot sends traces. It keeps the Claude key only for the check of unanswered questions (`question-cases.spec.md`), which stays in the bot; no question of a person is sent to Claude by the bot itself. A test holds this.
6. The bot waits 60 seconds for an answer. One that takes longer comes back as pending: its text is sent as it is, and the result reaches the same chat through the outbox, also after a restart of the bot. When the bot is stopped, it still finishes a wait under way, and the stop grace period leaves time for that.
7. The setup guide says that the bot needs the smart agent to run and how to start both, and no longer says that the bot does not ask it yet or that alerts leave out web searches and cached tokens. The README and the overview spec are true too.
8. What the bot does for unanswered questions stays: each question is noted at most once, a failure of the smart agent is a case with its stage and kind, and a pending one is handed on as pending (CASE-B19, CASE-B23). That the smart agent notes its late results, and gives its tool calls with a reply, is not part of this task.
9. `src/homespeaker/telegram/brain.py` is not needed any more. A step of the run that cannot delete a file leaves it empty, and that is no failure: the operator deletes it after the run.
