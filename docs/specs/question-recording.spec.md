# Question recording

## Purpose

The gateway takes, out of the audio that the home speaker sends in a turn, the recording of one question: where it begins, where it ends and what is no question. Turn, gateway, device, recording and speech detector have the meanings of `voice-turn.spec.md`. The end pause is the fixed length of silence after speech that the gateway takes as the end of a question, and speech is over at the last moment the speech detector hears it. A turn follows an interruption when the device starts it on its wake word as the first turn after it reported `barge_in` with `wake_word`, whatever was then playing. The first audio of a turn is the first that the gateway receives from the device in it.

## Depends on

- `voice-turn.spec.md`: the spoken turn, its recording, speech-to-text and the device's conversation
- `speaker-voice.spec.md`: the report of an interruption and the turn that follows it
- `follow-up-turn.spec.md`: the wake word that takes over a follow-up turn
- Outside: a speech detector

## Does not own

- How a recording is transcribed, how its words are answered and what is kept of the turn: `voice-turn.spec.md`
- A follow-up turn's wait for speech and the level that is logged of its recording: `follow-up-turn.spec.md`

## Behaviours

### TURN-B1 A wake word starts a question

WHEN the device starts a turn on its wake word THE gateway SHALL take the speech that the device then sends, but for a scrap (QREC-B2), as the recording of that turn.

- GIVEN a connected device WHEN it starts a turn on its wake word and sends a spoken question THEN the gateway records that question

### QREC-B1 A recording starts one second before the speech

WHEN speech begins in a turn THE gateway SHALL start its recording 1 second before the speech began, or where the gateway began to record when that is less than 1 second before.

- GIVEN 2 seconds of silence and then a question WHEN it has been recorded THEN the recording holds 1 second of that silence and then the question
- GIVEN a question that begins 0.5 seconds after the first audio of the turn WHEN it has been recorded THEN the recording holds the turn's audio from that first audio on
- GIVEN a wake word said during a follow-up turn (FUP-B10) WHEN a question begins 0.5 seconds after the report THEN the recording holds no audio from before the report

### TURN-B2 The end pause ends a question

WHEN the speech detector, after it has heard speech in a turn, hears none for the end pause THE gateway SHALL end the recording by itself, unless that speech is a scrap (QREC-B2).

- GIVEN a spoken question followed by 3 seconds in which nobody speaks WHEN those seconds have passed THEN the recording has ended and the question is being answered
- GIVEN a spoken question followed by the hum of a fan and no speech WHEN 3 seconds have passed THEN the recording has ended

### TURN-B3 A question holds at most 15 seconds of speech

WHEN the speech of a turn has lasted 15 seconds from where it began THE gateway SHALL take what it has recorded as the whole question.

- GIVEN a user who speaks for 20 seconds without a pause WHEN the turn runs THEN the recording holds the first 15 seconds of the speech and the answer is to that part
- GIVEN a user who speaks for 14 seconds and then stops WHEN the turn runs THEN the recording holds the whole question

### TURN-B4 A turn without words ends in silence

WHEN no speech other than a scrap (QREC-B2) begins within 5 seconds of the start of a turn on a wake word, or speech-to-text writes no word from its recording, THE gateway SHALL end the turn without an answer and without a model call.

- GIVEN a wake word followed by 5 seconds in which nobody speaks WHEN the 5 seconds have passed THEN the turn ends, nothing is spoken and no model is called
- GIVEN a wake word WHEN speech begins 4 seconds later THEN the turn goes on and the question is answered
- GIVEN a recording of a cough from which speech-to-text writes no word WHEN it has been transcribed THEN the turn ends with nothing spoken and no model call

### QREC-B2 A scrap of sound after an interruption is no question

WHEN speech in a turn that follows an interruption (SPK-B10) is over less than 0.28 seconds after the first audio of that turn and no more is heard within the end pause THE gateway SHALL have none of that speech, a scrap, transcribed.

- GIVEN such a turn WHEN speech is over 0.2 seconds after its first audio and silence follows THEN nothing is transcribed or answered, no case or journal entry is made of it and a later question is given nothing of it (TURN-B30)
- GIVEN such a turn WHEN somebody gives a short answer that is over 0.4 seconds after the first audio THEN it is transcribed and answered
- GIVEN such a turn WHEN a question begins 0.5 seconds after a sound that was over at 0.2 seconds THEN both are one recording, which is transcribed with the question whole

### QREC-B3 The gateway listens on after a scrap

WHEN the gateway has heard a scrap (QREC-B2) THE gateway SHALL listen on in that turn as if no speech had come, keeping nothing of the scrap and counting the 5 seconds of TURN-B4 from the start of the turn.

- GIVEN a scrap WHEN a question begins 4 seconds after the start of the turn THEN the recording holds the question from its first word and nothing of the scrap, and it is answered
- GIVEN a scrap with no speech after it WHEN 5 seconds have passed since the start of the turn THEN the turn ends with nothing spoken and no model call

### QREC-B4 A scrap is logged

WHEN the gateway has heard a scrap (QREC-B2) THE gateway SHALL log one line at DEBUG level that gives how many seconds after the first audio of the turn the scrap was over and its level (the root mean square of the samples from that first audio to then) and that holds no word.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a scrap that was over 0.2 seconds after the first audio is heard THEN one line gives 0.2 seconds and the level as numbers
- GIVEN `SPEAKER_LOG_LEVEL=INFO` WHEN a scrap is heard THEN no log line gives them

## Acceptance criteria

- TURN-AC1 (TURN-B1): What a device sends after starting a turn on its wake word, but for a scrap (QREC-B2), is the recording that speech-to-text receives
- QREC-AC1 (QREC-B1): A recording holds the 1 second of audio before the speech, or all the audio since the gateway began to record when the speech began sooner
- TURN-AC2 (TURN-B2): A spoken question followed by silence is answered without any further action of the user
- TURN-AC3 (TURN-B3): A user who speaks for 20 seconds gets an answer to the first 15 seconds of the speech
- TURN-AC4 (TURN-B4): With no speech within 5 seconds, and with a recording from which no word is written, the turn ends with no answer and no model call
- QREC-AC2 (QREC-B2, TURN-B2): In a turn that follows an interruption, speech that is over less than 0.28 seconds after the first audio of the turn is not transcribed, answered, noted or kept in the conversation (TURN-B30), and speech that is over 0.28 seconds after it or later is transcribed
- QREC-AC3 (QREC-B2): In a turn that follows no interruption, a follow-up turn included, the same short speech is transcribed as any other
- QREC-AC4 (QREC-B2): A question that begins within the end pause after a short sound is one recording with it and is transcribed whole
- QREC-AC5 (QREC-B3, TURN-B4): After a scrap, a question that begins within 5 seconds of the start of the turn is recorded from its first word with nothing of the scrap and answered, and with none the turn ends with no answer and no model call
- QREC-AC6 (QREC-B4): At DEBUG each scrap writes one line with the seconds after the first audio at which it was over and its level, and no word, and at INFO none
