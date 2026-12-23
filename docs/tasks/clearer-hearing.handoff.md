# Hand-off: clearer-hearing

## Problem

The speaker mishandles what it hears wrongly: a misheard question is answered as written, an unclear stop name gets no offered name, and a scrap of sound right after an interruption is transcribed and answered. The task tells the agent of spoken turns about speech recognition (and lets `homespeaker eval` measure that), offers stop names by likeness of spelling or sound, and drops the scrap.

## Gaps closed

- G1: `docs/specs/voice-turn.spec.md` (TURN-B40, TURN-B41, TURN-AC41, TURN-AC42) and `docs/specs/voice-hand-over.spec.md` (HAND-B6 and HAND-B15 now name the line of HAND-B5 alone)
- G2: `docs/specs/stop-names.spec.md` (STOP-B1, STOP-B2, STOP-B3; TRAM-B41 takes the higher of spelling and sound)
- G3: `docs/specs/stop-names.spec.md` (TRAM-B4, TRAM-B41, TRAM-AC6, TRAM-AC53, TRAM-AC54, STOP-AC1)
- G4: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B9, TTOOL-AC14, AGT-B31; TTOOL-B3 keeps today's words and takes "similar" from TRAM-B41)
- G5: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B1 now says likeness by spelling; TTOOL-AC1, TTOOL-AC13)
- G6: `docs/specs/question-recording.spec.md` (QREC-B2, QREC-B3, TURN-B2, TURN-B4; QREC-AC2 to QREC-AC5)
- G7: `docs/specs/question-recording.spec.md` (QREC-B1, QREC-AC1), extracted from the code
- G8: `docs/specs/question-recording.spec.md` (QREC-B4, QREC-AC6)
- G9: `docs/specs/agent-evaluation.spec.md` (AEV-B1, AEV-B22, AEV-B24, AEV-B25; AEV-AC1, AEV-AC26, AEV-AC29 to AEV-AC31)

## Uncertainties closed

- U1: Answered: a later recording holds none of the scrap. The task says the gateway "forgets it" (`docs/tasks/clearer-hearing.task.md`, line 61) and that it is not transcribed (line 81), and the gateway transcribes exactly the audio of the recording (`src/homespeaker/gateway/turn.py`, lines 553-570). Only a question that begins within the end pause is one recording with the short sound, which is then no scrap (task line 63; QREC-B2, QREC-B3)
- U2: Assumed: the second asking of HAND-B15 does not carry the new line. The task says "every spoken turn" also of the line the gateway adds today (`docs/tasks/clearer-hearing.task.md`, line 9), which the second asking does not get, and criterion 1 puts the new line "beside" that one (line 77). The second asking is made in `hand_over.py`, with no line (`src/homespeaker/gateway/hand_over.py`, lines 96-101; asserted in `tests/test_gateway_hand_over.py`, lines 361 and 402), and the task leaves that file alone (line 70). If wrong: a misheard question that the text agent answers because the brain cannot be reached gets no guidance; TURN-B40 and HAND-B15 are then reworded and `hand_over.py` is changed to give the second asking the line

## Changed documents

- `docs/specs/question-recording.spec.md`: new, split from voice-turn (TURN-B1 to TURN-B4 and their criteria moved; TURN-B1, B2 and B4 now leave a scrap out; QREC-B1 to QREC-B4)
- `docs/specs/stop-names.spec.md`: new, split from tram-departures (TRAM-B2, B3, B4, B40, B41 and their criteria moved; STOP-B1 to STOP-B3)
- `docs/specs/voice-turn.spec.md`: TURN-B1 to TURN-B4 moved out; TURN-B40 and TURN-B41 added
- `docs/specs/voice-hand-over.spec.md`: HAND-B6 and HAND-B15 reworded
- `docs/specs/tram-departures.spec.md`: the stop-name behaviours moved out
- `docs/specs/tram-departures-tool.spec.md`: AGT-B31 narrowed to names in several stops, TTOOL-B9 added, TTOOL-B1 decides by spelling
- `docs/specs/agent-evaluation.spec.md`: AEV-B1, B6, B7 and B22 changed; AEV-B24 and B25 added
- `docs/specs/overview.spec.md`: names the two new specs, and says that `eval` runs a file of cases, the golden cases by default

## Decisions

- `voice-turn.spec.md` and `tram-departures.spec.md` were split by capability, because the new behaviours would have taken each past 30 KB; a moved behaviour keeps its id
- `docs/adr/silero-vad-detects-the-end-of-speech.adr.md` and `docs/adr/gateway-bounds-its-own-memory.adr.md` name `voice-turn.spec.md` next to TURN-B2, B3 or B4, which `question-recording.spec.md` now defines; the ids resolve and the records stay as they are
- STOP-B2 leaves out the task's replacement `ow`→`ov`: every `w` is already `v` when its turn comes, so it never applies
- The level of a scrap is the root mean square of the samples from the first audio of the turn to where speech was over
- Likeness by sound changes only which names are offered; the stop taken as clearly closest is still decided by spelling alone (TTOOL-B1)
- `homespeaker voice-check` gets no line on speech recognition (triage A2)

## Inferred behaviours

- QREC-B1: tested (`tests/test_detector.py`, lines 64-73 and 207-213) and read (`src/homespeaker/voice/detector.py`, lines 180-232)
- TURN-B41: its part on `voice-check` comes from triage A2 and HAND-B6; the task names `ask` and the Telegram bot

## Open questions

- None

## Left to the plan

- The names of the two `eval` options (U3)
- Whether a run of another case file writes over `evals/reports/latest.json`, the golden cases' report (U4; `src/homespeaker/agent_evaluation.py`, line 27)
- The order of the two lines (U5): the new one before the hand-over line keeps HAND-AC2 true, and `eval` sends them as the gateway does (AEV-B24)
- From where the recorder's wall-clock guards count after a scrap (U6); the 15 seconds of TURN-B3 are the question's own, as the gateway listens on as if no speech had come (QREC-B3). `Recorder.start_over` would restart the 5 second wait, against QREC-B3, and drops waiting audio; the last moment of speech is not kept today (`src/homespeaker/voice/detector.py`, lines 151-178 and 208-232)
- The order of names of equal likeness, and the share of consonants when a name has none (U7; `difflib` gives 1.0 for two empty texts)
- A scrap must not end the recording as the end of a question does, because the device is then told to stop sending (`src/homespeaker/gateway/turn.py`, lines 354-360)
- A scrap after which the audio ends, with no end pause heard, is not transcribed either (`src/homespeaker/voice/detector.py`, lines 237-240)
- Only the first turn after the report follows an interruption: a `say` turn, a follow-up turn or a lost connection in between ends that (`src/homespeaker/gateway/service.py`, lines 124-155 and 179-185)
- The report can arrive while the gateway holds no turn, or during a `say` turn; the next turn on the wake word still follows an interruption (`service.py`, lines 168-171 and 235-241)
- AEV-B8's fingerprint has to cover the added lines; today it is made of the instructions file alone (`src/homespeaker/cli.py`, lines 139-147)
- A named case file that cannot be loaded: today's exit for a bad golden file is the obvious answer (`src/homespeaker/cli.py`, lines 129-133)
- `--compare` with a report of another case file, or of a run without the lines
- Names only like stops and names contained in several need different words; today only empty `likenesses` tells them apart, and the clearly-closest test reads the offered list in spelling order, so it needs its own values once the offered list ranks by sound too (`src/homespeaker/trams/tool.py`, lines 86-99 and 131-153; `src/homespeaker/trams/stops.py`, lines 54-88)
- The tool's description tells the model to ask which of `stop_names` is meant; for a name that is clearly another place it must not contradict TTOOL-B9 (`src/homespeaker/trams/tool.py`, lines 76-81)
- A run of `trams next` on an unknown name stays within TRAM-B31's 500 milliseconds with the likeness by sound added
- No setting switches off the new line, the new likeness or the scrap rule; the task asks for none

## Reach

- `src/homespeaker/gateway/service.py` (lines 124-185, 235-241): starts every turn and receives `barge_in`
- `src/homespeaker/voice/stages.py` (lines 42-102): `answer` passes the instruction lines of the gateway's askings and of `voice-check`
- `src/homespeaker/gateway/hand_over.py` (lines 73-108): makes the second asking with no line; another task changes this file
- `src/homespeaker/voice/check.py` (line 90): `voice-check` has its question answered with no line
- `src/homespeaker/agent.py` (lines 128-131): joins the instructions file, the added lines and the follow-up instruction
- `src/homespeaker/fixed_trams.py` (line 65): the evaluation's tram answers use the same name matching
- `src/homespeaker/trams/board.py` (lines 88-96): the departure board calls the name matching
- `src/homespeaker/cli.py` (lines 358-390): `trams next` prints the offered names
- `tests/test_trams_stops.py` (lines 72-94, 120-190): the five containing names, place names that get no offer today, the limits of 0.7 and five
- `tests/test_trams_tool.py` (lines 361-422): the words of a result with `stop_names` and of the tool's description
- `tests/test_trams_cli.py` (lines 121-153): the names that `trams next` prints
- `tests/test_golden_cases.py` (lines 151-204): the cases of unknown stops run against the fixed data
- `tests/test_gateway_follow_up.py` (lines 456-476): asserts the whole instructions of spoken turns
- `tests/test_gateway_hand_over.py` (lines 191, 361-364, 402-404): the instructions of the first and second asking

## Reading list

- `docs/tasks/clearer-hearing.task.md` (lines 7-83): the line word for word, the likeness rule, the scrap, the measurements, the limits (what stays unchanged, small changes to `turn.py`) and the criteria
- `docs/specs/question-recording.spec.md` (QREC-B1 to QREC-B4, TURN-B2, TURN-B4): the recording and the scrap
- `docs/specs/voice-turn.spec.md` (TURN-B40, TURN-B41): the line on speech recognition
- `docs/specs/voice-hand-over.spec.md` (HAND-B5, HAND-B6, HAND-B15, HAND-AC2): the other line and the second asking
- `docs/specs/stop-names.spec.md` (TRAM-B4, TRAM-B41, STOP-B1 to STOP-B3): the names offered
- `docs/specs/tram-departures-tool.spec.md` (AGT-B31, TTOOL-B1, TTOOL-B3, TTOOL-B9): the tool's words and the stop it takes
- `docs/specs/agent-evaluation.spec.md` (AEV-B1, AEV-B8, AEV-B22, AEV-B24, AEV-B25): the `eval` options and the README
- `src/homespeaker/hand_over_tool.py` (lines 9-26): today's instruction line, written next to its tool
- `src/homespeaker/gateway/turn.py` (lines 125-216, 354-360, 549-629): the turn, its recorder stage and the agent stage that passes the lines
- `src/homespeaker/voice/detector.py` (lines 19-30, 151-240): the recorder, its waits and its lead
- `src/homespeaker/voice/audio.py` (lines 31-37): `rms`, for the level
- `src/homespeaker/gateway/service.py` (lines 124-185): where a turn starts and an interruption is reported
- `src/homespeaker/trams/stops.py` (lines 9-88): folding, likeness and the offered names
- `src/homespeaker/trams/tool.py` (lines 25-56, 66-99, 131-153): the words, the description and the clearly closest stop
- `src/homespeaker/agent_evaluation.py` (lines 26-76): the two paths and the answer function without lines
- `src/homespeaker/cli.py` (lines 93-162, 358-410): `eval`, `trams next` and their options
- `src/homespeaker/agent.py` (lines 43-53, 128-131): how the instructions are joined
- `evals/README.md` (lines 123-182): where running cases and keeping reports is described
- `tests/test_detector.py` (lines 55-75, 124-146, 187-229): how the recorder is tested
- `tests/fake_speech.py` (lines 63-85): the fake speech detector
