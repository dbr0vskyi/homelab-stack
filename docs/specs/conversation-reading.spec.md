# Conversation reading

## Purpose

The conversation reading reads each finished conversation of the home once, for signs that an answer in it was good or bad, such as a correction, a question asked once more or thanks. It judges how the person took an answer, not whether the answer was right. A conversation is a series of exchanges (CONV-B1) that the gateway holds for the speaker, or the bot for one chat, until it ends. At the speaker it can also hold a remark: words of ending that hold thanks (READ-B32), which have no answer. A conversation is held only to be read, not to come with a question, and is apart from the memory that a question's earlier exchanges come from (`conversation-memory.spec.md`, `brain.spec.md`). It ends as READ-B5 and READ-B6 say, not when that memory forgets. Here an answer is a reply that is neither a pending reply nor one that names a failure. A finding is what a reading says about one answer: `good` or `bad`, the kind of sign, the reasons of a bad one and the exchange or remark that holds the sign.

## Depends on

- `conversation-memory.spec.md`: what an exchange is
- `voice-turn.spec.md`: which turns at the speaker are remembered
- `follow-up-turn.spec.md`: the words of ending
- `voice-hand-over.spec.md`: a pending reply at the speaker
- `telegram-bot.spec.md`: an approved account, the reply to its text and the apology for a failed question
- `brain-client.spec.md`: the late result of a question
- `outbox.spec.md`: the details that the message of a late answer holds
- `marked-answers.spec.md`: the reasons of a bad answer
- `prompts.spec.md`: a prompt that cannot be read
- `settings.spec.md`: `SPEAKER_LLM_MODEL` and `SPEAKER_CASE_DAYS`
- `feedback-recording.spec.md`: the record of a finding on its answer's trace
- Outside: the Claude API, which answers the readings
- Outside: the system clock
- Outside: Telegram's Bot API, which takes the answers of a chat

## Does not own

- What becomes of a finding, and the command `homespeaker findings`: `answer-findings.spec.md`
- The earlier exchanges that a question comes with: `voice-turn.spec.md`
- Whether a question was answered: `case-check.spec.md`
- The journal entry of a reading: `question-journal.spec.md`
- The measurement of the reading on made-up conversations: `conversation-reading-evaluation.spec.md`
- The name and the model setting of the reading's prompt: `prompts.spec.md`
- What of a finding is recorded on the trace of its answer: `feedback-recording.spec.md`

## Behaviours

### READ-B1 A turn at the speaker joins its conversation

WHEN the gateway remembers a turn for the speaker (TURN-B31, TURN-B32) whose answer is not a pending reply (HAND-B14) THE gateway SHALL add its transcript and answer, as one exchange (CONV-B1), to the conversation it holds for the speaker.

- GIVEN a question whose answer was spoken to its end WHEN the turn ends THEN the speaker's conversation holds its transcript and answer
- GIVEN a handed-over question whose reply is pending, or a turn whose model call failed WHEN the turn ends THEN nothing of it joins the conversation
- GIVEN a follow-up turn whose words are `Never mind.` (FUP-B7) WHEN it ends THEN nothing of it joins the conversation

### READ-B2 An answered text joins its chat's conversation

WHEN Telegram has taken the whole of the brain's answer to a text of an approved account (TGB-B2), a late one with its details (READ-B30) included (BASK-B4), THE bot SHALL add the text and that answer, as one exchange, to the conversation it holds for that chat.

- GIVEN a question whose answer arrived after the sentence that it would follow WHEN the chat's conversation is read THEN it holds the question and that answer
- GIVEN a question that the bot apologised for (TGB-B5) WHEN the chat's conversation is read THEN it holds nothing of it

### READ-B30 A late answer without its details joins no conversation

WHEN the bot sends a chat a late answer whose message holds no details that can be read (OUT-B16, OUT-B17) THE bot SHALL add nothing of it to a conversation.

- GIVEN a chat's conversation with two exchanges and a third text whose late answer arrives without details WHEN the conversation is read THEN it holds the two exchanges only

### READ-B31 A late answer without its details restarts no quiet time

WHEN the bot sends a chat a late answer whose message holds no details that can be read (OUT-B16, OUT-B17) THE bot SHALL not start the quiet time of that chat's conversation (READ-B6) anew.

- GIVEN a last exchange that joined at 9:00, a text sent at 9:29 and its late answer sent without details at 9:31 WHEN it is 9:59 THEN the conversation has ended, which at 9:58 it had not

### READ-B3 What the bot sends on its own is part of no conversation

WHEN the bot sends a chat a background task's answer, a reminder, an alert or the late answer to a spoken question THE bot SHALL add nothing of it to a conversation.

- GIVEN a chat whose conversation holds one question WHEN a reminder is sent to it THEN the conversation still holds one
- GIVEN a spoken question whose reply was pending WHEN its answer arrives in the owner's chat THEN it joins neither the speaker's conversation nor the chat's

### READ-B4 An answer cut short by a wake word is held as interrupted

WHEN a wake word ends a turn after part of its finished answer has been sent to the speaker (TURN-B32) THE gateway SHALL hold that turn's exchange as one whose answer the person interrupted.

- GIVEN an answer of two sentences of which the first is playing WHEN the wake word is heard THEN the exchange holds both sentences and is interrupted
- GIVEN an answer that was sent to its end WHEN the next question is asked THEN its exchange is not interrupted

### READ-B32 Words of ending that hold thanks join as a remark

WHEN a follow-up turn ends on words of ending (FUP-B7) that hold `thanks` or `thank you`, `no thanks` not counting as thanks, and the turn before it added an exchange to the speaker's conversation THE gateway SHALL add those words to that conversation as the person's last remark, with no answer.

- GIVEN a question answered to its end and a follow-up turn whose words are `Okay, thanks, that's all.` WHEN the turn ends THEN the speaker's conversation holds the exchange and, after it, the remark
- GIVEN the same question and a follow-up turn whose words are `No thanks.` or `Stop.` WHEN the turn ends THEN nothing of it joins the conversation
- GIVEN a question whose reply is pending (HAND-B14) and a follow-up turn whose words are `Thank you.` WHEN the turn ends THEN nothing of it joins the conversation

### READ-B5 The speaker's conversation ends after 5 quiet minutes

WHEN 5 minutes have passed since an exchange last joined the speaker's conversation and since a turn at the speaker last started, whether or not that turn adds an exchange, THE gateway SHALL end that conversation.

- GIVEN a last exchange that joined at 9:00 and no later turn WHEN it is 9:05 THEN the conversation has ended, which at 9:04 it had not
- GIVEN that conversation and a turn begun at 9:04 whose answer is sent to its end at 9:06 WHEN the turn ends THEN its exchange joins the conversation
- GIVEN that conversation and a turn begun at 9:04 that is not remembered WHEN it is 9:09 THEN the conversation has ended, which at 9:08 it had not

### READ-B6 A chat's conversation ends after 30 quiet minutes

WHEN 30 minutes have passed since an exchange last joined a chat's conversation and since an approved account last sent that chat a message, a command or a photo included, THE bot SHALL end that conversation.

- GIVEN a last exchange that joined at 9:00 and no later message WHEN it is 9:30 THEN the conversation has ended, which at 9:29 it had not
- GIVEN that conversation and a text sent at 9:29 whose answer arrives at 9:31 WHEN it arrives THEN its exchange joins the conversation
- GIVEN that conversation and a text sent at 9:29 that fails WHEN it is 9:59 THEN the conversation has ended, which at 9:58 it had not

### READ-B7 A later exchange begins a new conversation

WHEN an exchange comes after the conversation of the speaker, or of its chat, has ended THE program SHALL begin a new conversation with it.

- GIVEN a chat's conversation that ended at 9:30 WHEN a question is answered at 9:40 THEN that exchange is the first of a new conversation

### READ-B8 A conversation of one question and no remark is not read

WHEN a conversation that holds fewer than two exchanges and no remark ends THE program SHALL not read it.

- GIVEN a conversation of one question and no remark WHEN it ends THEN no model is asked about it
- GIVEN a conversation of two questions WHEN it ends THEN it is read
- GIVEN a conversation of one question and a remark WHEN it ends THEN it is read

### READ-B9 A conversation is read with one model call

WHEN a conversation that holds two or more exchanges, or an exchange and a remark, ends THE program SHALL read it with exactly one model call, which names the model of `SPEAKER_LLM_MODEL` (CFG-B2).

- GIVEN a conversation of three exchanges WHEN it ends THEN the model is asked once about it
- GIVEN a reading whose model call failed WHEN time passes THEN that conversation is not read a second time

### READ-B10 The model gets the exchanges and remarks in order

WHEN the program reads a conversation THE program SHALL give the model its exchanges and remarks in the order they were asked or said, numbered from 1, each exchange with its question, its answer, whether the question was spoken or written and whether the person interrupted the answer, and each remark with its words and marked as one without an answer.

- GIVEN a speaker's conversation whose second answer was interrupted WHEN it is read THEN the call holds both exchanges as spoken and the second as interrupted
- GIVEN a chat where a slow question's answer arrives after the answer to the next question WHEN it is read THEN the slow question comes first and each exchange is given as written and none as interrupted
- GIVEN a speaker's conversation of one exchange and a remark WHEN it is read THEN the call holds the exchange and then the remark, marked as one without an answer

### READ-B11 A long conversation is read from its latest 20 exchanges and remarks

WHEN a conversation that is read holds more than 20 exchanges and remarks together THE program SHALL give the model the latest 20 of them only.

- GIVEN a conversation of 21 exchanges WHEN it is read THEN the call holds the second to the last, numbered from 1 to 20
- GIVEN a conversation of 20 exchanges WHEN it is read THEN the call holds all of them
- GIVEN a conversation of 20 exchanges and a remark WHEN it is read THEN the call holds the second exchange to the remark, numbered from 1 to 20

### READ-B12 The model is asked for findings and one sentence

WHEN the program reads a conversation THE program SHALL ask the model, for each answer that got a sign, for its exchange's number, `good` or `bad`, the kind of sign from `corrected`, `asked_again`, `interrupted`, `praised`, `complained` and `thanked`, the reasons of a bad one from those of MARK-B15 and the number of the exchange or remark that holds the sign, and for one sentence on how the conversation went.

- GIVEN a conversation of two exchanges WHEN it is read THEN the call asks for these parts of each finding and for the sentence

### READ-B13 The model judges how the person reacted

WHEN the program reads a conversation THE program SHALL tell the model to judge an answer by how the person reacted to it, not by whether the answer was right.

- GIVEN a conversation to be read WHEN the model is called THEN its instructions ask for how the person reacted and not for whether an answer was right

### READ-B14 Silence and a new topic are no sign

WHEN the program reads a conversation THE program SHALL tell the model that silence and a change of topic are no sign.

- GIVEN a conversation to be read WHEN the model is called THEN its instructions say that neither silence nor a change of topic is a sign

### READ-B33 The model is told that a remark has no answer

WHEN the program reads a conversation THE program SHALL tell the model that a remark has no answer, that it can be the sign for the answer before it and that it never gets a finding itself.

- GIVEN a conversation to be read WHEN the model is called THEN its instructions say that a remark has no answer, can be the sign for the answer before it and gets no finding of its own

### READ-B35 The model is told when a cut-off answer is bad

WHEN the program reads a conversation THE program SHALL tell the model that an answer cut off while it played is `bad` when the person next asks for the same thing again, for less of it or for something it did not give, and that it is no sign when nothing follows or when the person had heard enough.

- GIVEN a conversation to be read WHEN the model is called THEN its instructions say that a cut-off answer is `bad` when the same question, a request for less of it or a request for what it did not give comes next
- GIVEN a conversation to be read WHEN the model is called THEN its instructions say that a cut-off answer is no sign when nothing follows it or when the person had heard enough

### READ-B15 A finding with a word on no list is dropped

WHEN a finding names a verdict other than `good` and `bad`, a kind of sign that is not on the list of READ-B12 or a reason that is not among those of MARK-B15 THE program SHALL drop that finding.

- GIVEN a result with a finding of the kind `annoyed` and one of the kind `thanked` WHEN it is taken THEN only the second is kept
- GIVEN a `bad` finding of the kind `thanked` with no reason WHEN it is taken THEN it is kept

### READ-B16 A finding about an exchange that was not given is dropped

WHEN a finding names as its answer or as its sign an exchange that the model was not given THE program SHALL drop that finding.

- GIVEN a conversation of 3 exchanges WHEN a finding names exchange 4 as its sign THEN it is dropped
- GIVEN that conversation WHEN a finding names exchange 0 as its answer THEN it is dropped

### READ-B17 A sign comes after the answer it judges

WHEN a finding of a kind other than `interrupted` names as its sign an exchange or a remark that does not come after the exchange of its answer THE program SHALL drop that finding.

- GIVEN a finding of the kind `corrected` with its answer and its sign in exchange 2 WHEN it is taken THEN it is dropped
- GIVEN one with its answer in exchange 2 and its sign in exchange 3 WHEN it is taken THEN it is kept
- GIVEN a remark numbered 2 and a finding of the kind `thanked` with its answer in exchange 3 and its sign in that remark WHEN it is taken THEN it is dropped

### READ-B18 An interruption is the answer's own

WHEN a finding of the kind `interrupted` names as its sign another exchange than its answer's, or an answer that was not interrupted, THE program SHALL drop that finding.

- GIVEN an interrupted answer in exchange 2 WHEN a finding of the kind `interrupted` names 2 as its answer and its sign THEN it is kept
- GIVEN an answer in exchange 2 that was not interrupted WHEN such a finding names it THEN it is dropped

### READ-B34 A finding about a remark is dropped

WHEN a finding names a remark as its answer THE program SHALL drop that finding.

- GIVEN a conversation of one exchange and a remark WHEN a finding names the remark as its answer THEN it is dropped
- GIVEN that conversation WHEN a finding of the kind `thanked` names the exchange as its answer and the remark as its sign THEN it is kept

### READ-B19 A good finding holds no reason

WHEN a finding says `good` and names reasons from the list THE program SHALL keep that finding without the reasons.

- GIVEN a `good` finding that names `too_long` WHEN it is kept THEN it holds no reason

### READ-B20 An answer gets one finding at most

WHEN several findings that are not dropped are about one answer THE program SHALL keep only one of them, whose sign comes latest among theirs.

- GIVEN two findings about the answer of exchange 1, with their signs in exchanges 2 and 3, WHEN they are taken THEN only the one with its sign in exchange 3 is kept

### READ-B21 A reading holds up no answer

WHEN a reading is under way THE program SHALL take and answer turns and texts without waiting for it to end.

- GIVEN a reading whose model call has not returned WHEN a question is asked at the speaker or in a chat THEN it is answered without waiting for the call

### READ-B22 A stop does not wait for a reading

WHEN the gateway or the bot is told to stop while a reading is under way THE program SHALL end without waiting for the reading.

- GIVEN a reading whose model call has not returned WHEN the program gets SIGTERM THEN it ends without waiting for the call and keeps nothing of that reading

### READ-B23 A failed reading keeps nothing

WHEN the model call of a reading fails, brings no reply within its time limit or brings a reply that holds no result THE program SHALL keep no finding of that conversation.

- GIVEN a model that answers with an error WHEN the conversation is read THEN no answer gets a finding
- GIVEN a reply that is cut off before its result is complete WHEN it arrives THEN no answer gets a finding

### READ-B24 A failed reading is logged once

WHEN a reading fails in a way that READ-B23 names, or its prompt cannot be read (PRM-B9), THE program SHALL write one warning to the log, with no word of the conversation and no account number.

- GIVEN a reading that fails WHEN the log is read THEN it holds one warning for it, with no word of a question or an answer
- GIVEN the reading's prompt cannot be read WHEN a conversation of two questions ends THEN the log holds one warning for its reading

### READ-B25 A restart ends every conversation unread

WHEN the gateway or the bot starts THE program SHALL read no conversation that it held before the start.

- GIVEN a conversation of two questions and a program that is restarted before its quiet time has passed WHEN the quiet time passes THEN no model is asked about it

### READ-B26 A reading writes no words to a log, an issue or a message

WHEN the program reads a conversation or keeps a finding THE program SHALL put no word of the conversation or of the finding, and no account number, in a log line above DEBUG, in an issue or in a message.

- GIVEN a reading with a finding WHEN the log at INFO, the issues and the sent messages are read THEN none holds a word of a question, of an answer or of the sentence on the conversation

### READ-B27 A reading is not traced

WHEN the program reads a conversation THE program SHALL send Phoenix no trace of the reading or of its model call.

- GIVEN Phoenix is set WHEN a conversation is read THEN Phoenix gets no trace of that reading
- GIVEN a finding that the reading kept WHEN it is recorded (FREC-B9) THEN the answer's trace holds it, and no other trace gets anything of the reading

### READ-B28 No conversation is held while keeping answers is off

WHEN an answer is given while `SPEAKER_CASE_DAYS` is 0 THE program SHALL hold no exchange of it for a reading.

- GIVEN `SPEAKER_CASE_DAYS=0` and two questions at the speaker WHEN 5 minutes pass THEN no model is asked about a conversation
- GIVEN `SPEAKER_CASE_DAYS=2` and the same two questions WHEN 5 minutes pass THEN the model is asked about their conversation

### READ-B29 The setup guide says what the reading sends and keeps

WHEN the setup guide is read THE repository SHALL say there that a finished conversation is sent to Claude once more as a whole, guests' words included, what is kept of it and for how long, and how to turn it off.

- GIVEN the setup guide WHEN its part on the reading is read THEN it says these things and names `SPEAKER_CASE_DAYS=0`

## Acceptance criteria

- READ-AC1 (READ-B5, READ-B6, READ-B7): A conversation at the speaker ends after 5 minutes without a further turn and one in a chat after 30 minutes without a further message or answer, and an exchange that comes later begins a new conversation
- READ-AC2 (READ-B1, READ-B2): An answered question joins the conversation of the speaker or of its chat, a late answer with its details in a chat included, and a pending reply, a failure and an apology do not
- READ-AC3 (READ-B3): A background task's answer, a reminder, an alert and the late answer to a spoken question join no conversation
- READ-AC4 (READ-B8): A conversation of a single question and no remark is not read, and one of a single question and a remark is read
- READ-AC5 (READ-B9, READ-B10, READ-B11): A finished conversation is read with one model call that gets its latest 20 exchanges and remarks at most, in the order they were asked or said, each exchange with whether it was spoken and whether its answer was interrupted and each remark marked as one without an answer
- READ-AC6 (READ-B4): An answer that a wake word cut short after part of it was sent is given to the model as interrupted, and an answer sent to its end is not
- READ-AC7 (READ-B12): The call asks for, of each answer that got a sign, `good` or `bad`, a kind of sign of the closed list, the reasons of a bad one and the number of the exchange or remark that holds the sign, and for one sentence on how the conversation went
- READ-AC8 (READ-B13, READ-B14): The instructions of the call tell the model to judge how the person reacted, not whether the answer was right, and that silence and a change of topic are no sign
- READ-AC9 (READ-B15, READ-B16, READ-B17, READ-B18): A finding is dropped that names a verdict, kind or reason on no list or an exchange that was not given, or whose sign does not come after its answer; one of the kind `interrupted` names the answer's own exchange and is dropped where that answer was not interrupted
- READ-AC10 (READ-B19, READ-B20): Of several findings about one answer only the one with the latest sign is kept, and a `good` finding holds no reason
- READ-AC11 (READ-B21, READ-B22): While a reading is under way a question is answered without waiting for it, and a stop of the program ends it without waiting
- READ-AC12 (READ-B9, READ-B23, READ-B24): A reading that fails or exceeds its time limit keeps nothing, logs one warning without words and is not tried a second time
- READ-AC13 (READ-B25): A conversation that a restart cuts off is not read after it
- READ-AC14 (READ-B26, READ-B27): No word of a conversation or a finding is in a log line above DEBUG, an issue or a message, and Phoenix gets no trace of a reading
- READ-AC15 (READ-B28): With `SPEAKER_CASE_DAYS=0` no conversation is held and nothing is read
- READ-AC16 (READ-B29): The setup guide says that a finished conversation is sent to Claude once more as a whole, guests' words included, what is kept of it and for how long, and how to turn it off
- READ-AC17 (READ-B30, READ-B31): A late answer that arrives without its details joins no conversation, and its chat's conversation ends 30 minutes after the text that it answers
- READ-AC18 (READ-B32): Words of ending that hold thanks and end a follow-up turn after an answered question join the speaker's conversation as a remark with no answer, and words of ending without thanks, `no thanks` among them, and thanks after a pending reply join nothing
- READ-AC19 (READ-B33): The instructions of the call tell the model that a remark has no answer, can be the sign for the answer before it and never gets a finding itself
- READ-AC20 (READ-B34): A finding that names a remark as its answer is dropped, and one that names it as its sign is kept when it comes after its answer
- READ-AC21 (READ-B35): The instructions of the call say that an answer cut off while it played is `bad` when the person next asks for the same thing again, for less of it or for something it did not give, and that it is no sign when nothing follows or when the person had heard enough
