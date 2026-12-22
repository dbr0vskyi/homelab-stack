# Telegram bot: the smart agent answers

The Telegram bot (`docs/specs/telegram-bot.spec.md`) answers with the agent of the speaker, `voice_agent` in `src/homespeaker/telegram/brain.py`. The smart agent now runs as a program of its own (`homespeaker brain`) and is asked over a socket with `homespeaker.brain.client.ask`. This task makes it the one that answers in Telegram. Where behaviour changes, change the spec first.

The bot stays what it is: approved accounts only, one question at a time in each chat, alerts to the owner, no port. Buttons, confirmations and quiet hours are not part of this task.

The repository is public: no real token, account number, name, place or message text in any file or commit. Tests never touch the network; Telegram and the agent's socket are replaced at their boundary.

Acceptance criteria:

1. A text of an approved account is answered by the smart agent, asked with the chat's conversation id and Telegram as its source. `voice_agent` and what only it used are removed.
2. When the smart agent is not there, stops during a question, or fails, the person gets a short message that says so, and the bot goes on answering later messages.
3. Each question is in the journal once, with the cost of its model calls and, if it failed, the stage and kind of failure. The bot writes the line for every reply it gets, except a pending one: the smart agent writes the line of a late result itself.
4. The spending alert adds up costs with the smart agent's shared function, so that cached tokens and web searches count.
5. The Compose service `telegram` gets no Claude key and no Langfuse key, and reaches the smart agent's socket. `homespeaker telegram` starts without a Claude key. A test holds this.
6. The bot waits 60 seconds for an answer. One that takes longer comes back as pending: its text is sent as it is, and the result reaches the same chat through the outbox, also after a restart of the bot. When the bot is stopped, it still finishes a wait under way, and the stop grace period leaves time for that.
7. The setup guide says that the bot needs the smart agent to run.
