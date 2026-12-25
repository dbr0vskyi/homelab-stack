# Telegram bot

## Purpose

The Telegram bot, `homespeaker telegram`, carries text between approved people and the brain, the home's larger agent, and lets programs of the home write to them. It runs as a service of the stack. An approved account is a Telegram account whose number is in `TELEGRAM_ACCOUNTS`, and the owner is the first of them. What the bot tells the owner on its own is described in `owner-alerts.spec.md`, how programs write first through the outbox in `outbox.spec.md`, and the record of questions in `question-journal.spec.md`.

## Depends on

- `settings.spec.md`: the token, the approved accounts, the Claude key and the hiding of a secret's value
- `brain-client.spec.md`: asking the brain, a pending reply and its late result, and the replies when the brain fails or cannot be reached
- `outbox.spec.md`: a message's way to its chat, and which failures to send one are tried again
- `question-journal.spec.md`: the entry that a question adds
- `question-cases.spec.md`: the check of an answered question
- `conversation-reading.spec.md`: the reading of a chat's finished conversation
- Outside: Telegram's Bot API
- Outside: Docker with Compose v2

## Does not own

- How a question is answered, and what is remembered of a chat: `brain.spec.md`
- How a message reaches the brain, and how its reply and a late result come back: `brain-client.spec.md`
- What is traced of a run of the brain: `brain-records.spec.md`
- What the bot tells the owner on its own: `owner-alerts.spec.md`
- How a program of the home writes first: `outbox.spec.md`
- Which questions the journal holds and what an entry says: `question-journal.spec.md`
- When a question is checked and what a check finds: `question-cases.spec.md`
- The conversation that the bot holds of a chat for its reading, and what a reading finds: `conversation-reading.spec.md`
- The buttons under an answer, and what a press of one does: `answer-buttons.spec.md`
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

### TGB-B2 An approved account gets the brain's reply

WHEN an approved account sends the bot, in a private chat, a text that is not a command THE bot SHALL send that chat the text of the brain's reply to it.

- GIVEN an approved account WHEN it asks a question that the brain answers within 60 seconds THEN the brain is asked it once and the answer arrives in that chat
- GIVEN a question whose run takes 90 seconds WHEN 60 seconds have passed THEN the chat gets the sentence that the answer will follow, and the answer arrives there when the run has ended (BASK-B4)
- GIVEN such a question and a bot that is stopped before the run ends WHEN the run has ended and the bot is started THEN the answer arrives in that chat (TGB-B18)

### TGB-B23 A long message arrives whole

WHEN a message that the bot sends is longer than Telegram allows in one message THE bot SHALL send its text as several messages, in the order of the text, leaving out nothing but a part that would hold white space only.

- GIVEN an answer or an alert longer than Telegram allows in one message WHEN it is sent THEN it arrives whole, in several messages
- GIVEN a message of the outbox one character over that length WHEN it is sent THEN it arrives in two messages
- GIVEN a message of the outbox whose one character over that length is a line break WHEN it is sent THEN it arrives in one message, without the line break

### TGB-B46 A message's text is sent as it is

WHEN the bot sends a message THE bot SHALL send the message's text to Telegram as plain text and unchanged, links included, save for the division of TGB-B23.

- GIVEN an answer that holds a link, `*now*` and `<b>` WHEN the bot sends it THEN the chat shows all three as they are written
- GIVEN a message of the outbox that holds a link with a query WHEN the bot sends it THEN the text that arrives is the text the program left

### TGB-B47 Messages are sent without link previews

WHEN the bot sends a message THE bot SHALL ask Telegram for no link preview, so that Telegram does not open a link of the message by itself: a web page that the brain reads could lead the brain to write words of a chat into a link, and opening that link would hand those words to whoever runs the page it leads to.

- GIVEN an answer that holds a link WHEN the bot sends it THEN it asks Telegram for no preview
- GIVEN a message of the outbox sent in two parts, with a link in the second WHEN the bot sends it THEN it asks for no preview with each part
- GIVEN the hint that a photo gets, which holds no link WHEN the bot sends it THEN it asks for no preview all the same

### TGB-B24 The brain is given the message and its conversation

WHEN the bot asks the brain about a text that an approved account sent in a private chat THE bot SHALL give it that text, the source `telegram`, `telegram-` followed by the account's number as the conversation, and 60 as `wait_seconds` (BASK-B3).

- GIVEN the account 100 WHEN it writes `hi` THEN the brain is given `hi`, the source `telegram`, the conversation `telegram-100` and a wait of 60 seconds
- GIVEN two texts of one account and one of another WHEN the brain is asked THEN the first two come with one conversation and the third with another

### TGB-B25 Only the words of a reply reach the chat

WHEN the brain's reply also holds its model calls, or the stage and kind of a failure, THE bot SHALL send the chat the reply's text and nothing else of the reply.

- GIVEN a reply that holds an apology, the stage `brain` and a kind of failure WHEN the bot answers THEN the chat gets the apology only

### TGB-B26 The bot gives the brain no memory of a chat

WHEN an approved account sends a text THE bot SHALL give the brain nothing of the chat's earlier messages.

- GIVEN a chat whose last question named a stop WHEN the account then writes `and the next one?` THEN the brain is given that text, and nothing of the earlier question or its answer

### TGB-B27 The chat shows that an answer is being made

WHEN the bot is waiting for the brain's reply to a question THE bot SHALL show Telegram's typing sign in that chat until it has the reply.

- GIVEN an answer that takes 20 seconds WHEN the bot waits for it THEN the chat shows the sign all that time
- GIVEN a command or a photo WHEN the bot answers it THEN it shows no sign
- GIVEN a Telegram that does not take the sign WHEN the answer arrives THEN it is sent all the same

### TGB-B43 The bot asks Claude only to check a question and to read a conversation

WHEN the bot runs THE bot SHALL send the Claude API no request but the calls of checks (CASE-B6) and of readings (READ-B9).

- GIVEN `SPEAKER_CASE_DAYS` above 0 WHEN the brain answers one question and 30 minutes pass THEN the one request that the bot sends to the Claude API is the check's
- GIVEN `SPEAKER_CASE_DAYS` above 0 WHEN the brain answers two questions of a chat and 30 minutes pass THEN the bot sends their two checks and one reading
- GIVEN `SPEAKER_CASE_DAYS=0` WHEN the brain answers two questions and 30 minutes pass THEN the bot sends the Claude API nothing

### TGB-B30 A reply that did not arrive is not sent later

WHEN the text of a reply to a question, or a part of it, has not reached the chat because Telegram did not take it, or because the bot stopped after it had asked Telegram for messages newer than the question, THE bot SHALL not send it at a later time.

- GIVEN a Telegram that does not take an answer WHEN the account asks its next question THEN only that question's answer arrives
- GIVEN a bot that has asked Telegram for newer messages and is still waiting for a reply WHEN it is killed and restarted THEN it does not answer that question
- GIVEN a pending reply whose text Telegram did not take WHEN the run has ended THEN its result arrives in the chat all the same (BASK-B4)

### TGB-B39 An answer under way is sent before the bot stops

WHEN `homespeaker telegram` gets SIGTERM while a question is being answered THE bot SHALL send the text of the brain's reply to that question before it ends.

- GIVEN an answer that takes 30 seconds WHEN the bot gets SIGTERM ten seconds after the question THEN the answer arrives and the command then exits with code 0
- GIVEN a run that takes 90 seconds WHEN the bot gets SIGTERM ten seconds after the question THEN the chat gets the sentence that the answer will follow before the command ends
- GIVEN a question that the brain fails to answer WHEN the bot gets SIGTERM while the brain works on it THEN the account gets the apology (TGB-B5) before the command ends

### TGB-B41 An answer under way is journalled before the bot stops

WHEN `homespeaker telegram` gets SIGTERM while a question is being answered THE bot SHALL add, before it ends, the entry that JRN-B3 gives that question.

- GIVEN an answer that takes 30 seconds WHEN the bot gets SIGTERM ten seconds after the question THEN the journal holds the question's entry when the command has exited
- GIVEN a run that takes 90 seconds WHEN the bot gets SIGTERM ten seconds after the question THEN the command exits without an entry of the bot for that question (JRN-B18)

### TGB-B3 Nobody else gets anything

WHEN a message comes from an account that is not approved, or from a group, THE bot SHALL send nothing and ask the brain nothing.

- GIVEN an account that is not approved WHEN it writes to the bot THEN no message is sent and no model is called
- GIVEN a group with an approved account in it WHEN that account writes there THEN no message is sent and no model is called

### TGB-B31 An edited message is not answered

WHEN an account edits a message that it sent to the bot THE bot SHALL send nothing and ask the brain nothing.

- GIVEN an answered question WHEN the approved account edits it THEN no new message arrives and no model is called

### TGB-B4 The bot accepts no connection

WHEN the bot runs THE bot SHALL get its messages by asking Telegram for them, with no published port and no webhook.

- GIVEN the Compose file WHEN the `telegram` service is read THEN it publishes no port

### TGB-B5 A failed question is apologised for

WHEN the brain gives no answer to a question, because it cannot be reached or its run fails, THE bot SHALL send the chat the sentence of that reply, which says so (BASK-B8, BASK-B9).

- GIVEN no brain running WHEN an approved account asks a question THEN it gets the sentence that the brain cannot be reached, and once the brain runs, its next question is answered
- GIVEN a brain that is stopped while the bot waits, so that the run is cut short, WHEN the bot has the reply (BASK-B18) THEN the account gets the sentence that the brain could not finish, with each reminder and task that the run changed
- GIVEN a brain whose model cannot be reached WHEN an approved account asks a question THEN it gets the sentence that the brain could not answer, which holds no cause

### TGB-B6 Other messages get a hint

WHEN an approved account sends a command, or a message that is not text, THE bot SHALL answer with a fixed sentence that says what it can do, without asking the brain.

- GIVEN an approved account WHEN it sends `/start` THEN it is greeted and no model is called
- GIVEN an approved account WHEN it sends a photo THEN it is told that the bot reads text only

### TGB-B11 What could not be sent is tried again

WHEN an alert cannot be sent, or a message of the outbox cannot be sent for the moment (OUT-B12), THE bot SHALL keep trying to send it, at most one minute apart, for as long as it is due.

- GIVEN a speaker that stays away and a Telegram that cannot be reached for ten minutes WHEN Telegram can be reached THEN the message that the speaker is down arrives once
- GIVEN a speaker that was away and is back before Telegram can be reached WHEN Telegram can be reached THEN nothing about that outage is sent

### TGB-B12 The log holds no words and no accounts

WHEN the bot or the gateway handles a question, or the bot handles any other message or a press of a button, THE program SHALL keep the words of questions, answers and messages, account numbers and the text of errors about them out of every log line above DEBUG.

- GIVEN a question that fails WHEN the failure is logged THEN no line at INFO or higher holds a word of it, the account's number or the provider's message
- GIVEN a message or a press of an account that is not approved, or a message for such a chat, WHEN the bot drops it THEN no line at INFO or higher holds a word of the message or of the pressed answer, or the number
- GIVEN an alert or a message of the outbox that cannot be sent WHEN the failure is logged THEN the line names the kind of error and holds neither the words nor the number

### TGB-B19 A long answer holds up only its own chat

WHEN an approved account asks a question while another account's question is being answered THE bot SHALL ask the brain about it without waiting for the other's reply.

- GIVEN one account waiting for an answer WHEN a second account asks THEN the second gets its answer first if it is ready first
- GIVEN two questions of one account WHEN the bot has sent the brain's reply to each THEN the replies have arrived in the order of the questions
- GIVEN a first question of a chat whose reply was pending WHEN the account asks a second THEN the bot asks the brain about it without waiting for the first's late result, which may reach the chat after the second's reply

### TGB-B15 The bot lists who wrote to it

WHEN `homespeaker telegram --list-accounts` runs THE command SHALL print the number and first name of each account that sent a message among the 100 oldest updates of the last day that no running bot has fetched.

- GIVEN one account that has just written to a new bot WHEN the command runs THEN it prints that account's number and exits 0
- GIVEN two messages of an account that is not approved WHEN the command runs THEN that account is listed once
- GIVEN 101 messages waiting, the newest of them the only one of its account WHEN the command runs THEN that account is not listed

### TGB-B37 Listing says when it may be cut short

WHEN `homespeaker telegram --list-accounts` gets 100 updates from Telegram, the most it reads, THE command SHALL print a line that says the list may miss accounts that wrote after them.

- GIVEN 100 messages waiting WHEN the command runs THEN it lists their accounts, prints that line and exits 0
- GIVEN 99 messages waiting WHEN the command runs THEN it prints no such line
- GIVEN 99 messages and one press of a button waiting WHEN the command runs THEN it prints that line

### TGB-B38 Listing takes no message away

WHEN `homespeaker telegram --list-accounts` runs THE command SHALL leave every message and every press of a button that waits at Telegram waiting there for the bot.

- GIVEN a text that the command has listed WHEN the bot starts THEN it is answered
- GIVEN 101 messages waiting WHEN the command has run THEN all 101 still wait at Telegram
- GIVEN a press of a button waiting WHEN the command has run THEN it still waits at Telegram

### TGB-B48 Listing stops no later press

WHEN `homespeaker telegram --list-accounts` runs THE command SHALL leave Telegram holding for the bot the presses of buttons that are made later while no bot runs.

- GIVEN a stopped bot on which the command has run WHEN a button is then pressed THEN Telegram holds that press for the bot

### TGB-B32 Listing needs no account and no Claude key

WHEN `homespeaker telegram --list-accounts` runs while `TELEGRAM_ACCOUNTS` or `ANTHROPIC_API_KEY` is not set THE command SHALL list the accounts as it does with both set.

- GIVEN the token set and neither accounts nor a Claude key WHEN the command runs THEN it lists the accounts and exits 0

### TGB-B36 Listing needs the token

WHEN `homespeaker telegram --list-accounts` runs while `TELEGRAM_BOT_TOKEN` is not set (CFG-B2) THE command SHALL exit with code 2 and print the name `TELEGRAM_BOT_TOKEN`.

- GIVEN no token WHEN the command runs THEN it exits 2 and makes no request

### TGB-B33 Listing says when nobody wrote

WHEN `homespeaker telegram --list-accounts` finds no message waiting at Telegram THE command SHALL print a line that says nobody wrote to the bot in the last day, and exit with code 0.

- GIVEN a bot that nobody has written to WHEN the command runs THEN it says so and exits 0
- GIVEN only a press of a button waiting WHEN the command runs THEN it says that nobody wrote and exits 0

### TGB-B34 Listing that cannot ask Telegram fails

WHEN `homespeaker telegram --list-accounts` cannot get the messages from Telegram, for another reason than a rejected token, THE command SHALL print a line that says Telegram cannot be asked, with the kind of the error, and exit with code 1.

- GIVEN a Telegram that cannot be reached WHEN the command runs THEN it prints such a line and exits 1
- GIVEN a token that Telegram refuses WHEN the command runs THEN it prints the line of TGB-B20 instead

### TGB-B35 The setup guide explains the bot

WHEN the setup guide is read THE repository SHALL give in it the steps to create the bot, to find, while the bot is not running, the numbers of the accounts to approve, and to start the bot.

- GIVEN `docs/setup-guide.md` WHEN its part on the Telegram bot is read THEN it says how to get a token from @BotFather, how to list the numbers with `--list-accounts` while the bot is not running, and how to set `TELEGRAM_ACCOUNTS` and start the bot

### TGB-B45 The setup guide says that the bot needs the brain

WHEN the setup guide is read THE repository SHALL say in it that the bot needs the brain to answer a question, with the steps that start both.

- GIVEN `docs/setup-guide.md` WHEN its part on the Telegram bot is read THEN it says that the smart agent, the brain, has to run for the bot to answer, and leads to the steps that start it

### TGB-B16 The bot's service gets only the keys it uses

WHEN the `telegram` service starts THE service SHALL give the bot exactly `TELEGRAM_BOT_TOKEN`, `ANTHROPIC_API_KEY` and `GITHUB_ISSUES_TOKEN`, as Compose secrets and none of them as an environment variable.

- GIVEN the Compose file WHEN every service is read THEN only `telegram` names `TELEGRAM_BOT_TOKEN`
- GIVEN the Compose file WHEN every service is read THEN only `telegram` names `GITHUB_ISSUES_TOKEN`
- GIVEN the Compose file WHEN the `telegram` service is read THEN it names no `SPEAKER_HOME_POSITION`, no `PHOENIX_API_KEY` and no `PHOENIX_URL`

### TGB-B44 The bot's service reaches the brain's socket

WHEN the `telegram` and `brain` services run on one host THE `telegram` service SHALL reach the socket of BASK-B1 through a folder of the host that both services mount.

- GIVEN both services running WHEN an approved account asks a question THEN the brain receives it
- GIVEN a `telegram` service that started before the `brain` service WHEN the brain is ready and a question is asked THEN the brain receives it

### TGB-B17 The bot's service is optional and bounded

WHEN the Compose file is read THE `telegram` service SHALL have a profile that no other service has, and a memory limit.

- GIVEN only the gateway's profile enabled WHEN the stack starts THEN no bot runs

### TGB-B40 A stop of the service leaves time for an answer

WHEN the Compose file is read THE `telegram` service SHALL have a stop grace period longer than the 75 seconds that the bot can wait for a reply: the 60 seconds it gives the brain (TGB-B24) and the client's margin (BASK-B23).

- GIVEN a question asked just before the service is stopped, whose run takes 90 seconds WHEN 60 seconds have passed THEN the bot has not been killed, and the chat gets the sentence that the answer will follow

## Acceptance criteria

- TGB-AC1 (TGB-B1): `homespeaker telegram` without the token, an account or the Claude key exits 2, names what is missing and makes no request
- TGB-AC2 (TGB-B2, TGB-B23): A text from an approved account in a private chat is asked of the brain once and the whole of the reply's text is sent to that chat
- TGB-AC3 (TGB-B3): A message from another account, or from an approved one in a group, causes no message, asks the brain nothing and calls no model
- TGB-AC4 (TGB-B4, TGB-B16, TGB-B17): The `telegram` service of `docker-compose.yml` publishes no port, has its own profile and a memory limit, names its three secrets as secrets and none in its environment, names no home position, no `PHOENIX_API_KEY` and no `PHOENIX_URL`, and no other service names the bot's token or the GitHub token
- TGB-AC5 (TGB-B5): With a brain that is not running, one that closes the connection during the wait and one whose run fails, the account gets the reply's sentence and nothing of a cause, and its next question is answered
- TGB-AC6 (TGB-B6): A command and a photo from an approved account each get their sentence, and neither asks the brain nor calls a model
- TGB-AC10 (TGB-B11): An alert whose sending fails is sent at the next check, once
- TGB-AC11 (TGB-B12): After an answered and a failed question and a press under the answer no log line at INFO or higher holds a word of the question or the answer, the account's number or the token
- TGB-AC14 (TGB-B15): `--list-accounts` prints the number of an account whose message waits, and nothing is sent
- TGB-AC17 (TGB-B11): A message of the outbox whose sending fails for the moment stays there and is sent at a later try
- TGB-AC18 (TGB-B19): While one account's question is being answered, another account gets its answer, and the brain's replies that the bot sends to one account keep the order of its questions
- TGB-AC19 (TGB-B20): With a token that Telegram rejects, `homespeaker telegram` exits 1 with and without `--list-accounts`, names `TELEGRAM_BOT_TOKEN` and writes the token nowhere
- TGB-AC20 (TGB-B21): Started while Telegram cannot be reached, the bot does not exit and answers a waiting text once Telegram answers
- TGB-AC21 (TGB-B22): A text that waits at Telegram when the bot starts is answered
- TGB-AC22 (TGB-B23): A message of the outbox longer than Telegram allows in one message arrives whole, in several
- TGB-AC23 (TGB-B24): The brain is given the text, the source `telegram`, a wait of 60 seconds and the account's conversation, the same for two texts of one chat and different for another chat
- TGB-AC24 (TGB-B25): Of a reply that holds a failure and model calls, the chat gets the text only
- TGB-AC25 (TGB-B26): Of the second question of a chat the brain is given that text and nothing of the first or of its answer
- TGB-AC26 (TGB-B27): While a question waits for its reply the chat gets the typing sign, and a command and a photo get none
- TGB-AC29 (TGB-B30): The text of a reply that Telegram did not take is not sent at a later time
- TGB-AC30 (TGB-B31): An edited message gets no reply and causes no model call
- TGB-AC31 (TGB-B12): A stranger's message or press, a dropped message of the outbox and one that cannot be sent leave no log line at INFO or higher with a word of the message or of the pressed answer, or with an account's number
- TGB-AC32 (TGB-B15): An account that wrote twice, approved or not, is listed once
- TGB-AC33 (TGB-B32): `--list-accounts` with the token set and neither accounts nor a Claude key lists the accounts and exits 0
- TGB-AC34 (TGB-B33): With no message waiting, `--list-accounts` says that nobody wrote and exits 0
- TGB-AC35 (TGB-B34): With a Telegram that cannot be reached, `--list-accounts` exits 1 and names the kind of error
- TGB-AC36 (TGB-B35): The setup guide shows how to create the bot, list the account numbers and start the bot
- TGB-AC37 (TGB-B36): `--list-accounts` without the token exits 2 and names `TELEGRAM_BOT_TOKEN`
- TGB-AC38 (TGB-B15): With 101 messages waiting, `--list-accounts` lists an account whose only message is the 100th oldest and not one whose only message is the newest
- TGB-AC39 (TGB-B37): `--list-accounts` says that accounts may be missing when 100 messages or presses of buttons wait, and not when 99 do
- TGB-AC40 (TGB-B38): After `--list-accounts` has run with 101 messages waiting, Telegram still holds all 101 for the bot
- TGB-AC41 (TGB-B39): With SIGTERM sent while a question is being answered, the chat gets the reply's text, that of a pending reply included, and the command then exits with code 0
- TGB-AC42 (TGB-B41): With SIGTERM sent while a question is being answered, the journal holds, when the command has exited, the entry that JRN-B3 gives that question
- TGB-AC43 (TGB-B40): The stop grace period of the `telegram` service is longer than the wait that the bot gives the brain and the client's margin together
- TGB-AC45 (TGB-B43): With cases kept, the only requests that the bot sends to the Claude API are the check of each answered question and the reading of each finished conversation, and with `SPEAKER_CASE_DAYS=0` it sends none
- TGB-AC46 (TGB-B44): The `telegram` and `brain` services of `docker-compose.yml` mount the same host folder at the place where the client looks for the brain's socket
- TGB-AC47 (TGB-B45): The setup guide says that the bot needs the smart agent to answer and leads to the steps that start both, and nowhere says that the bot does not ask it
- TGB-AC48 (TGB-B2, TGB-B18): A question that the brain does not answer within 60 seconds gets the pending reply's text in its chat, and its result arrives in that chat through the outbox, also when the bot was restarted in between
- TGB-AC49 (TGB-B46): The request that reaches Telegram for an answer, for a message of the outbox and for an alert holds the message's text as plain text, with its links and characters such as `*` unchanged
- TGB-AC50 (TGB-B47): The request that reaches Telegram for an answer, for each part of a long one, for the greeting, for the hint about messages that are not text, for a message of the outbox and for an alert to the owner asks for no link preview
- TGB-AC51 (TGB-B15, TGB-B33): With a press of a button and no message waiting, `--list-accounts` lists no account, says that nobody wrote and exits 0
- TGB-AC52 (TGB-B38, TGB-B48): After `--list-accounts` has run with the bot stopped, a press made before it and a press made after it still wait at Telegram for the bot
