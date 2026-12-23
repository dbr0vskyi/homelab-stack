# Telegram bot

## Purpose

The Telegram bot, `homespeaker telegram`, carries text between approved people and the home's agent, and lets programs of the home write to them. It runs as a service of the stack. An approved account is a Telegram account whose number is in `TELEGRAM_ACCOUNTS`, and the owner is the first of them. What the bot tells the owner on its own is described in `owner-alerts.spec.md`, how programs write first through the outbox in `outbox.spec.md`, and the record of questions in `question-journal.spec.md`.

## Depends on

- `settings.spec.md`: the token, the approved accounts, the Claude key, the home's position and the hiding of a secret's value
- `text-agent.spec.md`: the answer to a question, its trace and the limits of its model calls
- `outbox.spec.md`: which failures to send a message of the outbox are tried again
- `question-journal.spec.md`: the entry that a question adds
- Outside: Telegram's Bot API
- Outside: Docker with Compose v2

## Does not own

- How a question is answered and what a trace holds: `text-agent.spec.md`
- What the bot tells the owner on its own: `owner-alerts.spec.md`
- How a program of the home writes first: `outbox.spec.md`
- Which questions the journal holds and what an entry says: `question-journal.spec.md`
- The list of the services the stack defines and how setup starts the bot: `overview.spec.md`

## Behaviours

### TGB-B1 Starting needs the token, an account and the Claude key

WHEN `homespeaker telegram` starts without `--list-accounts` while `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ACCOUNTS` or `ANTHROPIC_API_KEY` is not set (CFG-B2) THE command SHALL exit with code 2 and print the name of each of them that is not set.

- GIVEN no `TELEGRAM_ACCOUNTS` WHEN `homespeaker telegram` runs THEN it exits 2, names `TELEGRAM_ACCOUNTS` and makes no request
- GIVEN all three set WHEN `homespeaker telegram` runs THEN it keeps running

### TGB-B20 A rejected token ends the program

WHEN Telegram rejects the token of `TELEGRAM_BOT_TOKEN` as `homespeaker telegram` starts, with `--list-accounts` or without it, THE command SHALL exit with code 1 and print a line that names `TELEGRAM_BOT_TOKEN` without the token's value (CFG-B5).

- GIVEN a token that Telegram refuses WHEN `homespeaker telegram` runs THEN it exits 1, says that Telegram rejected the token in `TELEGRAM_BOT_TOKEN` and writes the token nowhere
- GIVEN the same token WHEN `homespeaker telegram --list-accounts` runs THEN it exits 1 with the same line

### TGB-B21 A start waits for Telegram

WHEN the bot starts while Telegram cannot be reached THE bot SHALL keep trying to reach it instead of ending.

- GIVEN a Telegram that cannot be reached for ten minutes after the start WHEN it can be reached THEN the bot answers a text that waits there
- GIVEN a token that Telegram refuses WHEN the start reaches Telegram THEN the bot ends (TGB-B20)

### TGB-B22 Texts written while the bot was stopped are answered

WHEN the bot starts while Telegram still holds a text that an approved account sent in a private chat THE bot SHALL answer that text.

- GIVEN a text written an hour ago to a stopped bot WHEN the bot starts THEN the account gets an answer
- GIVEN a text written two days ago to a stopped bot, which Telegram has dropped WHEN the bot starts THEN nothing is sent

### TGB-B2 An approved account gets the agent's answer

WHEN an approved account sends the bot, in a private chat, a text that is not a command THE bot SHALL answer it there with the agent's answer.

- GIVEN an approved account WHEN it asks a question THEN the agent is asked that question once and its answer arrives in that chat
- GIVEN an agent that takes several minutes WHEN it answers THEN the answer arrives in that chat

### TGB-B23 A long message arrives whole

WHEN an answer or a message of the outbox is longer than Telegram allows in one message THE bot SHALL send all of its text as several messages, in the order of the text.

- GIVEN an answer longer than Telegram allows in one message WHEN it is sent THEN it arrives whole, in several messages
- GIVEN a message of the outbox one character over that length WHEN it is sent THEN it arrives in two messages

### TGB-B24 The agent is given the message and its conversation

WHEN the bot asks the agent about a text that an approved account sent in a private chat THE bot SHALL give it that text, the source `telegram` and, as the conversation, `telegram-` followed by the account's number.

- GIVEN the account 100 WHEN it writes `hi` THEN the agent is given `hi`, the source `telegram` and the conversation `telegram-100`
- GIVEN two texts of one account and one of another WHEN the agent is asked THEN the first two come with one conversation and the third with another

### TGB-B25 Only the words of a reply reach the chat

WHEN the agent's reply also holds its model calls, or the stage and kind of a failure, THE bot SHALL send the chat the reply's text and nothing else of the reply.

- GIVEN a reply that holds an apology, the stage `agent` and a kind of failure WHEN the bot answers THEN the chat gets the apology only

### TGB-B26 The bot keeps no memory of a chat

WHEN an approved account sends a text THE bot SHALL give the agent nothing of the chat's earlier messages.

- GIVEN a chat whose last question named a stop WHEN the account then writes `and the next one?` THEN the agent is given that text, and nothing of the earlier question or its answer
- GIVEN the agent of `homespeaker ask` answering for the bot WHEN the same two texts come THEN the model is asked the second without the first

### TGB-B27 The chat shows that an answer is being made

WHEN the bot is waiting for the agent's answer to a question THE bot SHALL show Telegram's typing sign in that chat until it has the answer.

- GIVEN an answer that takes 20 seconds WHEN the bot waits for it THEN the chat shows the sign all that time
- GIVEN a command or a photo WHEN the bot answers it THEN it shows no sign
- GIVEN a Telegram that does not take the sign WHEN the answer arrives THEN it is sent all the same

### TGB-B28 A question asked of the bot is traced

WHEN the agent has answered, or failed to answer, a question that the bot asked it THE bot SHALL have the agent trace that question and its outcome once (AGT-B15).

- GIVEN `PHOENIX_API_KEY` set WHEN an approved account's question is answered THEN one trace holds the question and the answer
- GIVEN the key set WHEN the model call fails THEN one trace holds the question and no answer
- GIVEN the key set WHEN an approved account sends `/start` THEN nothing is traced

### TGB-B29 The answer does not wait for Phoenix

WHEN the trace of a question is being sent THE bot SHALL send that question's answer without waiting for the trace to arrive.

- GIVEN a Phoenix that needs 5 seconds to take a trace WHEN a question is answered THEN the answer arrives before those 5 seconds have passed

### TGB-B42 A trace does not say who asked

WHEN the bot has a question traced (TGB-B28) THE bot SHALL add to that trace no account number, no name of an account or a chat and no conversation (TGB-B24).

- GIVEN the account 987654321 WHEN it asks a question that names no one THEN its trace holds neither `987654321`, `telegram-987654321` nor the account's first name
- GIVEN a question whose words hold a number WHEN it is traced THEN the trace holds those words as they were written

### TGB-B30 An answer that did not arrive is not sent later

WHEN an answer, or a part of it, has not reached the chat because Telegram did not take it, or because the bot stopped after it had asked Telegram for messages newer than the question, THE bot SHALL not send it at a later time.

- GIVEN a Telegram that does not take an answer WHEN the account asks its next question THEN only that question's answer arrives
- GIVEN a bot that has asked Telegram for newer messages and is still working out an answer WHEN it is killed and restarted THEN it does not answer that question

### TGB-B39 An answer under way is sent before the bot stops

WHEN `homespeaker telegram` gets SIGTERM while a question is being answered THE bot SHALL send that question's answer before it ends.

- GIVEN an answer that takes a minute WHEN the bot gets SIGTERM ten seconds after the question THEN the answer arrives and the command then exits with code 0
- GIVEN a question that the agent fails to answer WHEN the bot gets SIGTERM while the agent works on it THEN the account gets the apology (TGB-B5) before the command ends

### TGB-B41 An answer under way is journalled before the bot stops

WHEN `homespeaker telegram` gets SIGTERM while a question is being answered THE bot SHALL add that question's entry to the journal (JRN-B3) before it ends.

- GIVEN an answer that takes a minute WHEN the bot gets SIGTERM ten seconds after the question THEN the journal holds the question's entry when the command has exited

### TGB-B3 Nobody else gets anything

WHEN a message comes from an account that is not approved, or from a group, THE bot SHALL send nothing and ask the agent nothing.

- GIVEN an account that is not approved WHEN it writes to the bot THEN no message is sent and no model is called
- GIVEN a group with an approved account in it WHEN that account writes there THEN no message is sent and no model is called

### TGB-B31 An edited message is not answered

WHEN an account edits a message that it sent to the bot THE bot SHALL send nothing and ask the agent nothing.

- GIVEN an answered question WHEN the approved account edits it THEN no new message arrives and no model is called

### TGB-B4 The bot accepts no connection

WHEN the bot runs THE bot SHALL get its messages by asking Telegram for them, with no published port and no webhook.

- GIVEN the Compose file WHEN the `telegram` service is read THEN it publishes no port

### TGB-B5 A failed question is apologised for

WHEN the agent fails to answer a question THE bot SHALL say in the chat that it cannot answer at the moment.

- GIVEN a Claude API that cannot be reached WHEN an approved account asks a question THEN it gets the apology, which holds no cause

### TGB-B6 Other messages get a hint

WHEN an approved account sends a command, or a message that is not text, THE bot SHALL answer with a fixed sentence that says what it can do, without asking the agent.

- GIVEN an approved account WHEN it sends `/start` THEN it is greeted and no model is called
- GIVEN an approved account WHEN it sends a photo THEN it is told that the bot reads text only

### TGB-B11 What could not be sent is tried again

WHEN an alert cannot be sent, or a message of the outbox cannot be sent for the moment (OUT-B12), THE bot SHALL keep trying to send it, at most one minute apart, for as long as it is due.

- GIVEN a speaker that stays away and a Telegram that cannot be reached for ten minutes WHEN Telegram can be reached THEN the message that the speaker is down arrives once
- GIVEN a speaker that was away and is back before Telegram can be reached WHEN Telegram can be reached THEN nothing about that outage is sent

### TGB-B12 The log holds no words and no accounts

WHEN the bot or the gateway handles a question, or the bot handles any other message, THE program SHALL keep the words of questions and messages, account numbers and the text of errors about them out of every log line above DEBUG.

- GIVEN a question that fails WHEN the failure is logged THEN no line at INFO or higher holds a word of it, the account's number or the provider's message
- GIVEN a message of an account, or for a chat, that is not approved WHEN the bot drops it THEN no line at INFO or higher holds its words or the number
- GIVEN an alert or a message of the outbox that cannot be sent WHEN the failure is logged THEN the line names the kind of error and holds neither the words nor the number

### TGB-B19 A long answer holds up only its own chat

WHEN an approved account asks a question while another account's question is being answered THE bot SHALL have it answered without waiting for the other.

- GIVEN one account waiting for an answer WHEN a second account asks THEN the second gets its answer first if it is ready first
- GIVEN two questions of one account WHEN they are answered THEN the answers arrive in the order of the questions

### TGB-B15 The bot lists who wrote to it

WHEN `homespeaker telegram --list-accounts` runs THE command SHALL print the number and first name of each account that sent a message among the 100 oldest updates of the last day that no running bot has fetched.

- GIVEN one account that has just written to a new bot WHEN the command runs THEN it prints that account's number and exits 0
- GIVEN two messages of an account that is not approved WHEN the command runs THEN that account is listed once
- GIVEN 101 messages waiting, the newest of them the only one of its account WHEN the command runs THEN that account is not listed

### TGB-B37 Listing says when it may be cut short

WHEN `homespeaker telegram --list-accounts` gets 100 updates from Telegram, the most it reads, THE command SHALL print a line that says the list may miss accounts that wrote after them.

- GIVEN 100 messages waiting WHEN the command runs THEN it lists their accounts, prints that line and exits 0
- GIVEN 99 messages waiting WHEN the command runs THEN it prints no such line

### TGB-B38 Listing takes no message away

WHEN `homespeaker telegram --list-accounts` runs THE command SHALL leave every message that waits at Telegram waiting there for the bot.

- GIVEN a text that the command has listed WHEN the bot starts THEN it is answered
- GIVEN 101 messages waiting WHEN the command has run THEN all 101 still wait at Telegram

### TGB-B32 Listing needs no account and no Claude key

WHEN `homespeaker telegram --list-accounts` runs while `TELEGRAM_ACCOUNTS` or `ANTHROPIC_API_KEY` is not set THE command SHALL list the accounts as it does with both set.

- GIVEN the token set and neither accounts nor a Claude key WHEN the command runs THEN it lists the accounts and exits 0

### TGB-B36 Listing needs the token

WHEN `homespeaker telegram --list-accounts` runs while `TELEGRAM_BOT_TOKEN` is not set (CFG-B2) THE command SHALL exit with code 2 and print the name `TELEGRAM_BOT_TOKEN`.

- GIVEN no token WHEN the command runs THEN it exits 2 and makes no request

### TGB-B33 Listing says when nobody wrote

WHEN `homespeaker telegram --list-accounts` finds no message waiting at Telegram THE command SHALL print a line that says nobody wrote to the bot in the last day, and exit with code 0.

- GIVEN a bot that nobody has written to WHEN the command runs THEN it says so and exits 0

### TGB-B34 Listing that cannot ask Telegram fails

WHEN `homespeaker telegram --list-accounts` cannot get the messages from Telegram, for another reason than a rejected token, THE command SHALL print a line that says Telegram cannot be asked, with the kind of the error, and exit with code 1.

- GIVEN a Telegram that cannot be reached WHEN the command runs THEN it prints such a line and exits 1
- GIVEN a token that Telegram refuses WHEN the command runs THEN it prints the line of TGB-B20 instead

### TGB-B35 The setup guide explains the bot

WHEN the setup guide is read THE repository SHALL give in it the steps to create the bot, to find, while the bot is not running, the numbers of the accounts to approve, and to start the bot.

- GIVEN `docs/setup-guide.md` WHEN its part on the Telegram bot is read THEN it says how to get a token from @BotFather, how to list the numbers with `--list-accounts` while the bot is not running, and how to set `TELEGRAM_ACCOUNTS` and start the bot

### TGB-B16 The bot's service gets only the keys it uses

WHEN the `telegram` service starts THE service SHALL give the bot exactly `TELEGRAM_BOT_TOKEN`, `ANTHROPIC_API_KEY`, `PHOENIX_API_KEY`, `SPEAKER_HOME_POSITION` and `GITHUB_ISSUES_TOKEN`, as Compose secrets and none of them as an environment variable.

- GIVEN the Compose file WHEN every service is read THEN only `telegram` names `TELEGRAM_BOT_TOKEN`
- GIVEN the Compose file WHEN every service is read THEN only `telegram` names `GITHUB_ISSUES_TOKEN`

### TGB-B17 The bot's service is optional and bounded

WHEN the Compose file is read THE `telegram` service SHALL have a profile that no other service has, and a memory limit.

- GIVEN only the gateway's profile enabled WHEN the stack starts THEN no bot runs

### TGB-B40 A stop of the service leaves time for an answer

WHEN the Compose file is read THE `telegram` service SHALL have a stop grace period of at least the silence limit of a try of a model call (AGT-B21) times the tries of one call (AGT-B22) times the most model calls of one turn (AGT-B13).

- GIVEN those limits, 15 seconds, 2 tries and 6 model calls for 5 rounds of tool calls, WHEN the `telegram` service is read THEN its stop grace period is 180 seconds or more

## Acceptance criteria

- TGB-AC1 (TGB-B1): `homespeaker telegram` without the token, an account or the Claude key exits 2, names what is missing and makes no request
- TGB-AC2 (TGB-B2, TGB-B23): A text from an approved account in a private chat is asked of the agent once and the whole answer is sent to that chat
- TGB-AC3 (TGB-B3): A message from another account, or from an approved one in a group, causes no message and no model call
- TGB-AC4 (TGB-B4, TGB-B16, TGB-B17): The `telegram` service of `docker-compose.yml` publishes no port, has its own profile and a memory limit, names its five secrets as secrets and none in its environment, and no other service names the bot's token or the GitHub token
- TGB-AC5 (TGB-B5): With a question that the agent fails to answer, the account gets the apology and nothing of the cause
- TGB-AC6 (TGB-B6): A command and a photo from an approved account each get their sentence and call no model
- TGB-AC10 (TGB-B11): An alert whose sending fails is sent at the next check, once
- TGB-AC11 (TGB-B12): After an answered and a failed question no log line at INFO or higher holds a word of the question or the answer, the account's number or the token
- TGB-AC14 (TGB-B15): `--list-accounts` prints the number of an account whose message waits, and nothing is sent
- TGB-AC17 (TGB-B11): A message of the outbox whose sending fails for the moment stays there and is sent at a later try
- TGB-AC18 (TGB-B19): While one account's question is being answered, another account gets its answer, and one account's answers keep their order
- TGB-AC19 (TGB-B20): With a token that Telegram rejects, `homespeaker telegram` exits 1 with and without `--list-accounts`, names `TELEGRAM_BOT_TOKEN` and writes the token nowhere
- TGB-AC20 (TGB-B21): Started while Telegram cannot be reached, the bot does not exit and answers a waiting text once Telegram answers
- TGB-AC21 (TGB-B22): A text that waits at Telegram when the bot starts is answered
- TGB-AC22 (TGB-B23): A message of the outbox longer than Telegram allows in one message arrives whole, in several
- TGB-AC23 (TGB-B24): The agent is given the text, the source `telegram` and the account's conversation, the same for two texts of one chat and different for another chat
- TGB-AC24 (TGB-B25): Of a reply that holds a failure and model calls, the chat gets the text only
- TGB-AC25 (TGB-B26): The model is asked the second question of a chat without the first and without its answer
- TGB-AC26 (TGB-B27): While a question waits for its answer the chat gets the typing sign, and a command and a photo get none
- TGB-AC27 (TGB-B28): With `PHOENIX_API_KEY` set, each answered and each failed question of an approved account is traced once, and a command not at all
- TGB-AC28 (TGB-B29): With a Phoenix that holds a trace for 5 seconds, the answer arrives before the trace is taken
- TGB-AC29 (TGB-B30): An answer that Telegram did not take is not sent at a later time
- TGB-AC30 (TGB-B31): An edited message gets no reply and causes no model call
- TGB-AC31 (TGB-B12): A stranger's message, a dropped message of the outbox and one that cannot be sent leave no log line at INFO or higher with their words or an account's number
- TGB-AC32 (TGB-B15): An account that wrote twice, approved or not, is listed once
- TGB-AC33 (TGB-B32): `--list-accounts` with the token set and neither accounts nor a Claude key lists the accounts and exits 0
- TGB-AC34 (TGB-B33): With no message waiting, `--list-accounts` says that nobody wrote and exits 0
- TGB-AC35 (TGB-B34): With a Telegram that cannot be reached, `--list-accounts` exits 1 and names the kind of error
- TGB-AC36 (TGB-B35): The setup guide shows how to create the bot, list the account numbers and start the bot
- TGB-AC37 (TGB-B36): `--list-accounts` without the token exits 2 and names `TELEGRAM_BOT_TOKEN`
- TGB-AC38 (TGB-B15): With 101 messages waiting, `--list-accounts` lists an account whose only message is the 100th oldest and not one whose only message is the newest
- TGB-AC39 (TGB-B37): `--list-accounts` says that accounts may be missing when 100 messages wait, and not when 99 do
- TGB-AC40 (TGB-B38): After `--list-accounts` has run with 101 messages waiting, Telegram still holds all 101 for the bot
- TGB-AC41 (TGB-B39): With SIGTERM sent while a question is being answered, the chat gets the answer and the command then exits with code 0
- TGB-AC42 (TGB-B41): With SIGTERM sent while a question is being answered, the journal holds that question's entry when the command has exited
- TGB-AC43 (TGB-B40): The stop grace period of the `telegram` service is at least the product of the silence limit of a try, the tries of a model call and the most model calls of a turn, as the agent sets them
- TGB-AC44 (TGB-B42): The trace of a question asked of the bot holds neither the account's number, the account's first name nor the conversation, and holds the question's words as written
