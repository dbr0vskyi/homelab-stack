# Hand-off: tram-hearing-2

## Problem

Speech-to-text writes the listed place names well and other stops' names rarely, so a spoken tram question can be answered for another stop, and the answer does not say which one. The task hears a tram question a second time with the busiest stops in the hint, counts part of a stop name only from the start of a word, names the stop in every tram answer and removes `Bronowice` from the place-name list. The task is `docs/tasks/tram-hearing.task.md`; its 13 criteria are numbered in `docs/tasks/tram-hearing-2.triage.md`.

## Gaps closed

- G1: `docs/specs/second-hearing.spec.md` (HEAR-B1 to B3, HEAR-B7 to B10), new
- G2: `docs/specs/second-hearing.spec.md` (HEAR-B4 to B6); the form of the hint stays that of TURN-B34
- G3: `docs/specs/tram-departures.spec.md` (TRAM-B50) and `docs/specs/tram-timetable.spec.md` (TRAM-B52)
- G4: `docs/specs/second-hearing.spec.md` (HEAR-B11 to B13)
- G5: `docs/specs/voice-turn.spec.md` (Purpose, TURN-B5, B12, B28, B37); TURN-B16, B21 and B34 to B36 stay true; the traced time is HEAR-B10
- G6: `docs/specs/voice-turn.spec.md` (TURN-B20) and `docs/specs/follow-up-turn.spec.md` (FUP-B13)
- G7: `docs/specs/stop-names.spec.md` (Purpose defines "contains"; TRAM-B3 and B4 scenarios; STOP-AC5, AC6); TRAM-B40, B41, STOP-B1, AGT-B31, TTOOL-B1 and B9 follow the definition unchanged
- G8: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B18)
- G9: `docs/specs/tram-departures.spec.md` (TRAM-B51)
- G10: `docs/specs/text-agent-instructions.spec.md` (AGT-B72 new, AGT-B69 changed)
- G11: `docs/specs/agent-evaluation.spec.md` (AEV-AC49 and a scenario of AEV-B42)
- G12: `docs/specs/voice-turn.spec.md` (TURN-B16, B35) owns how listed names are hinted; no behaviour states which names the list holds, so none changes. Removing `Bronowice` (criterion 9) is a change of data for the plan
- G13: `docs/specs/voice-turn.spec.md` (TURN-B42)

## Uncertainties closed

- U1: Assumed: a busy stop is among the first hint's names only when it is written the same way (HEAR-B6), as TURN-B36 counts a name given twice; neither the task nor a document says how a busy stop compares. If wrong: a stop that the settings write in another letter case or without diacritics is listed twice and takes the place of another busy stop.
- U2: Assumed: both limits of 4 seconds count from when speech-to-text is given the recording for that hearing (HEAR-B3, HEAR-B8), as TURN-B28 counts its 12, not over the wait for a process that is loading or busy. If wrong: a second hearing is skipped or given up at another moment.

## Changed documents

- `docs/specs/second-hearing.spec.md`: new, prefix HEAR
- `docs/specs/voice-turn.spec.md`: Purpose, Depends on, TURN-B5, B12, B20, B28, B37, new B42, criteria
- `docs/specs/follow-up-turn.spec.md`: Depends on, FUP-B11, B13, FUP-AC13
- `docs/specs/tram-departures.spec.md`: Purpose, TRAM-B50, B51, TRAM-AC66, AC67
- `docs/specs/tram-timetable.spec.md`: Depends on, TRAM-B52, TRAM-AC68
- `docs/specs/stop-names.spec.md`: Purpose, scenarios of TRAM-B3 and B4, STOP-AC5, AC6
- `docs/specs/tram-departures-tool.spec.md`: Purpose, TTOOL-B18, TTOOL-AC20
- `docs/specs/text-agent-instructions.spec.md`: AGT-B72, B69, AGT-AC68, AC71
- `docs/specs/agent-evaluation.spec.md`: a scenario of AEV-B42, AEV-AC49
- `docs/specs/overview.spec.md`: the Purpose names the new spec

## Decisions

- None: the triage note lists no owner decision

## Inferred behaviours

- TURN-B42: tested in `tests/test_speech_to_text.py` (lines 214-257), code in `src/homespeaker/voice/speech_to_text.py` (lines 30-31, 97-99); no criterion asks for it (gap G13)
- HEAR-B13: `docs/tasks/tram-hearing.task.md` section 1 ("stay in memory only"), which no criterion holds (gap G4)

## Open questions

- None

## Left to the plan

- A tram word that stands only in a sound label beside other words stays in the text (TURN-B42), so HEAR-B1 counts it; labels alone are no words (U3)
- How the speech-to-text process knows that a second request is for the recording it read last, and what counts as one timetable copy for the busy stops' list, which the task has made once for each copy, outside the event loop (U4)
- Whether a replaced first text is logged at `DEBUG` or not at all; in a follow-up turn its line waits as the transcript's does, and the process's own lines that quote it are held or dropped the same way (U5)
- How what faster-whisper read of the sound is kept across two calls with the cut input, and whether it calls `encode` once per transcription: not checked (U6)
- The protocol of the speech-to-text process: the hint is fixed when the process starts, and a request is the recording's length and bytes
- A wake word during either hearing (TURN-B14 and B15 hold), and which log line names a second hearing that was given up, quoting neither text (U7)
- README, setup guide and `CHANGELOG.md` (U8)
- An empty asked text, and one that begins with a sign, under matching from the start of a word; `tests/test_trams_stops.py` expects an empty text to select the only stop (U9)
- Another recording transcribed between a recording's two hearings: HEAR-B12 holds, HEAR-B11 speaks only of the recording heard last
- The speech-to-text process keeps only the recording it transcribed last and what it read of it, in memory, and the next recording replaces both (task section 1); this cannot be seen from outside, so no behaviour states the replacing
- After a given-up second hearing the next recording may wait while the new process loads the model
- The 20 seconds of TURN-B12 run over both hearings; a first hearing of 4 to 12 seconds gives a transcript and no second one
- A failure while reading the busy stops must leave the first text and not fail the turn
- Platforms of one name spelled differently in case or diacritics count as one name (TRAM-B50, B51); the code shows the smallest spelling
- Fewer than 20 stops outside the first hint: the second hint lists those there are
- 25 long names may pass the 223 tokens that the model reads of a hint and cut its start, where the settings' names stand; no criterion bounds tokens
- The replaced first text goes to no trace, conversation, journal or case (triage A4)
- `make_transcriber` takes no data folder today; the busy stops need the timetable in `Settings.data_dir`
- `tests/test_place_names.py` (line 21) expects `Bronowice` (G12)

## Reach

- `src/homespeaker/voice/speech_to_text.py` (lines 56-99, 153, 196-209): builds the hint, fixes it at process start, drops texts without words, joins the two name lists
- `src/homespeaker/voice/whisper_program.py` (lines 92-150): encodes the cut input, one prompt per process, one reply per request
- `src/homespeaker/voice/stages.py` (lines 35-39): the one stage time of speech-to-text
- `src/homespeaker/voice/check.py` (lines 48-87): loads the models and transcribes for `voice-check`
- `src/homespeaker/gateway/turn.py` (lines 282-303, 589-655): transcribes, logs the transcript, holds follow-up lines until the turn counts as meant
- `src/homespeaker/gateway/service.py` (lines 286-309): makes and starts the transcriber
- `src/homespeaker/gateway/follow_up.py` (lines 41-45): `is_ending`, the words of ending that HEAR-B2 counts
- `src/homespeaker/settings.py` (line 197): the names of `SPEAKER_PLACE_NAMES`
- `src/homespeaker/trams/stops.py` (lines 123-165): selects by the text standing anywhere in a name
- `src/homespeaker/trams/board.py` (lines 45-57, 100-103, 150-175): `DepartureBoard` holds no stop name of its own
- `src/homespeaker/trams/timetable.py` (lines 127-140, 223-266, 306-317): calls at platforms, loading that downloads, what a usable copy is
- `src/homespeaker/trams/tool.py` (lines 99-145): builds the result that holds `departures`
- `src/homespeaker/fixed_trams.py` (lines 62-96): builds the fixed board of an evaluation
- `src/homespeaker/cli.py` (lines 696-728): `trams next` reads the same board
- `src/homespeaker/agent.py` (lines 94-107): offers the tool to the text agent
- `src/homespeaker/agent_evaluation.py` (lines 101-102): the tool on the fixed board
- `src/homespeaker/brain/assistant.py` (lines 260, 502): the brain uses the same tool; `brain/` is not to change
- `src/homespeaker/brain/evaluation.py` (line 165): the fixed board in the brain's evaluation
- `tests/fake_speech.py` (lines 88-105, 180-213): the stand-ins for speech-to-text
- `tests/test_trams_tool.py` (lines 232, 252, 365, 511): build `DepartureBoard` by position
- `tests/test_trams_board.py` (line 277): compares a whole board
- `tests/test_agent.py` (lines 418-474): holds the whole prompt word for word
- `tests/test_golden_cases.py` (lines 89-101, 224, 416-419): public names and unchanged fixed departures

## Reading list

- `docs/specs/second-hearing.spec.md` (HEAR-B1 to B13): the new behaviours
- `docs/specs/voice-turn.spec.md` (TURN-B12, B20, B28, B34 to B37, B42): hint form, time limits, log and label rules
- `docs/specs/follow-up-turn.spec.md` (FUP-B6, B7, B11, B13): follow-up turns around both hearings
- `docs/specs/tram-departures.spec.md` (TRAM-B50, B51): busy stops and the stop's name
- `docs/specs/tram-timetable.spec.md` (TRAM-B52): busy stops from the cached copy
- `docs/specs/stop-names.spec.md` (Purpose, TRAM-B3, B4, STOP-AC5, AC6): matching from the start of a word
- `docs/specs/tram-departures-tool.spec.md` (TTOOL-B18): the field `stop`
- `docs/specs/text-agent-instructions.spec.md` (AGT-B68, B72, B69): the prompt line
- `docs/specs/agent-evaluation.spec.md` (AEV-AC49): the field in evaluations
- `docs/tasks/tram-hearing.task.md` (lines 7-65): exact wordings, limits and measurements
- `src/homespeaker/voice/speech_to_text.py` (lines 23-209): transcriber, hint, time limit and process handling
- `src/homespeaker/voice/whisper_program.py` (lines 40-150): where the second hint and the kept reading go
- `src/homespeaker/voice/stages.py` (lines 35-39): the stage time over both hearings
- `src/homespeaker/voice/check.py` (lines 48-87): `voice-check`
- `src/homespeaker/gateway/turn.py` (lines 282-303, 589-605): both kinds of turn and their log lines
- `src/homespeaker/trams/stops.py` (lines 66-165): matching from the start of a word
- `src/homespeaker/trams/board.py` (lines 45-175): the stop's name on the board and the busy stops
- `src/homespeaker/trams/timetable.py` (lines 127-140, 213-317): the query and the usable copy without a download
- `src/homespeaker/trams/tool.py` (lines 99-145): where `stop` goes
- `src/homespeaker/fixed_trams.py` (lines 62-96): the stop's name in evaluations
- `src/homespeaker/instructions.md` (line 17): the prompt line
- `src/homespeaker/place_names.txt` (lines 1-6): loses `Bronowice`
- `tests/fake_speech.py` (lines 88-105, 180-213): what the stand-ins need
- `tests/test_speech_to_text.py` (lines 68-346): how hints, time limits and logs are tested
- `tests/test_place_names.py` (lines 15-32): the expected names
- `tests/test_agent.py` (lines 418-474): the expected prompt
