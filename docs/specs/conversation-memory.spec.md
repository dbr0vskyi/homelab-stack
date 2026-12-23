# Conversation memory

## Purpose

The conversation memory keeps the latest questions of a conversation with their answers, so that a program can give them with the next question. An exchange is one question and the answer that was given to it, both text. A conversation is one series of exchanges that a program keeps together: the program adds each one as it happens and reads them when it needs them. The quiet time of a conversation, which the program sets when it makes the conversation, is how long it may go without a new exchange before it is forgotten.

## Depends on

- Outside: a clock, which measures the quiet time

## Does not own

- Which spoken turns of the home speaker are added to its conversation, and that conversation's quiet time: `voice-turn.spec.md`
- How earlier exchanges are sent to the model: `text-agent.spec.md`
- What the model is told about earlier exchanges: `text-agent-instructions.spec.md`

## Behaviours

### CONV-B1 An exchange holds a question and its answer

WHEN a program makes an exchange from a question and an answer THE conversation memory SHALL give each of the two texts back under its name, `question` or `answer`.

- GIVEN an exchange made from the question `Is it raining?` and the answer `No, it is dry.` WHEN the program reads its `question` and its `answer` THEN it gets those two texts

### CONV-B2 A conversation gives its 4 latest exchanges

WHEN a program reads a conversation THE conversation memory SHALL give the 4 latest exchanges that it holds, or every one when it holds 4 or fewer, the oldest of them first.

- GIVEN a new conversation WHEN it is read THEN it gives no exchange
- GIVEN 4 exchanges added just now WHEN the conversation is read THEN it gives all four in the order they were added
- GIVEN 5 exchanges added just now WHEN the conversation is read THEN it gives the second to the fifth, the oldest first

### CONV-B3 A quiet time empties a conversation

WHEN more than the quiet time of a conversation has passed since an exchange was last added to it THE conversation memory SHALL forget every exchange of that conversation.

- GIVEN a quiet time of 300 seconds and exchanges added at second 0 and second 200 WHEN the conversation is read at second 500 THEN it gives both
- GIVEN the same conversation WHEN it is read at second 501 THEN it gives none
- GIVEN the same conversation WHEN an exchange is added at second 501 THEN it gives that exchange only

### CONV-B4 A conversation can be emptied

WHEN a program empties a conversation THE conversation memory SHALL forget every exchange of it, whatever its quiet time.

- GIVEN a conversation that holds two exchanges added just now WHEN it is emptied THEN it gives none
- GIVEN an emptied conversation WHEN an exchange is added THEN it gives that exchange only

### CONV-B5 Conversations share nothing

WHEN a program adds an exchange to a conversation, or empties it, THE conversation memory SHALL leave the exchanges of every other conversation as they were.

- GIVEN two conversations WHEN an exchange is added to the first THEN the second gives none
- GIVEN two conversations that each hold an exchange WHEN the first is emptied THEN the second still gives its exchange

### CONV-B6 Exchanges stay in the program's memory

WHEN a program adds or reads exchanges of a conversation THE conversation memory SHALL write no file that holds them and no log line above DEBUG level that quotes them.

- GIVEN a log level of INFO WHEN exchanges are added and read THEN no log line quotes a question or an answer of them
- GIVEN a program that has added an exchange WHEN it is stopped and restarted THEN no file holds the exchange and a conversation that it makes gives none

### CONV-B7 Printing shows no words

WHEN a program prints an exchange or a conversation THE conversation memory SHALL give a text that shows no question and no answer, in whole or in part.

- GIVEN an exchange with the question `Is it raining?` WHEN it is printed THEN the printed text holds neither that question nor its answer
- GIVEN a conversation that holds that exchange WHEN the conversation is printed THEN the printed text holds neither

## Acceptance criteria

- CONV-AC1 (CONV-B1): An exchange gives the question and the answer it was made from under the names `question` and `answer`
- CONV-AC2 (CONV-B2): A new conversation gives no exchange, and one to which five were added gives the last four, the oldest first
- CONV-AC3 (CONV-B3): A conversation gives its exchanges until more than its quiet time has passed since the last one was added, and after that none of them, also once another has been added
- CONV-AC4 (CONV-B4): A conversation gives no exchange as soon as it is emptied, whatever its quiet time, and gives those added afterwards
- CONV-AC5 (CONV-B5): Adding to one of two conversations, and emptying one, changes nothing that the other gives
- CONV-AC6 (CONV-B6): Adding and reading exchanges writes no file, and with a log level of INFO or higher no log line quotes them
- CONV-AC7 (CONV-B7): The printed form of an exchange and of a conversation holds none of the text of a question or an answer
