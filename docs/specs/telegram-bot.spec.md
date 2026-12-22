# Telegram bot

## Purpose

The Telegram bot, `homespeaker telegram`, carries text both ways between approved people and the home's agent, and tells the owner what needs attention. It runs as a service of the stack. An approved account is a Telegram account whose number is in `TELEGRAM_ACCOUNTS`, and the owner is the first of them. The journal is the record, shared by the bot, the voice gateway and the brain, of what each question used and whether it failed. The outbox is a folder in the data folder where programs of the home leave messages for the bot to send.

## Depends on

- `settings.spec.md`: the token, the approved accounts, the amounts, the time zone, the default models and the hiding of a secret's value
- `text-agent.spec.md`: the answer to a question and its trace
- `voice-gateway.spec.md`: whether the speaker is connected
- `voice-turn.spec.md`: the spoken turns that the journal holds
- Outside: Telegram's Bot API
- Outside: Docker with Compose v2

## Does not own

- How a question is answered and what a trace holds: `text-agent.spec.md`
- Which of the brain's model calls go into the journal, and when: `brain-records.spec.md`
- The list of the services the stack defines: `overview.spec.md`

## Behaviours

### TGB-B1 Starting needs the token, an account and the Claude key

WHEN `homespeaker telegram` starts with `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ACCOUNTS` or `ANTHROPIC_API_KEY` not set THE command SHALL exit with code 2 and print the name of each of them that is not set.

- GIVEN no `TELEGRAM_ACCOUNTS` WHEN `homespeaker telegram` runs THEN it exits 2, names `TELEGRAM_ACCOUNTS` and makes no request

### TGB-B2 An approved account gets the agent's answer

WHEN an approved account sends the bot a text in a private chat THE bot SHALL answer it there with the agent's answer.

- GIVEN an approved account WHEN it asks a question THEN the agent is asked that question once and its answer arrives in that chat
- GIVEN an answer longer than Telegram allows in one message WHEN it is sent THEN it arrives whole, in several messages

### TGB-B3 Nobody else gets anything

WHEN a message comes from an account that is not approved, or from a group, THE bot SHALL send nothing and ask the agent nothing.

- GIVEN an account that is not approved WHEN it writes to the bot THEN no message is sent and no model is called
- GIVEN a group with an approved account in it WHEN that account writes there THEN no message is sent and no model is called

### TGB-B4 The bot accepts no connection

WHEN the bot runs THE bot SHALL get its messages by asking Telegram for them, with no published port and no webhook.

- GIVEN the Compose file WHEN the `telegram` service is read THEN it publishes no port

### TGB-B5 A failed question is apologised for

WHEN the agent cannot answer a question because a model call failed THE bot SHALL say in the chat that it cannot answer at the moment.

- GIVEN a Claude API that cannot be reached WHEN an approved account asks a question THEN it gets the apology, which holds no cause

### TGB-B6 Other messages get a hint

WHEN an approved account sends a command, or a message that is not text, THE bot SHALL answer with a fixed sentence that says what it can do, without asking the agent.

- GIVEN an approved account WHEN it sends `/start` THEN it is greeted and no model is called
- GIVEN an approved account WHEN it sends a photo THEN it is told that the bot reads text only

### TGB-B7 The owner is told that the speaker is down

WHEN `SPEAKER_HOST` is set and the speaker has not been connected to a running gateway for 3 minutes THE bot SHALL tell the owner once.

- GIVEN a speaker that is away for 2 minutes WHEN it is back THEN nothing is sent
- GIVEN a speaker that stays away for an hour WHEN the bot is restarted in that hour THEN the owner has been told once
- GIVEN a gateway that does not run WHEN 3 minutes have passed THEN the owner is told

### TGB-B8 The owner is told that the speaker is back

WHEN the speaker is connected after the owner was told that it is down THE bot SHALL tell the owner once.

- GIVEN a speaker reported as down WHEN it is connected THEN the owner is told that it is back

### TGB-B9 The errors of a day are told the next morning

WHEN it is 9:00 or later in the time zone of `SPEAKER_TIMEZONE` and the journal holds questions of the day before that failed THE bot SHALL send the owner, once that day, how many failed and how often each stage failed for each cause.

- GIVEN 3 failed questions out of 20 yesterday WHEN it is 9:00 THEN one message says 3 of 20 and names the stages and causes
- GIVEN no failed question yesterday WHEN it is 9:00 THEN nothing is sent

### TGB-B10 The owner is told that the cost passed an amount

WHEN the cost of the journal's model calls (TGB-B20) in the current calendar month reaches an amount of `SPEAKER_SPEND_ALERTS` THE bot SHALL tell the owner once in that month.

- GIVEN the amounts 5 and 10 WHEN the cost goes from 4 to 5 dollars and then to 6 THEN one message is sent
- GIVEN the amounts 5 and 10 WHEN the cost goes from 4 to 11 dollars between two checks THEN one message is sent, about 10
- GIVEN an amount told last month WHEN the cost reaches it in the new month THEN it is told for the new month

### TGB-B11 What could not be sent is tried again

WHEN an alert or a message of the outbox cannot be sent THE bot SHALL try again at most one minute later.

- GIVEN a Telegram that cannot be reached for ten minutes WHEN it can be reached THEN an alert that was due in that time arrives once

### TGB-B12 The journal and the log hold no words

WHEN the bot, the gateway or the brain handles a question THE program SHALL keep the question, the answer, the account and the text of an error out of the journal and out of every log line above DEBUG.

- GIVEN a question that fails WHEN the journal is read THEN its entry holds a time, `speaker`, `Telegram` or `terminal`, each model call's counts (TGB-B21), the stage and the kind of failure
- GIVEN `SPEAKER_LOG_LEVEL=INFO` WHEN the brain answers a message THEN no line, a library's included, holds a word of the message or of the answer

### TGB-B13 The journal never harms a question

WHEN the journal cannot be written THE program SHALL log one warning about it and handle questions as it otherwise does.

- GIVEN a data folder that takes no file WHEN two questions are asked THEN both are answered and one warning is logged

### TGB-B14 The journal is bounded

WHEN a new month's first question is added THE program SHALL keep the journal of at most 3 months.

- GIVEN the journal of the 3 months before WHEN the first question of a month is added THEN the oldest month is gone

### TGB-B18 A program of the home can write first

WHEN a program that shares the data folder leaves a message in the outbox THE bot SHALL send it to the chat whose conversation the message names, or to the owner when it names none.

- GIVEN a running bot WHEN a program leaves a message THEN it arrives without anybody having asked
- GIVEN a bot that is stopped WHEN it starts later THEN the messages left meanwhile arrive in the order they were left
- GIVEN a message for an account that is not approved WHEN the bot finds it THEN it is dropped and nothing is sent

### TGB-B19 A long answer holds up only its own chat

WHEN an approved account asks a question while another account's question is being answered THE bot SHALL have it answered without waiting for the other.

- GIVEN one account waiting for an answer WHEN a second account asks THEN the second gets its answer first if it is ready first
- GIVEN two questions of one account WHEN they are answered THEN the answers arrive in the order of the questions

### TGB-B15 The bot lists who wrote to it

WHEN `homespeaker telegram --list-accounts` runs THE command SHALL print the number and first name of each account that wrote to the bot in the last day and whose message no running bot has fetched.

- GIVEN one account that has just written to a new bot WHEN the command runs THEN it prints that account's number and exits 0

### TGB-B16 The bot's service gets only the keys it uses

WHEN the `telegram` service starts THE service SHALL give the bot exactly `TELEGRAM_BOT_TOKEN`, `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY`, as Compose secrets and none of them as an environment variable.

- GIVEN the Compose file WHEN every service is read THEN only `telegram` names `TELEGRAM_BOT_TOKEN`

### TGB-B17 The bot's service is optional and bounded

WHEN the Compose file is read THE `telegram` service SHALL have a profile that no other service has, and a memory limit.

- GIVEN only the gateway's profile enabled WHEN the stack starts THEN no bot runs

### TGB-B20 The cost counts everything that is billed

WHEN the cost of the journal's model calls is added up THE sum SHALL count the input outside the prompt cache, the output, the cache reads and the cache writes of each lifetime at the model's own prices, and each web search at the price of a search.

- GIVEN prices of 2 dollars per million input tokens and 0.10 per million read from the cache WHEN a call has 1,000,000 input tokens, 600,000 of them read from the cache, THEN its input costs 0.86 dollars
- GIVEN a price of 10 dollars per 1,000 searches WHEN a call ran 2 searches THEN they add 0.02 dollars

### TGB-B21 The journal holds what a call is billed for

WHEN a program records a model call in the journal THE journal SHALL hold its model and every number it is billed for: input tokens, cached ones included, output tokens, cache reads, cache writes by lifetime and web searches.

- GIVEN a call that wrote to the cache for 5 minutes and for 1 hour WHEN it is read from the journal THEN the two numbers are held apart

### TGB-B22 The default models have held prices

WHEN the prices that the repository holds are read THE repository SHALL hold a price for each model that is a default of the settings (CFG-B2).

- GIVEN the defaults of `SPEAKER_LLM_MODEL` and `SPEAKER_BRAIN_MODEL` WHEN the cost of a call of either is added up THEN it is above zero

### TGB-B23 A model without a price counts as nothing

WHEN the cost is added up over a call whose model has no held price THE sum SHALL count the call's tokens as nothing.

- GIVEN a month of calls of a model with no held price WHEN the cost is added up THEN their tokens add nothing to it

### TGB-B24 The bot warns of a model without a price

WHEN the bot starts with a `SPEAKER_LLM_MODEL` that has no held price THE bot SHALL log a warning that names the model.

- GIVEN `SPEAKER_LLM_MODEL` naming a model with no held price WHEN the bot starts THEN a warning names it
- GIVEN the default model WHEN the bot starts THEN no such warning is logged

## Acceptance criteria

- TGB-AC1 (TGB-B1): `homespeaker telegram` without the token, an account or the Claude key exits 2, names what is missing and makes no request
- TGB-AC2 (TGB-B2): A text from an approved account in a private chat is asked of the agent once and the whole answer is sent to that chat
- TGB-AC3 (TGB-B3): A message from another account, or from an approved one in a group, causes no message and no model call
- TGB-AC4 (TGB-B4, TGB-B16, TGB-B17): The `telegram` service of `docker-compose.yml` publishes no port, has its own profile and a memory limit, names its four keys as secrets and no key in its environment, and no other service names the token
- TGB-AC5 (TGB-B5): With a model call that fails, the account gets the apology and nothing of the cause
- TGB-AC6 (TGB-B6): A command and a photo from an approved account each get their sentence and call no model
- TGB-AC7 (TGB-B7, TGB-B8): An outage of 3 minutes or more gives one message, also across a restart, and one when it ends, and a shorter one gives none
- TGB-AC8 (TGB-B9): After 9:00 one message counts yesterday's failed questions by stage and cause, and a day without any gives none
- TGB-AC9 (TGB-B10): Each amount is told at most once a month, and only the highest of several passed at once
- TGB-AC10 (TGB-B11): An alert whose sending fails is sent at the next check, once
- TGB-AC11 (TGB-B12): After an answered and a failed question, to the bot, the gateway or the brain, neither the journal nor a log line at INFO or higher holds a word of the question or the answer, the account's number or the token
- TGB-AC12 (TGB-B13): With a journal that cannot be written, questions are answered and one warning is logged
- TGB-AC13 (TGB-B14): The first entry of a new month leaves the files of 3 months
- TGB-AC14 (TGB-B15): `--list-accounts` prints the number of an account whose message waits, and nothing is sent
- TGB-AC15 (TGB-B9, TGB-B10): A spoken turn, answered or failed, adds one entry to the journal
- TGB-AC16 (TGB-B18): A message left in the outbox arrives once, at the owner or in the approved chat it names, in the order left, and one for another account is not sent
- TGB-AC17 (TGB-B11): A message of the outbox whose sending fails stays there and is sent at a later try
- TGB-AC18 (TGB-B19): While one account's question is being answered, another account gets its answer, and one account's answers keep their order
- TGB-AC19 (TGB-B20): The sum over calls with cached input, cache writes of both lifetimes and web searches counts each of them once, at its own price
- TGB-AC20 (TGB-B21): A recorded call is read back from the journal with its input, output, cache read, cache write and search numbers
- TGB-AC21 (TGB-B22): Both default models of the settings have a held price
- TGB-AC22 (TGB-B23): Calls of a model without a held price add no token cost to the sum
- TGB-AC23 (TGB-B24): The bot started with a `SPEAKER_LLM_MODEL` that has no held price logs a warning naming it
- TGB-AC24 (TGB-B10, TGB-B20): An amount passed only through cache reads, cache writes and web searches is told to the owner
