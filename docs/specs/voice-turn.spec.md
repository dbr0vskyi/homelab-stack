# Spoken turn

## Purpose

A spoken turn turns a question said to the home speaker into an answer spoken on the same device, with speech handled on the computer that runs `homespeaker`. The device is the home speaker, which detects the wake word itself. In this spec a turn is a spoken turn: it runs from the moment the device starts it, on a wake word, as a follow-up turn or for `say`, until the gateway ends it, and the agent's turn of `text-agent.spec.md` is the part of it that answers. A recording is the speech of one question, sent by the device or read by `voice-check` from a file, and a transcript is the words that speech-to-text writes from it, for a recording heard twice those of the text that counts (`second-hearing.spec.md`). Where the gateway's recording of a question begins and ends, and what the end pause is, is in `question-recording.spec.md`. The speech models are the speech detector, speech-to-text and text-to-speech. In a turn that hands its question to the brain (`voice-hand-over.spec.md`) the answer is what the gateway speaks of the brain's reply or, where the brain cannot be reached, the text agent's second answer. The words `Let me check.` are no part of any answer.

## Depends on

- `question-recording.spec.md`: where the recording of a question begins and ends, and the end pause
- `text-agent.spec.md`: the answer to a transcript, the earlier exchanges it takes, its trace and the times of its stages
- `text-agent-instructions.spec.md`: the lines that a program adds to a turn's instructions
- `voice-hand-over.spec.md`: which questions go to the brain, what is said while the reply is awaited and what is spoken of it
- `conversation-memory.spec.md`: the exchanges of a conversation, how many it gives and when it forgets them
- `settings.spec.md`: the language, the log level and how the list of place names is read
- `follow-up-turn.spec.md`: the words of ending, the word of silence and what is kept of speech not meant for the speaker
- `speaker-voice.spec.md`: the wake word that the device reports
- `second-hearing.spec.md`: which recordings are heard a second time, and which text is the transcript
- Outside: the device, which speaks ESPHome's native API
- Outside: a speech detector, a speech-to-text engine and Piper, which turns text into speech
- Outside: the Claude API and Phoenix, which the text agent calls

## Does not own

- Where the recording of a question begins and ends, and what is no question: `question-recording.spec.md`
- The connection to the device, running the gateway and the `say` command: `voice-gateway.spec.md`
- How a question is answered, the limits of its model calls and what a trace holds: `text-agent.spec.md`
- Handing a question to the brain and speaking what it replies: `voice-hand-over.spec.md`
- How many exchanges a conversation keeps, when it forgets them and what it writes out: `conversation-memory.spec.md`
- Which log lines are written at each log level: `settings.spec.md`
- When the device is asked to listen again, and the rules of a follow-up turn: `follow-up-turn.spec.md`
- Hearing a recording a second time, and its hint: `second-hearing.spec.md`

## Behaviours

### TURN-B5 The text agent answers the transcript

WHEN the transcript of a turn's recording holds words, other than words of ending in a follow-up turn (FUP-B7), THE gateway SHALL have the text agent answer them as the question.

- GIVEN a transcript that asks for the time WHEN the turn runs THEN the agent is asked exactly that transcript
- GIVEN a follow-up turn whose words come from a television WHEN the turn runs THEN the agent is asked that transcript, and decides whether it was meant for the speaker

### TURN-B40 The agent is told that speech recognition wrote a spoken question

WHEN the gateway has the text agent answer a spoken turn's transcript, but for the second asking of HAND-B15, THE gateway SHALL add to the instructions of the agent's turn (AGT-B5), as one line and word for word, the line on speech recognition that the first scenario below quotes.

- GIVEN a spoken question WHEN the model is asked THEN its instructions hold, as one line: `The question was written down by speech recognition, which often puts a wrong word that sounds alike. When its words do not fit together, or name a thing that people do not speak of, take the everyday question that sounds the same: 'set the tie burr' is 'set the timer', 'a bed thyme story' is 'a bedtime story'. Answer that question without a word about the mistake. When you cannot tell what was meant, ask back in one short question. Take a question that makes sense just as it is written. Give a tool the name of a stop or place as it was heard, however odd it is.`
- GIVEN a follow-up turn WHEN the model is asked THEN its instructions hold that line too
- GIVEN no brain running and a handed-over question WHEN the text agent is asked a second time (HAND-B15) THEN its instructions do not hold the line

### TURN-B41 Typed questions and voice-check are not told of speech recognition

WHEN `homespeaker ask`, the Telegram bot or `homespeaker voice-check` has a question answered THE program SHALL give the model no instruction line on speech recognition.

- GIVEN `homespeaker ask` WHEN the model is asked THEN its instructions do not hold the line of TURN-B40
- GIVEN a message to the Telegram bot WHEN it is answered THEN no model call holds that line
- GIVEN a WAV file WHEN `voice-check` runs on it THEN the instructions of its model calls do not hold that line

### TURN-B6 The answer is spoken on the device

WHEN the text agent gives the answer of a turn that has not ended, other than the word of silence (FUP-B8), THE gateway SHALL speak that answer on the device.

- GIVEN an agent that answers "It is Tuesday." WHEN the turn runs THEN the device plays that sentence
- GIVEN an agent whose answer says it could not finish (AGT-B13) WHEN the turn runs THEN the device plays it as any other answer

### TURN-B7 The first sentence plays before the last is made

WHEN an answer has two or more sentences THE gateway SHALL send the audio of the first sentence to the device before the last sentence has been turned into speech.

- GIVEN an answer of two sentences and a text-to-speech that takes 2 seconds a sentence WHEN the answer is spoken THEN the first sentence's audio reaches the device before the second sentence's audio exists

### TURN-B8 The device is told to stop listening

WHEN the recording of a turn has ended THE gateway SHALL tell the device to stop listening.

- GIVEN a spoken question WHEN its end pause has passed THEN the device is told to stop listening before it receives any answer audio

### TURN-B9 The device is told when a turn has ended

WHEN a turn ends while the device is connected and has not started another THE gateway SHALL tell the device that the turn has ended.

- GIVEN an answered turn WHEN the last of its audio has been sent THEN the device is told that the turn has ended
- GIVEN a turn in which nobody spoke WHEN it ends THEN the device is told that the turn has ended and receives no answer audio
- GIVEN a turn under way WHEN the device starts another THEN the device is told nothing that would end the later turn

### TURN-B10 Audio is 16 kHz, 16 bit, mono

WHEN audio passes between the gateway and the device THE gateway SHALL send and read it as 16 kHz, 16 bit, mono samples.

- GIVEN a text-to-speech that makes audio at 22.05 kHz WHEN the answer is sent THEN what the device receives is 16 kHz, 16 bit, mono

### TURN-B11 Audio is sent at the pace the device plays it

WHEN the gateway sends audio to the device THE gateway SHALL keep the audio that it has sent and the device has not yet played within the 16 KiB that the device can hold.

- GIVEN an answer of 10 seconds of audio WHEN it is sent THEN the device never holds more than 16 KiB of it unplayed and drops none of it

### TURN-B12 A turn that cannot answer says so

WHEN the agent or a speech model fails during a turn, a second hearing aside (HEAR-B8), or no audio of its answer has been sent 20 seconds after the speech of its question ended, `Let me check.` (HAND-B9) not counting as answer audio, THE gateway SHALL end the turn by speaking one sentence on the device that says it cannot answer at the moment, save a follow-up turn that FUP-B11 ends without a sound.

- GIVEN a model call that fails in a turn of the wake word WHEN the turn runs THEN the device speaks that sentence
- GIVEN an agent, or a brain after `Let me check.`, that gives nothing for 25 seconds WHEN 20 seconds have passed since the question ended THEN the device speaks that sentence
- GIVEN a text-to-speech that fails on the answer WHEN the turn runs THEN the device speaks that sentence

### TURN-B13 A failed turn does not hold up the next one

WHEN a wake word follows a turn that failed or ran out of time THE gateway SHALL record and answer the later turn as if no turn had failed.

- GIVEN a turn that ended in a failed model call WHEN the next question is asked and the Claude API answers THEN that answer is spoken
- GIVEN a turn that ran out of time while its agent call is still running WHEN the next question is asked THEN it is answered

### TURN-B14 A wake word ends the turn under way

WHEN the device reports `barge_in` with the type `wake_word` (SPK-B10), stops the turn or starts another while a turn is under way THE gateway SHALL end the turn that is under way.

- GIVEN an answer that is playing WHEN the wake word is reported THEN no more of that answer is sent and the next question is recorded
- GIVEN a turn that is waiting for the agent WHEN the wake word is reported THEN that turn ends and the next one starts
- GIVEN a turn that is recording WHEN the device starts another THEN the first ends and the second is recorded

### TURN-B15 An ended turn speaks nothing more

WHEN an answer arrives for a turn that has ended THE gateway SHALL speak none of it.

- GIVEN a turn that a later wake word ended WHEN its agent call returns THEN nothing of that answer is sent to the device
- GIVEN a turn that ran out of time WHEN its answer arrives THEN it is not spoken

### TURN-B16 Listed place names are hints

WHEN `homespeaker` turns a recording into a transcript with a speech-to-text that takes hints THE program SHALL give it every name of the repository's place-name list and every name in `SPEAKER_PLACE_NAMES` as a hint.

- GIVEN a name in the list WHEN the gateway or `voice-check` transcribes a recording THEN that name is among the hints that speech-to-text receives
- GIVEN a name added to the list WHEN the gateway is started and a recording is transcribed THEN the added name is among the hints
- GIVEN `SPEAKER_PLACE_NAMES` listing two names (CFG-B9) WHEN a recording is transcribed THEN both are among the hints

### TURN-B34 The hint is an example question and a list of departures

WHEN `homespeaker` gives place names to speech-to-text as hints THE program SHALL give it one text, `When is the next tram? Tram 8 leaves A, B, C.`, with every place name, separated by a comma and a space, in place of `A, B, C`.

- GIVEN the place names `Wierzbowa` and then `Stara Olszyna` WHEN a recording is transcribed THEN speech-to-text receives `When is the next tram? Tram 8 leaves Wierzbowa, Stara Olszyna.`
- GIVEN the one place name `Wierzbowa` WHEN a recording is transcribed THEN speech-to-text receives `When is the next tram? Tram 8 leaves Wierzbowa.`

### TURN-B35 The hint keeps the order of the names, the settings' first

WHEN `homespeaker` gives speech-to-text the hint of TURN-B34 THE program SHALL list in it the names of `SPEAKER_PLACE_NAMES` first, in the order given there, and after them those of the repository's place-name list, in the list's order.

- GIVEN `SPEAKER_PLACE_NAMES` holding `Brzezina` and a list holding `Wierzbowa` and then `Stara Olszyna` WHEN a recording is transcribed THEN the hint lists `Brzezina, Wierzbowa, Stara Olszyna`
- GIVEN `SPEAKER_PLACE_NAMES` not set and a list holding `Wierzbowa` and then `Brzezina` WHEN a recording is transcribed THEN the hint lists `Wierzbowa, Brzezina`
- GIVEN `SPEAKER_PLACE_NAMES` holding `Wierzbowa,Brzezina` and a list that holds no name WHEN a recording is transcribed THEN the hint lists `Wierzbowa, Brzezina`

### TURN-B36 A name given twice is hinted once

WHEN a place name is given more than once, written the same way each time, THE program SHALL put it in the hint once, at the first place it has in the order of TURN-B35.

- GIVEN `Wierzbowa` both in `SPEAKER_PLACE_NAMES` and in the list WHEN a recording is transcribed THEN the hint holds `Wierzbowa` once, among the names of the settings
- GIVEN `wierzbowa` in `SPEAKER_PLACE_NAMES` and `Wierzbowa` in the list WHEN a recording is transcribed THEN the hint holds both

### TURN-B37 Without a place name there is no hint

WHEN neither `SPEAKER_PLACE_NAMES` nor the repository's place-name list holds a name THE program SHALL give speech-to-text no hint, save in a second hearing (HEAR-B6).

- GIVEN `SPEAKER_PLACE_NAMES` not set and a list that holds only comments WHEN a recording is transcribed THEN the first hearing receives no hint

### TURN-B17 Speech is handled in the language the settings name

WHEN `homespeaker` turns speech into text, or text into speech, THE program SHALL use the language that `SPEAKER_LANGUAGE` names.

- GIVEN `SPEAKER_LANGUAGE=en` WHEN a question is transcribed and its answer spoken THEN speech-to-text is set to English and the voice speaks English

### TURN-B18 No audio of a recording is written

WHEN `homespeaker` handles a recording THE program SHALL write none of its audio to a file or a log line.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a turn runs THEN no log line and no file holds audio of the question
- GIVEN a WAV file WHEN `voice-check` has run on it THEN the command has written no file that holds audio of that recording

### TURN-B19 No recording leaves the computer

WHEN `homespeaker` handles a recording THE program SHALL send none of its audio to another computer.

- GIVEN `PHOENIX_API_KEY` set WHEN a turn is traced THEN the trace holds the transcript and no audio
- GIVEN a spoken question WHEN its turn has ended THEN the program has sent none of the question's audio over the network

### TURN-B20 Transcripts and answers are logged at DEBUG only

WHEN a log line of `homespeaker` or of a library it uses would quote, in whole or in part, a text that speech-to-text wrote, the answer to it or the brain's reply to it, THE program SHALL log that line at DEBUG level only, and not at all where FUP-B13 forbids it.

- GIVEN `SPEAKER_LOG_LEVEL=INFO` WHEN a turn answers a question heard twice (HEAR-B7) THEN no log line quotes either text or the answer (CFG-B8)
- GIVEN a turn that fails after its transcript was written WHEN the failure is logged as a warning THEN the line quotes nothing of the transcript
- GIVEN `SPEAKER_LOG_LEVEL=INFO` WHEN the brain's reply to a handed-over question is spoken THEN no log line quotes what it says

### TURN-B21 A turn that asked the agent is traced

WHEN a turn or a `voice-check` run has asked the agent, however it ends, THE program SHALL have the agent trace that question and its outcome once (AGT-B15), with the time of each of speech-to-text, the agent and text-to-speech that ran (AGT-B37), save a follow-up turn that FUP-B14 keeps from Phoenix.

- GIVEN `PHOENIX_API_KEY` set WHEN an answered turn has ended THEN its trace holds the transcript, the answer and the three times
- GIVEN the key set WHEN a later wake word ends a turn that is waiting for the agent THEN the question is traced once the agent has finished with it
- GIVEN the key set WHEN `voice-check` runs THEN its question is traced with the three times

### TURN-B22 A turn that did not ask the agent is not traced

WHEN a turn ends without having asked the agent THE program SHALL send nothing about it to Phoenix.

- GIVEN `PHOENIX_API_KEY` set WHEN a turn hears no speech THEN nothing is sent to `PHOENIX_URL`
- GIVEN the key set WHEN speech-to-text writes no word THEN nothing is sent

### TURN-B38 No spoken answer waits for a trace

WHEN the gateway sends the trace of a spoken turn THE gateway SHALL hold back no answer for it, neither that turn's nor a later one's.

- GIVEN a Phoenix that never answers WHEN a question is asked THEN its answer is spoken as if nothing were traced
- GIVEN the same Phoenix WHEN a second question is asked right after the first answer THEN it is recorded and answered as usual

### TURN-B39 voice-check prints before it traces

WHEN `homespeaker voice-check` has printed what came of a question that it asked the agent, the answer or the line that names the failed stage, THE command SHALL have the agent trace that question.

- GIVEN `PHOENIX_API_KEY` set and a Phoenix that takes 3 seconds to accept a trace WHEN `voice-check` runs on a spoken question THEN its transcript, answer and times can be read before those 3 seconds begin
- GIVEN a model call that fails WHEN `voice-check` runs THEN the line that names the failed stage can be read before anything is sent

### TURN-B23 Piper is a program of its own

WHEN `homespeaker` turns text into speech THE program SHALL run Piper as a process of its own, with no Piper code loaded into the program.

- GIVEN an answer to speak WHEN its audio is made THEN a Piper process of its own makes it

### TURN-B24 voice-check runs a recording without a device

WHEN `homespeaker voice-check` is given a WAV file that holds a spoken question THE command SHALL print its transcript, the agent's answer and the time that speech-to-text, the agent and text-to-speech each took, and exit with code 0.

- GIVEN a WAV file of a spoken question WHEN `homespeaker voice-check` runs on it THEN it prints the transcript, the answer and three times and exits 0

### TURN-B25 voice-check uses no device

WHEN `homespeaker voice-check` runs THE command SHALL connect to no device.

- GIVEN neither `SPEAKER_HOST` nor `SPEAKER_API_KEY` set WHEN `voice-check` runs on a WAV file THEN it prints the results and exits 0

### TURN-B26 Piper is an optional dependency

WHEN the project is installed without its optional speech dependencies THE installation SHALL hold no Piper code.

- GIVEN an installation without the optional speech dependencies WHEN its files and packages are searched for Piper's code THEN none is found
- GIVEN an installation with them WHEN the installed packages are listed THEN a Piper package is among them

### TURN-B27 The repository holds no Piper code

WHEN the files of the repository are read THE repository SHALL hold no source code of Piper.

- GIVEN the repository WHEN its files are read THEN none of them is a source file of Piper or a copy of part of one

### TURN-B28 Speech-to-text has a time limit

WHEN speech-to-text has not written the transcript of a recording 12 seconds after it was given that recording, or its process ends, save in a second hearing (HEAR-B8), THE program SHALL end that attempt with a failure (TURN-B12) and have a new speech-to-text process ready for later recordings.

- GIVEN a speech-to-text process that hangs on a recording WHEN 12 seconds have passed THEN the attempt has failed and a new process is loading the model
- GIVEN a speech-to-text process that has ended WHEN the next recording is transcribed THEN its transcript is written

### TURN-B29 Words made up from noise are dropped

WHEN speech-to-text itself estimates that a stretch of a recording holds no speech THE program SHALL leave the words it wrote for that stretch out of the transcript.

- GIVEN a recording of a hum for which speech-to-text writes "Tram 8 leaves." and estimates that nobody spoke WHEN it is transcribed THEN the transcript holds no word and the turn ends in silence (TURN-B4)

### TURN-B42 Sound labels and signs are no words

WHEN what speech-to-text writes from a recording has no letter and no digit outside its parts in square brackets, in round brackets or between asterisks THE program SHALL take it that no word was written.

- GIVEN a recording for which speech-to-text writes `(laughs) *applause* ♫` WHEN it is transcribed THEN no word was written and the turn ends in silence (TURN-B4)
- GIVEN one for which it writes `(laughs) 17?` WHEN it is transcribed THEN the whole of it is the text, the label included

### TURN-B30 A question comes with the device's conversation

WHEN a question is asked on the device THE gateway SHALL give the text agent, as earlier exchanges (AGT-B40), the exchanges that the one conversation it keeps for the device gives (CONV-B2), that conversation having a quiet time of 5 minutes (CONV-B3).

- GIVEN a remembered turn that ended 4 minutes ago, and a lost and remade connection since, WHEN a question is asked THEN the agent is given that turn's transcript and answer
- GIVEN a remembered turn that ended 6 minutes ago and none since WHEN a question is asked THEN the agent is given no earlier exchange
- GIVEN a remembered turn that ended a minute ago WHEN a question is asked in a turn that the device starts with another conversation id THEN the agent is given the remembered transcript and answer

### TURN-B31 A finished answer sent to its end is remembered

WHEN a turn that has not failed sends the device the whole of a finished answer, one that neither says the agent could not finish (AGT-B13, AGT-B35) nor is a reply of the brain that names a failure (HAND-B13), THE gateway SHALL add the turn's transcript and that answer to the device's conversation.

- GIVEN a turn whose answer was spoken to its end WHEN the next question is asked a minute later THEN the agent is given that transcript and that answer
- GIVEN a turn whose spoken answer says the agent could not finish, or is a reply of the brain that names a failure, WHEN the next question is asked THEN the agent is given nothing of that turn
- GIVEN a handed-over turn whose pending reply was spoken to its end WHEN the next question is asked THEN the agent is given the transcript and what was spoken, without `Let me check.`

### TURN-B32 A finished answer that a wake word cuts short is remembered whole

WHEN a wake word, whether the device reports it or starts a turn on it, ends a turn that has not failed, after part of its finished answer has been sent to the device, THE gateway SHALL add the turn's transcript and the whole answer to the device's conversation.

- GIVEN an answer of two sentences of which the first is playing WHEN the wake word is reported THEN the next question is given that turn's transcript and both sentences
- GIVEN a turn remembered 8 minutes ago and one cut short in this way 4 minutes ago WHEN a question is asked THEN the agent is given both
- GIVEN a turn that still waits for its answer, also one that has said `Let me check.`, WHEN a wake word ends it THEN the next question is given nothing of that turn

### TURN-B33 No other turn is remembered

WHEN a turn fails, ends with no part of a finished answer sent to the device, or has the sending of its answer cut short by anything but a wake word THE gateway SHALL add nothing of it to the device's conversation.

- GIVEN a turn remembered a minute ago and since then a turn whose model call failed WHEN a question is asked THEN the agent is given the remembered turn only
- GIVEN an answer that is playing WHEN the connection drops, comes back and a question is asked THEN the agent is given nothing of that turn
- GIVEN a turn remembered at minute 0 and a `say` turn at minute 4 WHEN a question is asked at minute 6 THEN the agent is given no earlier exchange

## Acceptance criteria

- TURN-AC5 (TURN-B5): The agent receives the transcript as its question, save a follow-up transcript of words of ending only
- TURN-AC41 (TURN-B40): Every spoken turn that asks the agent, a follow-up turn included, sends the line of TURN-B40, word for word as one line, in the model calls of its first asking, beside the line of HAND-B5
- TURN-AC42 (TURN-B41): The model calls of `homespeaker ask`, of the Telegram bot and of `homespeaker voice-check` do not hold that line
- TURN-AC6 (TURN-B6): The answer of the agent, the word of silence aside, is spoken on the device that sent the question
- TURN-AC7 (TURN-B7): With an answer of two sentences, the first sentence's audio reaches the device before the second sentence has been turned into speech
- TURN-AC8 (TURN-B8): The device is told to stop listening before it receives any answer audio
- TURN-AC9 (TURN-B9): After an answered turn and after a turn with no speech, the device is told that the turn has ended, and a turn that the device replaced by starting another sends nothing that ends the later one
- TURN-AC10 (TURN-B10): The audio that the device sends is read, and the audio it receives is sent, as 16 kHz, 16 bit, mono
- TURN-AC11 (TURN-B11): A device that holds 16 KiB receives an answer of 10 seconds without dropping any of it
- TURN-AC12 (TURN-B12): In a turn of the wake word, a failed model call, a failed speech model, a second hearing aside, and an answer with no audio sent 20 seconds after the question ended, `Let me check.` not counting, each make the device speak the one sentence that it cannot answer at the moment
- TURN-AC13 (TURN-B13): After each of the failures of TURN-AC12, the next question is answered
- TURN-AC14 (TURN-B14): A wake word during an answer stops its audio and the question that follows is answered
- TURN-AC15 (TURN-B15): An answer that arrives for an ended turn is not sent to the device
- TURN-AC16 (TURN-B16): The hints that speech-to-text receives hold every name of the repository's place-name list and of `SPEAKER_PLACE_NAMES`
- TURN-AC17 (TURN-B17): With `SPEAKER_LANGUAGE=en`, speech-to-text is set to English and an English voice speaks the answer
- TURN-AC18 (TURN-B18): A turn and a `voice-check` run at `DEBUG` level write no audio of the recording to a file or a log line
- TURN-AC19 (TURN-B19): A traced turn holds no audio, and the program sends no audio of a recording over the network
- TURN-AC20 (TURN-B20): With `SPEAKER_LOG_LEVEL=INFO` or higher, no log line quotes a text that speech-to-text wrote, an answer or what a brain's reply says, in whole or in part
- TURN-AC21 (TURN-B21): With `PHOENIX_API_KEY` set, an answered turn, a failed turn of the wake word, an interrupted turn of the wake word and a `voice-check` run each send one trace with the transcript and the times of the stages that ran
- TURN-AC22 (TURN-B22): With `PHOENIX_API_KEY` set, a turn without words sends nothing to Phoenix
- TURN-AC39 (TURN-B38): With a Phoenix that never answers, the answer of a question is spoken and a question asked right after it is answered, without waiting for the trace
- TURN-AC40 (TURN-B39): When `voice-check` starts to send its trace, it has printed the answer and the stage times, or the line that names the failed stage
- TURN-AC23 (TURN-B23): Speech is made by a Piper process of its own, and `homespeaker` imports no Piper module
- TURN-AC24 (TURN-B24): `homespeaker voice-check` on a WAV file of a spoken question prints the transcript, the answer and the three stage times and exits 0
- TURN-AC25 (TURN-B25): `homespeaker voice-check` with no device settings runs on a WAV file and exits 0
- TURN-AC26 (TURN-B26): The project installed without its optional speech dependencies holds no Piper code
- TURN-AC27 (TURN-B27): No file of the repository is a source file of Piper or a copy of part of one
- TURN-AC28 (TURN-B28): After a first hearing in which speech-to-text hangs, and after one in which its process ends, the attempt fails within the time limit and the next recording is transcribed by a new process
- TURN-AC29 (TURN-B29): Words for a stretch that speech-to-text estimates to hold no speech are not in the transcript
- TURN-AC43 (TURN-B42): A text of sound labels and signs alone counts as no word, and one with a letter or a digit outside them is kept whole, its labels included
- TURN-AC30 (TURN-B30): A question asked within 5 minutes of the end of a remembered turn reaches the agent with that turn's transcript and answer, whatever conversation id the device sends and also after a lost connection, and one asked after more than 5 minutes without a remembered turn reaches it with none
- TURN-AC31 (TURN-B30): With more remembered turns than the device's conversation gives (CONV-B2), the agent is given exactly the exchanges that the conversation gives, in its order
- TURN-AC32 (TURN-B31): A turn whose answer was spoken to its end is given with the next question, a pending reply as it was spoken, and one whose answer says the agent could not finish or is a reply of the brain that names a failure is not
- TURN-AC33 (TURN-B32): A turn that a wake word cuts short after part of its answer was sent, whether the device reports the wake word or starts a turn on it, is given with the next question, with the whole answer, and restarts the 5 minutes, and one cut short before any of its answer was sent is not given, also when `Let me check.` was sent
- TURN-AC34 (TURN-B33): A failed turn, a turn with no speech or no words, a turn whose answer a lost connection or a stop request cut short and a `say` turn are not given with a later question and do not restart the 5 minutes
- TURN-AC35 (TURN-B34): Speech-to-text receives `When is the next tram? Tram 8 leaves A, B, C.` with every place name in place of `A, B, C`, also when there is only one
- TURN-AC36 (TURN-B35): The hint lists the names of `SPEAKER_PLACE_NAMES` in their order and after them the listed names in the list's order, also when only one of the two holds names
- TURN-AC37 (TURN-B36): A name given both in `SPEAKER_PLACE_NAMES` and in the list is in the hint once, at its first place
- TURN-AC38 (TURN-B37): With no place name in `SPEAKER_PLACE_NAMES` or in the list, a first hearing has no hint
