# Follow-up turn

## Purpose

A follow-up turn lets a person go on talking to the home speaker without saying "Hey Jarvis" before each sentence, while speech that was not meant for the speaker is neither answered nor kept. It is the spoken turn (`voice-turn.spec.md`) that the device starts without a wake word because the gateway asked it to listen again after an answer (SPK-B28). Once the wake word is said during it, it is a turn of the wake word and no follow-up turn (FUP-B10). A follow-up turn counts as meant for the speaker when the agent's turn on it ends with a finished answer (AGT-B13, AGT-B35) or has called a tool, and its answer is not the word of silence (FUP-B8).

## Depends on

- `voice-turn.spec.md`: the recording of a turn, the words written from it, its time limit, its apology and its trace
- `speaker-voice.spec.md`: the follow-up turn the device starts, its request to listen and the wake word it reports
- `text-agent.spec.md`: the answer and when it is a finished one
- `text-agent-instructions.spec.md`: what the model is told of a follow-up
- `settings.spec.md`: the follow-up settings and their defaults
- Outside: the device, which speaks ESPHome's native API
- `voice-hand-over.spec.md`: a question handed to the brain and the brain that cannot be reached
- `second-hearing.spec.md`: the second hearing, which fails no turn, and the two texts of a recording
- Outside: Phoenix, which receives the traces

## Does not own

- What the speaker does on a request to listen, what it sends, what its ring shows and what mute does: `speaker-voice.spec.md`
- A follow-up turn that the gateway did not ask for, and a device that cannot be asked to listen: `voice-gateway.spec.md`
- What the model is told in a follow-up turn: `text-agent-instructions.spec.md`
- The journal entry of a turn: `question-journal.spec.md`
- The defaults and limits of the follow-up settings: `settings.spec.md`

## Behaviours

### FUP-B1 The gateway asks the speaker to listen again

WHEN a turn of the wake word or a follow-up turn that has not failed has sent the device the whole of a finished answer THE gateway SHALL call the device's action `listen` (SPK-B28) once, with the pause of `SPEAKER_FOLLOW_UP_PAUSE_MS`, before it tells the device that the turn has ended, save as FUP-B3 and FUP-B4 say.

- GIVEN a connected device that has the action WHEN the answer to a question has been sent to its end THEN the device receives one call of `listen` with 300, the default (CFG-B15), before the end of the turn
- GIVEN a follow-up turn WHEN its answer has been sent to its end THEN the device receives one call for it too
- GIVEN `SPEAKER_FOLLOW_UP_PAUSE_MS=800` WHEN an answer has been sent THEN `listen` is called with 800

### FUP-B2 A turn without a whole answer asks for nothing

WHEN a turn is a `say` turn, fails, gets no finished answer, gets the word of silence (FUP-B8) or has the sending of its answer cut short THE gateway SHALL not ask the device to listen again.

- GIVEN a turn whose model call fails WHEN the apology of TURN-B12 has been sent THEN `listen` is not called
- GIVEN an answer that says the agent could not finish, or a turn in which nobody spoke WHEN the turn ends THEN `listen` is not called
- GIVEN an answer that is playing WHEN the wake word, a stop request or a lost connection cuts it short THEN `listen` is not called for that turn

### FUP-B3 Follow-up turns in a row are limited

WHEN `SPEAKER_FOLLOW_UP_TURNS` follow-up turns have each sent a whole finished answer since the last turn of the wake word THE gateway SHALL not ask the device to listen again.

- GIVEN the setting 2 and one follow-up turn answered since "Hey Jarvis" WHEN a second one has been answered THEN `listen` is not called for it
- GIVEN the same setting WHEN the first follow-up turn after "Hey Jarvis" has been answered THEN `listen` is called
- GIVEN that limit reached WHEN a question asked after "Hey Jarvis" has been answered THEN `listen` is called and the count starts anew

### FUP-B4 Listening again can be turned off

WHEN `SPEAKER_FOLLOW_UP_SECONDS` or `SPEAKER_FOLLOW_UP_TURNS` is `0` THE gateway SHALL not ask the device to listen again.

- GIVEN `SPEAKER_FOLLOW_UP_SECONDS=0` WHEN an answer has been sent to its end THEN `listen` is not called
- GIVEN `SPEAKER_FOLLOW_UP_TURNS=0` WHEN an answer has been sent to its end THEN `listen` is not called

### FUP-B5 A follow-up turn is recorded as a question

WHEN the device starts a follow-up turn that the gateway asked for THE gateway SHALL take the speech that the device then sends as the recording of that turn.

- GIVEN a follow-up turn WHEN a question is spoken in it without a wake word THEN it is recorded and answered with the earlier exchanges (TURN-B30)

### FUP-B6 A follow-up turn without words ends unanswered

WHEN no speech begins within `SPEAKER_FOLLOW_UP_SECONDS` seconds of the start of a follow-up turn, or speech-to-text writes no word from its recording, THE gateway SHALL end the turn without an answer and without a model call.

- GIVEN the setting 5 and a follow-up turn WHEN nobody speaks for 5 seconds THEN the turn ends, nothing is spoken and no model is called
- GIVEN the setting 10 and a follow-up turn WHEN speech begins after 8 seconds THEN the question is answered
- GIVEN a follow-up turn that records noise whose words TURN-B29 drops WHEN it has been transcribed THEN the turn ends with nothing spoken

### FUP-B7 Words of ending end the conversation

WHEN the transcript of a follow-up turn holds only `stop`, `thanks`, `thank you`, `that's all`, `that's it`, `no thanks`, `never mind` (also as one word), `goodbye`, `okay` and `ok`, with at least one of them other than `okay` and `ok`, letter case and punctuation aside, THE gateway SHALL end the turn without an answer and without a model call.

- GIVEN a follow-up turn WHEN its transcript is `Okay, thanks, that's all.` THEN nothing is spoken, no model is called and the device is not asked to listen again
- GIVEN a follow-up turn WHEN its transcript is `No.`, `Okay.` or `Thanks, and tomorrow?` THEN the agent is asked
- GIVEN a turn of the wake word WHEN its transcript is `Thank you.` THEN the agent is asked

### FUP-B8 The word of silence is never spoken

WHEN the agent's answer of a turn is `SILENT`, in any letter case and with nothing but punctuation, quotes and blank space around it, or holds `SILENT` in capitals as a word of its own, THE gateway SHALL end the turn without speaking any of that answer.

- GIVEN a follow-up turn WHEN the agent answers `"Silent."` THEN nothing is spoken and a later question is given nothing of that turn
- GIVEN a turn of the wake word WHEN the agent answers `SILENT` THEN nothing is spoken, and the turn is traced as any other (TURN-B21)
- GIVEN an answer `Please be silent in the library.` WHEN the turn runs THEN it is spoken

### FUP-B9 The agent is told which questions were heard without the wake word

WHEN the gateway has the text agent answer a transcript THE gateway SHALL give it as one heard without the wake word exactly when the turn is a follow-up turn (AGT-B60), save when it asks again because the brain cannot be reached (HAND-B15): the hand-over has then shown that the question was meant for the speaker.

- GIVEN a follow-up turn with a question WHEN the agent is asked THEN it is given the question as heard without the wake word
- GIVEN a turn of the wake word or a `voice-check` run WHEN the agent is asked THEN it is not
- GIVEN a follow-up turn whose question is handed over and no brain running WHEN the agent is asked a second time THEN it is not

### FUP-B10 The wake word takes over a follow-up turn

WHEN the device reports `barge_in` with the type `wake_word_in_follow_up` while a follow-up turn records THE gateway SHALL go on with that turn as one of the wake word, its recording and its time limits starting at that report.

- GIVEN a follow-up turn 4 seconds old in a window of 5 seconds WHEN the wake word is reported and speech begins 4 seconds later THEN the question is answered
- GIVEN words said before the report WHEN the turn is transcribed THEN the transcript holds none of them
- GIVEN such a turn WHEN its transcript is `Thanks.` and its model call then fails THEN the agent is asked and the device speaks the sentence of TURN-B12

### FUP-B11 A follow-up turn that fails early ends without a sound

WHEN the agent or a speech model fails in a follow-up turn, a second hearing aside (HEAR-B8), or the time limit of TURN-B12 passes, before the model has answered or called a tool THE gateway SHALL end the turn without speaking anything.

- GIVEN a follow-up turn WHEN its first model call fails THEN the turn ends with nothing spoken
- GIVEN a follow-up turn WHEN the agent has neither answered nor called a tool 20 seconds after the question ended THEN nothing is spoken, also when the answer arrives later
- GIVEN a follow-up turn in which the model has called a tool WHEN its next model call fails THEN the device speaks the sentence of TURN-B12

### FUP-B16 A follow-up turn without a finished answer ends without a sound

WHEN the agent's answer in a follow-up turn that has called no tool only says that it could not finish (AGT-B13, AGT-B35) THE gateway SHALL end the turn without speaking anything.

- GIVEN a follow-up turn WHEN the model's reply holds no words THEN nothing is spoken and the device is not asked to listen again
- GIVEN a follow-up turn in which the model has called a tool WHEN the answer says that it could not finish THEN it is spoken

### FUP-B12 A silent failure is logged

WHEN a follow-up turn ends without a sound because it failed, ran out of time or got no finished answer THE gateway SHALL log a warning that names the stage and the kind of the failure.

- GIVEN a speech-to-text that fails in a follow-up turn WHEN the turn ends THEN a warning names that stage and the kind of the error and quotes nothing that was said

### FUP-B13 Speech not meant for the speaker is in no log

WHEN a follow-up turn does not count as meant for the speaker THE program SHALL write no log line, at any level, that quotes a text that speech-to-text wrote from its recording or an answer to it, in whole or in part, a library's lines included.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a follow-up turn heard twice (HEAR-B7) is answered with the word of silence THEN no line quotes either of its texts
- GIVEN the same level WHEN a follow-up turn fails before the model has answered or called a tool THEN no line quotes its transcript
- GIVEN the same level WHEN a follow-up turn gets a finished answer in words THEN DEBUG lines quote its transcript and the answer

### FUP-B14 Speech not meant for the speaker is not traced

WHEN a follow-up turn does not count as meant for the speaker THE program SHALL send nothing about it to Phoenix.

- GIVEN `PHOENIX_API_KEY` set WHEN a follow-up turn is answered with the word of silence THEN nothing is sent to `PHOENIX_URL`, also after the agent has finished
- GIVEN the key set WHEN a follow-up turn has run out of time and the agent then gives a finished answer in words THEN the turn is traced

### FUP-B17 Speech not meant for the speaker is not noted

WHEN a follow-up turn does not count as meant for the speaker THE gateway SHALL keep no case of its question, make no check of it and write no line of CASE-B22 for it.

- GIVEN a follow-up turn answered with the word of silence WHEN it has ended THEN no case is kept and no check is made
- GIVEN a follow-up turn whose first model call fails WHEN it has ended THEN no case is kept, and the journal holds the failure (JRN-B2)
- GIVEN a follow-up turn that the agent has answered or handed over WHEN it has ended THEN its question is noted as any other

### FUP-B15 The level of a follow-up recording is logged

WHEN the recording of a follow-up turn holds speech THE gateway SHALL log at DEBUG its level, the root mean square of its samples, as a number.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a follow-up question is recorded THEN a log line gives the level of the recording as a number
- GIVEN `SPEAKER_LOG_LEVEL=INFO` WHEN a follow-up question is recorded THEN no log line gives it

## Acceptance criteria

- FUP-AC1 (FUP-B1): With the default settings, after an answer to a turn of the wake word or a follow-up turn has been sent to its end, the device receives one call of `listen` with the pause of the setting, before the end of the turn
- FUP-AC2 (FUP-B2): After a `say` turn, a failed turn, an answer that says the agent could not finish, a turn without words, the word of silence and an answer cut short by the wake word, a stop request or a lost connection, `listen` is not called
- FUP-AC3 (FUP-B3): With the setting 2, `listen` is called after the answer to "Hey Jarvis" and after the first follow-up answer, not after the second, and again after the next "Hey Jarvis"
- FUP-AC4 (FUP-B4): With either of the two settings at 0, `listen` is not called after any answer
- FUP-AC5 (FUP-B5): Speech sent in a follow-up turn is recorded without a wake word and answered with the earlier exchanges
- FUP-AC6 (FUP-B6): A follow-up turn without speech within the window, and one from whose recording no word is written, end with nothing spoken and no model call
- FUP-AC7 (FUP-B7): A follow-up transcript of words of ending only ends the turn with no model call, and `No.`, `Okay.` and a sentence that holds such a word among others are answered
- FUP-AC8 (FUP-B8): An answer that is the word of silence, or holds it in capitals as a word of its own, is not spoken, in a follow-up turn and in a turn of the wake word
- FUP-AC9 (FUP-B9): The agent is told that a question was heard without the wake word for a follow-up turn and for no other
- FUP-AC10 (FUP-B10): What is said after the wake word is reported in a follow-up turn is recorded from its beginning, with the times of a turn of the wake word, and answered as one
- FUP-AC11 (FUP-B11): A follow-up turn that fails or runs out of time before the model has answered or called a tool ends with nothing spoken, and one that has called a tool ends with the apology
- FUP-AC12 (FUP-B12): A follow-up turn that fails without a sound logs a warning with the stage and the kind and no word that was said
- FUP-AC13 (FUP-B13): With `SPEAKER_LOG_LEVEL=DEBUG`, a follow-up turn that does not count as meant for the speaker leaves no line that quotes its transcript or any other text that speech-to-text wrote from its recording, the lines of libraries included
- FUP-AC14 (FUP-B14): With `PHOENIX_API_KEY` set, a follow-up turn that does not count as meant for the speaker sends nothing to Phoenix
- FUP-AC16 (FUP-B16): A follow-up turn whose answer only says that the agent could not finish speaks nothing and logs a warning, and one that has called a tool speaks that answer
- FUP-AC17 (FUP-B17): A follow-up turn that does not count as meant for the speaker leaves no case, no check and no line that says whether it was answered, and one that does is noted once
- FUP-AC18 (FUP-B1, FUP-B9): A follow-up question that is handed over is answered with the brain's reply, after which `listen` is called, and with the agent's own answer where no brain runs
- FUP-AC15 (FUP-B15): At DEBUG the level of a follow-up recording is logged as a number, and at INFO it is not
