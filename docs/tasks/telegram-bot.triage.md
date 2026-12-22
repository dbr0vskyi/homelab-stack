# Triage: telegram-bot

## Task

`docs/tasks/telegram-bot.task.md`: check the hand-written draft of the Telegram bot (spec, two decision records, code, tests) against 13 criteria, keep what holds and correct or complete the rest, documents included.

## Acceptance criteria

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

## Intent

- Goal: approved people reach the home's agent from anywhere, and the home can reach them first (messages of other programs, and alerts about the speaker, failures and cost), without exposing the Pi or leaking words, accounts or the token
- In scope: the thin bot, the outbox, the journal and the three alerts, the gateway's `status` answer, the Compose service and scripts, listing accounts, the setup guide, safe refreshing of the timetable by two processes, and the documents that describe these
- Out of scope: the smart agent service and its Unix socket; any agent logic or conversation memory in the bot; buttons, confirmations, reminders and quiet hours; messages that are not text, beyond a fixed reply; alerting when the whole Pi or its connection is down
- Assumptions:
  - A1: the names and shapes to keep are those of the draft: `Incoming(text, conversation, source)`, `Reply(text, failure, model_calls)`, `conversation` written `telegram-<account>`, and `send` with `conversation` passed by name only. If wrong: the other task's calls fail and both sides are changed
  - A2: the other program that writes to the outbox runs as the same user as the bot and mounts the same data folder. If wrong: its messages are not read (files are mode 600) and permissions or mounts change
  - A3: in criterion 8 an amount is passed when the cost is equal to it or above it, and when several are passed between two checks one message about the highest tells them all, as TGB-AC9 says. If wrong: TGB-B10 and TGB-AC9 are rewritten to send one message per amount
  - A4: the "kind" of criterion 7 is the draft's short cause, such as an error's type name, with no provider's message. If wrong: the summary is grouped differently and the journal's field changes
  - A5: cost is an estimate from the token prices in the code, and a model with no price there counts as 0. If wrong: a price source or a required price is added

## Existing documents

- `docs/specs/telegram-bot.spec.md`: the draft spec; starting, answering, strangers, polling, apology, hints, the three alerts, retries, journal privacy, harm and age, outbox, concurrency, listing accounts, the Compose service
- `docs/adr/telegram-bot-with-python-telegram-bot.adr.md`: library and long polling; only one program can poll with a token
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`: monthly JSON-lines files in the volume shared with the gateway; 5 MB per file and 3 months
- `docs/specs/voice-gateway.spec.md`: GATE-B22 and GATE-AC22 state the `status` answer, also during a turn; GATE-B20 and GATE-AC20 the gateway's keys, the speaker's key in no other service
- `docs/specs/settings.spec.md`: CFG-B2 lists the three new settings and defaults, CFG-B4 invalid values, CFG-B5 secrets never written out
- `docs/specs/voice-turn.spec.md`: spoken turns and their trace; says nothing about the journal
- `docs/specs/text-agent.spec.md`: the answer to a question, its failures and its trace; AGT-B23 leaves tracing to the calling program
- `docs/specs/tram-departures.spec.md`: the timetable's download, fallback and pause; says nothing about two processes at once
- `docs/specs/overview.spec.md`: the list of services, `telegram` among them

## Uncertainties

- U1 side effects: criterion 12 asks for each account that wrote in the last day, but a running bot fetches messages, after which Telegram no longer lists them, and two programs cannot poll at once; must the command also show those accounts? Shapes TGB-B15 and whether strangers' numbers are kept. Route: owner
- U2 failures: what happens to an outbox message that Telegram refuses for good, for example a chat that blocked the bot or never started it? In the draft it stays first and holds back every later message. Shapes TGB-B11 and TGB-B18. Route: owner
- U3 failures: what does the sender get when the answer to a question cannot be sent to Telegram, or the bot stops while answering? In the draft the answer is lost and not retried. Shapes whether answers get retry behaviour beyond TGB-B11. Route: owner
- U4 failures: may the parts already sent of a long outbox message be sent twice when a later part fails or the bot stops? In the draft the whole message is sent again. Shapes whether TGB-B11 and TGB-B18 allow repeats. Route: owner
- U5 life cycle: does a restart of the bot during an outage restart the 3 minutes? In the draft it does, and only whether the owner was told is kept. Shapes TGB-B7. Route: owner
- U6 data: does criterion 13 also cover the small file that records a failed timetable download? Detail: it is not the timetable and an unreadable one holds nothing back. Route: plan

## Gaps

- G1 existing behaviour: the contract between the bot and the agent that answers (what is handed over, the conversation's name, what a reply holds, a failure said in words fit to send), owned by `docs/specs/telegram-bot.spec.md`. Searched `docs/specs/` through the capability list and that spec for "conversation", "Incoming", "Reply": TGB-B18 uses "conversation" without defining it, nothing else. Findable
- G2 spec update: the outbox as other programs call it (the function and its arguments, a blank text refused, a message that cannot be kept raising, an unreadable one dropped, a long one sent in several parts), owned by `docs/specs/telegram-bot.spec.md`; TGB-B18 states delivery only. Findable
- G3 spec update: the journal takes entries of two processes at once, is bounded in size, and is not written on the event loop's thread, owned by `docs/specs/telegram-bot.spec.md`; TGB-B13 and TGB-B14 state failure and age only. Findable
- G4 spec update: which questions add a journal entry (spoken and Telegram ones, answered or failed), owned by `docs/specs/telegram-bot.spec.md`; only TGB-AC15 touches it, for spoken turns, and no behaviour states it. Findable
- G5 spec update: account numbers and message texts kept out of log lines at INFO or higher for every message, including outbox messages, alerts and messages that ask nothing, owned by `docs/specs/telegram-bot.spec.md`; TGB-B12 covers the handling of a question only. The token as a secret is stated by CFG-B5. Findable
- G6 spec gap: the setup guide explains how to create the bot, find the account numbers and start it, owned by `docs/specs/telegram-bot.spec.md`. Searched the capability list for "guide" and "README": only the speaker's guide and SYS-B6 on trams and evaluations. Findable
- G7 existing behaviour: messages written while the bot is not running are answered when it starts, and edited messages are ignored, owned by `docs/specs/telegram-bot.spec.md`; no behaviour states either. Findable
- G8 spec update: a cost that cannot be priced counts as 0 with a warning at start, and the month is that of `SPEAKER_TIMEZONE`, owned by `docs/specs/telegram-bot.spec.md`; TGB-B10 states neither. Findable
- G9 existing behaviour: a timetable is replaced in one step, so that processes sharing a data folder never read a half-written one, owned by `docs/specs/tram-departures.spec.md`. Searched it for "half", "at once", "process": no behaviour states it. Findable
- G10 existing behaviour: `ENABLE_TELEGRAM=true` makes the repository's scripts prepare the shared storage and start the bot, owned by `docs/specs/overview.spec.md`. Searched `docs/specs/` for "ENABLE_": nothing. Findable
- G11 existing behaviour: `TELEGRAM_ACCOUNTS` and `SPEAKER_SPEND_ALERTS` are read as comma-separated lists, owned by `docs/specs/settings.spec.md`; CFG-B2 gives names and defaults only. Findable
- G12 existing behaviour: a question asked through Telegram is traced with its question and answer, without the answer waiting for Langfuse, owned by `docs/specs/telegram-bot.spec.md`. Searched it for "trace": only its Depends on and Does not own rows; AGT-B23 leaves the step to the caller and TURN-B21 covers spoken turns. Findable
- G13 existing behaviour: a token that Telegram rejects ends `homespeaker telegram`, with or without `--list-accounts`, with exit code 1 and a line naming `TELEGRAM_BOT_TOKEN`, owned by `docs/specs/telegram-bot.spec.md`. Searched it for "reject", "exits": TGB-B1 covers unset settings only. Findable
- G14 spec update: what `--list-accounts` needs and says (only the token, a line when nobody wrote, exit code 1 when Telegram cannot be asked), owned by `docs/specs/telegram-bot.spec.md`; TGB-B15 states the successful list only. Findable
- G15 existing behaviour: the chat shows a typing sign while an answer is being made, owned by `docs/specs/telegram-bot.spec.md`. Searched it for "typing", "sign": nothing. Findable
- G16 existing behaviour: a bot that starts while Telegram cannot be reached keeps trying and does not exit, owned by `docs/specs/telegram-bot.spec.md`. Searched it for "start", "reached": TGB-B11 covers sending only. Findable
- G17 spec gap: the bot keeps no memory of a conversation and the agent that stands in answers each message on its own, owned by `docs/specs/telegram-bot.spec.md`. Searched it for "memory", "on its own": no behaviour or criterion states it. Findable
- G18 spec update: a restart of the bot repeats no daily summary and no spending alert already sent, owned by `docs/specs/telegram-bot.spec.md`; TGB-B9 and TGB-B10 say once, and only TGB-AC7 names a restart, for outages. Findable
- G19 existing behaviour: an alert that cannot be made or sent does not hold back the other kinds of alert, owned by `docs/specs/telegram-bot.spec.md`. Searched it for "hold": only TGB-B19, on chats. Findable

## Owner decisions

- U1: Should `--list-accounts` also show accounts whose messages a running bot has already fetched?
  - Options: a) no, the owner runs it while the bot is stopped and has the account write first; b) yes, the running bot keeps the numbers of accounts that wrote in the last day for the command to print
  - Default: a
  - If wrong: the owner has to stop the bot and have the account write again to add it, and criterion 12 is met only for messages no bot has fetched
- U2: What should the bot do with an outbox message that Telegram refuses for good?
  - Options: a) keep trying it and hold back the later ones; b) drop it with a warning and send the later ones; c) keep it and send messages of other chats meanwhile
  - Default: a
  - If wrong: one blocked chat stops every later message of the home until the owner removes the file
- U3: Should an answer that cannot be delivered be sent again later?
  - Options: a) no, the person asks again; b) yes, it is left in the outbox and retried
  - Default: a
  - If wrong: an answer is silently lost when the network drops or the bot restarts while answering
- U4: When a long outbox message is only partly sent, may the parts already sent arrive a second time?
  - Options: a) yes, the whole message is sent again; b) no, only the parts not yet sent are sent
  - Default: a
  - If wrong: the reader sees parts of a long message twice after a network failure or a restart
- U5: If the bot restarts while the speaker is down and before the owner was told, do the 3 minutes start over?
  - Options: a) yes, they are counted from the restart; b) no, the start of the outage is kept across the restart
  - Default: a
  - If wrong: the alert comes later than 3 minutes after the outage began, and never while the bot restarts more often than that

## Route

- Deliver: code
- Route: discovery
