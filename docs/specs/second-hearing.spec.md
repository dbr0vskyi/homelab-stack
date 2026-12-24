# Second hearing

## Purpose

A second hearing transcribes a recording that sounds like a tram question once more, with a hint that names the busiest tram stops, so that the stop that was said is written right more often. A hearing is one transcription of a recording by speech-to-text. The first hearing is the one that every recording gets, with the first hint, that of `voice-turn.spec.md` (TURN-B34 to TURN-B37); it writes the first text, and the second hearing writes the second text. The tram words are `tram`, `trams`, `train`, `trains`, `line`, `stop`, `stops`, `leave`, `leaves` and `rondo`. A text holds a tram word when one of them stands in it as a whole word, in any letter case, a word being a run of letters and digits. Reading a recording's sound is the part of a hearing that works on the audio alone, whatever the hint (in Whisper, its encoder). Recording, transcript, turn, gateway and `voice-check` have the meanings of `voice-turn.spec.md`.

## Depends on

- `voice-turn.spec.md`: the recording, speech-to-text and its time limit, the first hint and its form, the transcript, and the traced and printed times
- `follow-up-turn.spec.md`: the words of ending, and a follow-up turn in which a speech model fails
- `tram-departures.spec.md`: the busiest stops
- `tram-timetable.spec.md`: the cached timetable from which the busiest stops come
- Outside: a speech-to-text engine that takes a hint

## Does not own

- How a recording is transcribed, the hint of place names, what the agent, the trace and the conversation are given of a transcript, and that no audio of a recording is written: `voice-turn.spec.md`
- What is written to a log of a follow-up turn that was not meant for the speaker: `follow-up-turn.spec.md`
- Which stops are the busiest: `tram-departures.spec.md`
- When the timetable is requested: `tram-timetable.spec.md`

## Behaviours

### HEAR-B1 A text with a tram word is heard a second time

WHEN the first text of a recording of a turn or of `voice-check` holds a tram word THE program SHALL hear the recording a second time, save as HEAR-B2 to HEAR-B5 say.

- GIVEN a follow-up turn whose first text is `Is there a Train soon?` WHEN that text has been written THEN the recording is heard a second time
- GIVEN a first text `Is the trampoline broken?` WHEN it has been written THEN the recording is not heard a second time
- GIVEN a recording from which no word is written (TURN-B42) WHEN the first hearing has ended THEN it is not heard a second time

### HEAR-B2 Words of ending alone are heard once

WHEN a first text holds only words of ending, as FUP-B7 counts them, THE program SHALL not hear the recording a second time, in a turn of the wake word as in a follow-up turn and in `voice-check`.

- GIVEN a turn of the wake word WHEN its first text is `Okay, stop.` THEN the recording is not heard a second time and the agent is asked `Okay, stop.`
- GIVEN a first text `Stop the tram.` WHEN it has been written THEN the recording is heard a second time

### HEAR-B3 A slow first hearing is the only one

WHEN speech-to-text writes a recording's first text more than 4 seconds after it was given that recording THE program SHALL not hear the recording a second time.

- GIVEN a tram question whose first text is written after 5 seconds WHEN it is written THEN it is the transcript and the recording is not heard a second time
- GIVEN one whose first text is written after 3 seconds WHEN it is written THEN the recording is heard a second time

### HEAR-B4 A full first hint rules out a second hearing

WHEN the first hint lists 25 names or more THE program SHALL not hear a recording a second time.

- GIVEN a first hint of 25 names WHEN a tram question has been heard THEN it is not heard a second time
- GIVEN a first hint of 24 names and a stop that is not among them WHEN a tram question has been heard THEN it is heard a second time, with the 24 names and one busy stop

### HEAR-B5 No second hearing without a cached timetable

WHEN no cached timetable can be read, or its busiest stops are not there 4 seconds after they were asked for, THE program SHALL not hear a recording a second time.

- GIVEN an empty data folder, or a cached file that cannot be read as a timetable, WHEN a tram question has been heard THEN it is not heard a second time and no timetable is requested (TRAM-B52)
- GIVEN a disk so slow that the busiest stops are not read within 4 seconds WHEN a tram question has been heard THEN the first text is the transcript, without a wait for them
- GIVEN a timetable cached a week ago WHEN a tram question has been heard THEN it is heard a second time and no timetable is requested (TRAM-B52)

### HEAR-B6 The second hint adds the busiest stops

WHEN the program hears a recording a second time THE program SHALL give speech-to-text the text of TURN-B34 listing every name of the first hint in its order and then, the busiest first, the names of the busiest stops (TRAM-B50) that the first hint does not hold written the same way, 20 of them at most and no more than bring the list to 25 names.

- GIVEN a first hint of `Wierzbowa` and `Brzezina`, and a timetable whose two stops are `Brzezina` and, less busy, `Stara Olszyna` WHEN a recording is heard a second time THEN speech-to-text receives `When is the next tram? Tram 8 leaves Wierzbowa, Brzezina, Stara Olszyna.`
- GIVEN a first hint of 7 names and 30 further stops WHEN a recording is heard a second time THEN the second hint lists the 7 and then the 18 busiest of the others
- GIVEN no place name (TURN-B37) WHEN a tram question is heard THEN the first hearing has no hint and the second hint lists the 20 busiest stops

### HEAR-B7 The second text counts only with a tram word

WHEN a recording has been heard a second time THE program SHALL take as its transcript, that is as what speech-to-text wrote from it, the second text when that text holds a tram word and the first text otherwise.

- GIVEN a first text `Next train from Brezina?` and a second `Next tram from Brzezina?` WHEN the turn runs THEN the agent is asked the second, and the trace and the conversation hold it
- GIVEN a second text that holds no tram word, or no word at all, WHEN both texts have been written THEN the first text is the transcript
- GIVEN a follow-up turn whose first text holds a tram word and whose second is `Okay, stop.` WHEN both texts have been written THEN the turn ends as for words of ending (FUP-B7)

### HEAR-B8 A second hearing that fails or is late is given up

WHEN the second hearing fails, or has not written its text 4 seconds after speech-to-text was given the recording for it, THE program SHALL give it up and go on with the first text as the transcript, as if there had been no second hearing.

- GIVEN a second hearing that hangs WHEN 4 seconds have passed THEN the agent is asked the first text
- GIVEN a follow-up turn during whose second hearing the speech-to-text process ends WHEN it has ended THEN the turn goes on with the first text, and no speech model counts as failed (TURN-B12, FUP-B11)

### HEAR-B9 A given-up second hearing leaves a process ready

WHEN a second hearing is given up THE program SHALL have a new speech-to-text process ready for later recordings, as after a failure of TURN-B28.

- GIVEN a second hearing that has been given up WHEN the next recording is transcribed THEN its transcript is written

### HEAR-B10 The time of speech-to-text covers both hearings

WHEN a recording is heard a second time THE program SHALL give as the time of speech-to-text, in the trace (TURN-B21) and in what `voice-check` prints (TURN-B24), the time from the start of the first hearing to the end of the second.

- GIVEN two hearings that take 1 second each WHEN `voice-check` runs THEN the time that it prints for speech-to-text is at least 2 seconds
- GIVEN a second hearing given up after 4 seconds WHEN the turn is traced THEN the time of speech-to-text holds those 4 seconds

### HEAR-B11 The sound is read once for both hearings

WHEN the recording that speech-to-text heard last is heard a second time THE program SHALL write the second text from the reading of its sound that the first hearing made.

- GIVEN a tram question and no other recording between its two hearings WHEN it has been heard twice THEN its sound has been read once

### HEAR-B12 Nothing read of another recording is used

WHEN a recording is heard a second time THE program SHALL use for it nothing that was read of the sound of another recording.

- GIVEN a recording that has been heard once, and another one heard after it WHEN the first is heard a second time THEN its second text is written from its own sound

### HEAR-B13 Nothing read of a sound is written

WHEN speech-to-text has read a recording's sound THE program SHALL write none of what it read to a file or a log line.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a recording has been heard twice THEN no file and no log line holds what was read of its sound

## Acceptance criteria

- HEAR-AC1 (HEAR-B1): A first text that holds a tram word, in any letter case, is followed by a second hearing, and one that holds none as a whole word, or no word at all, is not
- HEAR-AC2 (HEAR-B2): A first text of words of ending only is followed by no second hearing, in a turn of the wake word too
- HEAR-AC3 (HEAR-B3): A first hearing of more than 4 seconds is followed by no second one, and its text is the transcript
- HEAR-AC4 (HEAR-B4): With 25 names or more in the first hint no recording is heard a second time
- HEAR-AC5 (HEAR-B5): With no cached timetable that can be read, or one whose busiest stops take more than 4 seconds to read, a tram question is heard once, and with a copy from an earlier day twice, with no request for the timetable in either case
- HEAR-AC6 (HEAR-B6): The second hint has the form of the first and holds every name of the first in its order, then the busiest stops not among them, the busiest first, 20 of them at most and never more than 25 names in all
- HEAR-AC7 (HEAR-B7): The second text is the transcript when it holds a tram word and the first is otherwise, also when the second is empty, and the agent is asked the transcript
- HEAR-AC8 (HEAR-B8): A second hearing that fails or has not ended after 4 seconds leaves the first text as the transcript, the turn is answered and no speech model counts as failed
- HEAR-AC9 (HEAR-B9): After a second hearing has been given up, the next recording is transcribed
- HEAR-AC10 (HEAR-B10): The traced and the printed time of speech-to-text run from the start of the first hearing to the end of the second
- HEAR-AC11 (HEAR-B11): The speech-to-text process reads the sound of a recording once for both hearings
- HEAR-AC12 (HEAR-B12): The second hearing of one recording uses nothing that was read of another's sound
- HEAR-AC13 (HEAR-B13): After a recording has been heard twice at `DEBUG` level, no file and no log line holds what was read of its sound
- HEAR-AC14 (HEAR-B1, HEAR-B7, HEAR-B8): In a turn of the wake word, in a follow-up turn and in a `voice-check` run alike, a tram question is heard twice, its transcript is chosen as HEAR-B7 says and a failing second hearing is given up
