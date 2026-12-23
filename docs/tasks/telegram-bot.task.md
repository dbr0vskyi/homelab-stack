# Telegram bot, an entrance to the home's agent

The home's agent needs a second way in besides the speaker: a Telegram bot that approved people can write to from anywhere, and through which programs of the home can write first. The bot is thin. It carries text and alerts, and holds no agent logic and no memory of a conversation.

This branch already holds a first version, written by hand before this task: `docs/specs/telegram-bot.spec.md` with its two decision records (`telegram-bot-with-python-telegram-bot.adr.md`, `journal-as-files-in-the-shared-data-folder.adr.md`), `src/homespeaker/telegram/`, `src/homespeaker/outbox.py`, `src/homespeaker/journal.py`, small changes in the gateway, the settings, the command line, the Compose file and the scripts, and their tests. Treat it as a draft: check it against the criteria, keep what holds, and correct or complete the rest, documents included. The interfaces named below are used by another task that is built at the same time, so they keep their names and shapes.

The smart agent that will answer the bot's messages is that other task: a service of its own, reached through a Unix socket. Until it exists, the agent of `homespeaker ask` stands in behind the same function (`Incoming` to `Reply`, in `src/homespeaker/telegram/brain.py`). Buttons, confirmations, reminders and quiet hours are later tasks.

The repository is public: no real token, account number, name, place or message text in any file or commit. Tests never touch the network; Telegram is replaced at its boundary.

Acceptance criteria:

1. `homespeaker telegram` answers a text that an approved account sends in a private chat with the agent's answer, whole also when it is longer than one Telegram message.
2. Only the accounts in `TELEGRAM_ACCOUNTS` can use the bot: a message from any other account, or from a group, gets no reply, reaches no agent and costs nothing. Without that setting the bot does not start, exits 2 and names it.
3. The bot only makes requests to Telegram: no webhook and no published port.
4. A program that shares the data folder can write first with `homespeaker.outbox.send(settings, text, conversation=None)`: the message arrives in the approved chat it names, or at the owner, the first approved account, in the order left. It survives a restart and a Telegram that cannot be reached, and one for a chat that is not approved is dropped.
5. A long answer in one chat does not hold up another chat, and one chat's answers keep the order of its questions.
6. The owner is told once when the speaker has not been connected for 3 minutes, and once when it is back, also across a restart of the bot. The gateway's control socket answers `status` with `connected` or `not connected`, also during a turn.
7. From 9:00 the owner gets one summary of the questions that failed the day before, by stage and kind, and nothing on a day without failures.
8. The owner is told when the month's Claude cost, worked out from the tokens of the speaker's and the bot's questions, passes an amount of `SPEAKER_SPEND_ALERTS`, once per amount and month.
9. The journal that 7 and 8 read holds no question, answer, account or error text, takes lines from two processes at once, is bounded in size and age, never writes on the event loop's thread, and a failure to write it changes no answer and leaves one warning.
10. The token, account numbers and message texts appear in no log line at INFO or higher, and the token in no output at all.
11. The Compose service `telegram` is optional, has a memory limit, and gets exactly the Telegram token, the Claude key and the two Langfuse keys as secrets. Only the gateway gets the speaker's key, and only the bot the Telegram token.
12. `homespeaker telegram --list-accounts` prints the number of each account that wrote to the bot in the last day, so that the owner can fill in `TELEGRAM_ACCOUNTS`, and the setup guide explains the steps.
13. Two processes that refresh the tram timetable in one data folder at the same moment never read a half-written file.
