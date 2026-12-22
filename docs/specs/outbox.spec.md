# Outbox

## Purpose

The outbox is a folder in the data folder where programs of the home leave messages for the Telegram bot to send to an approved chat, or to the owner. A program leaves one with the Python function `homespeaker.outbox.send`. An approved account, the owner and the conversation of a chat are those of `telegram-bot.spec.md`.

## Depends on

- `telegram-bot.spec.md`: the bot that sends, trying again what could not be sent and sending a long message in several parts
- `settings.spec.md`: the data folder that `SPEAKER_DATA_DIR` names
- Outside: Telegram's Bot API

## Does not own

- Trying again what could not be sent, and sending a long message in parts: `telegram-bot.spec.md`

## Behaviours

### TGB-B18 A program of the home can write first

WHEN a program that shares the data folder leaves a message in the outbox THE bot SHALL send it to the approved chat whose conversation the message names, or to the owner when it names none.

- GIVEN a running bot WHEN a program leaves a message that names no conversation THEN it arrives at the owner without anybody having asked
- GIVEN the conversation of the second approved account WHEN a program leaves a message that names it THEN it arrives in that account's chat
- GIVEN a bot that is stopped WHEN it starts later THEN a message left meanwhile arrives

### OUT-B8 A message for a chat that is not approved is dropped

WHEN a message of the outbox names a conversation that is not that of an approved account THE bot SHALL delete it with a warning, without sending it.

- GIVEN a message for an account that is not approved WHEN the bot finds it THEN nothing is sent and the message is gone from the outbox

### OUT-B9 Messages are sent in the order they were left

WHEN several messages wait in the outbox THE bot SHALL send them in the order in which they were left.

- GIVEN two messages left while the bot is stopped WHEN it starts THEN the one left first arrives first

### OUT-B1 Leaving a message needs no running bot

WHEN a program calls the outbox's Python function with the settings, a text and, passed by name, an optional conversation THE function SHALL keep that message in the outbox of the data folder (CFG-B2), whether or not a bot runs.

- GIVEN no running bot WHEN a program leaves a message THEN the call returns and the message waits in the outbox
- GIVEN a conversation passed by position and not by name WHEN the function is called THEN it raises an error and keeps nothing

### OUT-B2 A message without words is refused

WHEN a program gives the function a text that is empty or holds only white space THE function SHALL refuse it with an error.

- GIVEN a text of three spaces WHEN it is given to the function THEN the call raises and nothing waits in the outbox

### OUT-B3 A message that cannot be kept raises an error

WHEN the function cannot write a message into the data folder THE function SHALL raise an operating system error, which a caller can tell apart from the refusal of an empty text.

- GIVEN a data folder that takes no file WHEN a program leaves a message THEN the call raises an operating system error

### OUT-B4 Only its writer's user can read a waiting message

WHEN a program leaves a message in the outbox THE function SHALL make the file that holds it readable and writable by the user it runs as and by no other.

- GIVEN a message left in the outbox WHEN the permissions of its file are read THEN only its owner may read or write it

### OUT-B5 A damaged message is dropped

WHEN the bot reads a file of the outbox whose content is not a message THE bot SHALL delete that file with a warning.

- GIVEN a damaged file left before a waiting message WHEN the bot looks into the outbox THEN the file is gone, one warning is logged and the message arrives

### OUT-B6 A message that cannot be sent holds back the later ones

WHEN a message of the outbox cannot be sent THE bot SHALL send no message that was left after it until that one is sent.

- GIVEN two waiting messages and a chat that has blocked the bot for the first WHEN the bot tries THEN neither arrives and both stay in the outbox
- GIVEN the same two messages WHEN Telegram takes the first at a later try THEN both arrive, the first before the second

### OUT-B7 A partly sent message is sent whole again

WHEN only the first parts of a long message of the outbox (TGB-B23) could be sent THE bot SHALL start over at its first part at the next try.

- GIVEN a message of two parts whose second part Telegram does not take WHEN the bot next tries THEN both parts are sent, the first a second time

## Acceptance criteria

- TGB-AC16 (TGB-B18, OUT-B8, OUT-B9): A message left in the outbox arrives once, at the owner or in the approved chat it names, in the order left, and one for another account is not sent
- OUT-AC8 (OUT-B8): A message for the conversation of no approved account is deleted with a warning and sent to nobody
- OUT-AC9 (OUT-B9): Of two waiting messages the one left first arrives first
- OUT-AC1 (OUT-B1): A message left while no bot runs waits in the outbox, and a conversation passed by position is refused
- OUT-AC2 (OUT-B2): An empty text and one of white space only are refused and keep nothing
- OUT-AC3 (OUT-B3): With a data folder that takes no file, leaving a message raises an operating system error
- OUT-AC4 (OUT-B4): The file of a waiting message is readable and writable by its owner only
- OUT-AC5 (OUT-B5): A damaged file in the outbox is deleted with a warning and the messages behind it arrive
- OUT-AC6 (OUT-B6): While a message cannot be sent, none left after it is sent
- OUT-AC7 (OUT-B7): After a failure at the second part of a long message, the next try sends the first part and the second
