# Outbox

## Purpose

The outbox is a folder in the data folder where programs of the home leave messages for the Telegram bot to send to an approved chat, or to the owner. A program leaves one with the Python function `homespeaker.outbox.send`. An approved account, the owner and the conversation of a chat are those of `telegram-bot.spec.md`.

## Depends on

- `telegram-bot.spec.md`: the bot that sends, trying again what could not be sent, sending a long message in several parts and keeping words and account numbers out of the log
- `settings.spec.md`: the data folder that `SPEAKER_DATA_DIR` names
- `marked-answers.spec.md`: the details of an answer
- Outside: Telegram's Bot API

## Does not own

- Trying again what could not be sent, and sending a long message in parts: `telegram-bot.spec.md`
- Keeping the words of messages and account numbers out of the log: `telegram-bot.spec.md`
- What the details of an answer hold: `marked-answers.spec.md`
- The buttons under an answer that arrives from the outbox: `answer-buttons.spec.md`

## Behaviours

### TGB-B18 A program of the home can write first

WHEN a program that shares the data folder leaves a message in the outbox THE bot SHALL send it to the approved chat whose conversation the message names, or to the owner when it names none.

- GIVEN a running bot WHEN a program leaves a message that names no conversation THEN it arrives at the owner without anybody having asked
- GIVEN the conversation of the second approved account WHEN a program leaves a message that names it THEN it arrives in that account's chat
- GIVEN a bot that is stopped WHEN it starts later THEN a message left meanwhile arrives

### OUT-B8 A message for a chat that is not approved is dropped

WHEN a message of the outbox names a conversation that is not that of an approved account THE bot SHALL delete it with a warning, without sending it.

- GIVEN a message for an account that is not approved WHEN the bot finds it THEN nothing is sent and the message is gone from the outbox

### OUT-B9 Messages of one chat are sent in the order they were left

WHEN several messages for one chat wait in the outbox THE bot SHALL send them in the order in which they were left.

- GIVEN two messages for one chat left while the bot is stopped WHEN it starts THEN the one left first arrives first

### OUT-B1 Leaving a message needs no running bot

WHEN a program calls the outbox's Python function with the settings, a text and, passed by name, an optional conversation and optional details of an answer (MARK-B6) THE function SHALL keep that message, with what it was given, in the outbox of the data folder (CFG-B2), whether or not a bot runs.

- GIVEN no running bot WHEN a program leaves a message THEN the call returns and the message waits in the outbox
- GIVEN a conversation passed by position and not by name WHEN the function is called THEN it raises an error and keeps nothing
- GIVEN details of an answer passed by name WHEN a program leaves a message THEN the waiting message holds them

### OUT-B2 A message without words is refused

WHEN a program gives the function a text that is empty or holds only white space THE function SHALL refuse it with an error.

- GIVEN a text of three spaces WHEN it is given to the function THEN the call raises and nothing waits in the outbox

### OUT-B3 A message that cannot be kept raises an error

WHEN the function cannot write a message into the data folder THE function SHALL raise an operating system error, which a caller can tell apart from the refusal of an empty text.

- GIVEN a data folder that takes no file WHEN a program leaves a message THEN the call raises an operating system error

### OUT-B14 A message that cannot be kept leaves no file

WHEN writing or renaming the file of a message fails THE function SHALL leave no file of that message in the outbox.

- GIVEN a disk that takes a new file and none of its words WHEN a program leaves a message THEN the call raises an operating system error and the outbox holds no file of it

### OUT-B4 Only its writer's user can read a waiting message

WHEN a program leaves a message in the outbox THE function SHALL make the file that holds it readable and writable by the user it runs as and by no other.

- GIVEN a message left in the outbox WHEN the permissions of its file are read THEN only its owner may read or write it

### OUT-B5 A damaged message is dropped

WHEN the bot reads a file of the outbox whose content is not a message THE bot SHALL delete that file with a warning.

- GIVEN a damaged file left before a waiting message WHEN the bot looks into the outbox THEN the file is gone, one warning is logged and the message arrives

### OUT-B10 A message that Telegram refuses for good is dropped

WHEN Telegram refuses a message of the outbox, or a part of it, for good, which it does with the error code 400 (bad request) or 403 (forbidden), THE bot SHALL delete the whole message from the outbox with one warning.

- GIVEN a message for a chat that has blocked the bot and, left after it, one for another chat WHEN the bot tries THEN the first is gone, one warning is logged and the second arrives
- GIVEN a text that Telegram does not accept, left before a second message for the same chat WHEN the bot tries THEN the first is gone and the second arrives
- GIVEN a message of two parts whose second part Telegram refuses for good WHEN the bot sends it THEN the first part stays in the chat, no more of it is sent and it is gone from the outbox

### OUT-B11 The warning for a refused message names the kind of refusal

WHEN the bot deletes a message that Telegram refused for good (OUT-B10) THE bot SHALL name in that warning the kind of the refusal, as the name of the type of Telegram's error.

- GIVEN a chat that has blocked the bot WHEN its message is dropped THEN the warning names `Forbidden` and holds no word of the message and no account number (TGB-B12)
- GIVEN a text that Telegram does not accept WHEN the message is dropped THEN the warning names `BadRequest`

### OUT-B12 A message that cannot be sent for the moment stays

WHEN a message of the outbox cannot be sent for the moment, which is any failure to send it except a refusal for good (OUT-B10), THE bot SHALL keep it in the outbox.

- GIVEN no connection to Telegram WHEN the bot tries a message THEN it stays and arrives once Telegram can be reached (TGB-B11)
- GIVEN a Telegram that answers with a rate limit or a server error WHEN the bot tries THEN the message stays
- GIVEN a token that Telegram has revoked since the bot started WHEN the bot tries THEN the message stays

### OUT-B6 A message that waits holds back the later ones of its chat

WHEN a message of the outbox cannot be sent for the moment (OUT-B12) THE bot SHALL send no message that was left after it for the same chat while that one waits.

- GIVEN two waiting messages for one chat of which the first cannot be sent for the moment WHEN Telegram takes it at a later try THEN both arrive, the first before the second
- GIVEN a message that names no conversation and cannot be sent for the moment, and a later one that names the owner's conversation WHEN the bot tries THEN neither arrives

### OUT-B13 A message that waits holds up no other chat

WHEN a message of the outbox cannot be sent for the moment (OUT-B12) THE bot SHALL send the messages for other chats without waiting for it.

- GIVEN a message for one chat that Telegram does not take for the moment and a later one for a second chat WHEN the bot tries THEN the second arrives and the first stays in the outbox
- GIVEN a message that waits for its next try WHEN a program leaves one for another chat THEN it arrives before that next try

### OUT-B7 A partly sent message is sent whole again

WHEN only the first parts of a long message of the outbox (TGB-B23) have been sent and Telegram has not refused it for good (OUT-B10) THE bot SHALL start over at its first part at the next try.

- GIVEN a message of two parts whose second part Telegram does not take for the moment WHEN the bot next tries THEN both parts are sent, the first a second time
- GIVEN a message of two parts of which one has been sent WHEN the bot is restarted THEN both parts are sent, the first a second time

### OUT-B15 A message without details has no buttons

WHEN the bot sends a message of the outbox that holds no details of an answer THE bot SHALL send its text without buttons.

- GIVEN a message left by a program that gives no details, whatever its version, WHEN the bot sends it THEN its text arrives without buttons

### OUT-B16 Details that cannot be read do not hold a message back

WHEN the bot reads a message of the outbox whose details of an answer it cannot read THE bot SHALL send its text without buttons.

- GIVEN a waiting message whose text and conversation can be read and whose details cannot WHEN the bot looks into the outbox THEN its text arrives, with no button
- GIVEN a waiting message whose details hold a part that the bot does not know, as from a newer brain, WHEN the bot looks into the outbox THEN its text arrives, with no button

### OUT-B17 A message is kept without details that do not fit

WHEN the data folder does not take a message with its details and does take it without them THE function SHALL keep the message without them.

- GIVEN a disk with room for a short file only WHEN a program leaves a message with long details THEN the call returns and the message waits without them

### OUT-B18 A message kept without its details is warned about

WHEN the function keeps a message without its details (OUT-B17) THE function SHALL log one warning of a single line that names the type of the error that kept the details out, and holds nothing else of that error and no word of the message.

- GIVEN a disk with room for a short file only WHEN a program leaves a message with long details THEN one warning names `OSError` and holds no word of the message and no path
- GIVEN a disk that takes no file WHEN a program leaves a message with details THEN the call raises and no such warning is logged

### OUT-B19 The setup guide says to update the two together

WHEN the owner reads the setup guide THE guide SHALL say to update the brain and the bot together.

- GIVEN a newer brain and an older bot WHEN the guide's part on updating is read THEN it says that answers from the outbox can arrive without buttons until both are updated (OUT-B16)

## Acceptance criteria

- TGB-AC16 (TGB-B18, OUT-B8, OUT-B9): A message left in the outbox arrives once, at the owner or in the approved chat it names, in the order left for that chat, and one for another account is not sent
- OUT-AC8 (OUT-B8): A message for the conversation of no approved account is deleted with a warning and sent to nobody
- OUT-AC9 (OUT-B9): Of two waiting messages for one chat the one left first arrives first
- OUT-AC1 (OUT-B1): A message left while no bot runs waits in the outbox, with the details of an answer where the call gave them, and a conversation passed by position is refused
- OUT-AC2 (OUT-B2): An empty text and one of white space only are refused and keep nothing
- OUT-AC3 (OUT-B3): With a data folder that takes no file, leaving a message raises an operating system error
- OUT-AC16 (OUT-B14): Where writing or renaming the file of a message fails, the call raises that error and the outbox holds no file of the message
- OUT-AC4 (OUT-B4): The file of a waiting message is readable and writable by its owner only
- OUT-AC5 (OUT-B5): A damaged file in the outbox is deleted with a warning and the messages behind it arrive
- OUT-AC6 (OUT-B6): While a message cannot be sent for the moment, none left after it for the same chat is sent
- OUT-AC7 (OUT-B7): After a failure for the moment at the second part of a long message, the next try sends the first part and the second
- OUT-AC10 (OUT-B10): A message that Telegram refuses with the code 400, and one that it refuses with the code 403, is deleted from the outbox with one warning
- OUT-AC11 (OUT-B10): After a refused message, a later one that Telegram takes arrives, for the same chat and for another
- OUT-AC12 (OUT-B10): A refusal of the second part of a long message deletes the message and no later part of it is sent
- OUT-AC13 (OUT-B11, TGB-B12): The warning for a message refused with the code 403 names `Forbidden`, the one for the code 400 names `BadRequest`, and neither holds a word of the message or an account number
- OUT-AC14 (OUT-B12): A message whose sending fails with no connection, a rate limit, a server error or a revoked token stays in the outbox
- OUT-AC15 (OUT-B13): While a message for one chat cannot be sent for the moment, a message for another chat arrives
- OUT-AC17 (OUT-B15): A message of the outbox without details of an answer arrives with its text and no button
- OUT-AC18 (OUT-B16): A waiting message whose details cannot be read arrives with its text and no button and is not dropped as damaged
- OUT-AC19 (OUT-B17): Where the data folder takes a message without its details and not with them, the call returns and the message waits without them
- OUT-AC20 (OUT-B18): A message kept without its details logs one warning that names the type of the error and holds no word of the message
- OUT-AC21 (OUT-B19): The setup guide says to update the brain and the bot together
