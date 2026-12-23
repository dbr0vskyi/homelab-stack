# Hand-off: talking-on

## Problem

Every question to the speaker needs "Hey Jarvis", so nobody can hold a conversation with it. After an answer the speaker is to listen again for a few seconds without the wake word, turn by turn, without answering or keeping speech that was not meant for it. The change spans the gateway, the firmware, the agent's instructions, three settings, the privacy statements and the speaker guide.

## Gaps closed

- G1: `docs/adr/voice-connection-with-follow-up-turns.adr.md` replaces the record on the speaker connection; `docs/specs/voice-gateway.spec.md` names the new record, and SPK-B2 states when sound leaves the device
- G2: `docs/specs/follow-up-turn.spec.md` (FUP-B1 to FUP-B6); GATE-B13 in `docs/specs/voice-gateway.spec.md`; TURN-B5 in `docs/specs/voice-turn.spec.md`
- G3: `docs/specs/speaker-voice.spec.md` (SPK-B28 to SPK-B31, SPK-B33); TURN-B14; FUP-B10. F12 of `docs/research/esphome-voice-connection.rsrch.md` says why ESPHome's own `continue_conversation` does not fit
- G4: `docs/specs/speaker-voice.spec.md` (Purpose, SPK-B2, SPK-B3, SPK-B14, SPK-B19, SPK-B32)
- G9: `docs/specs/follow-up-turn.spec.md` (FUP-B7, FUP-B8, FUP-B11, FUP-B12); JRN-B2 in `docs/specs/question-journal.spec.md`
- G11: FUP-B13 to FUP-B15; TURN-B20, TURN-B21; CFG-B8 in `docs/specs/settings.spec.md`; `docs/research/library-log-lines-that-quote-a-transcript.rsrch.md` says which DEBUG lines quote a transcript
- G16: `docs/specs/text-agent.spec.md` (AGT-B5, AGT-B6, AGT-B43, AGT-B44); FUP-B9
- G18: `docs/specs/settings.spec.md` (CFG-B11, CFG-B12); GATE-B26
- G21: `docs/specs/voice-gateway.spec.md` (GATE-B23 to GATE-B25)
- G23: `docs/specs/speaker-setup.spec.md` (SPS-B19 to SPS-B23)

## Uncertainties closed

- U1: Owner: a. A `say` text that arrives in the pause is spoken and the follow-up turn is dropped (SPK-B30, GATE-B10)
- U2: Owner: a. A follow-up turn's words are logged and traced only once the model has answered with words or called a tool; the kind of a failure is logged and journalled (FUP-B11 to FUP-B14, JRN-B2)
- U3: Owner: b. In a turn of the wake word the word of silence is not spoken or remembered and no follow-up turn comes; the turn is traced and journalled (FUP-B2, FUP-B8)
- U4: Owner: a. FUP-B8
- U5: Owner: a. FUP-B7
- U6: Owner: b. CFG-B12, FUP-B4
- U7: Owner: a. SPK-B33

## Changed documents

- `docs/specs/follow-up-turn.spec.md`: new, the gateway's rules of a follow-up turn
- `docs/specs/speaker-voice.spec.md`: Purpose; SPK-B2, B3, B8, B14, B19 changed; SPK-B28 to B33 new
- `docs/specs/voice-turn.spec.md`: Purpose; TURN-B5, B6, B12, B14, B20, B21
- `docs/specs/voice-gateway.spec.md`: Purpose; GATE-B10, B13 changed; GATE-B23 to B26 new
- `docs/specs/text-agent.spec.md`: AGT-B5, B6 changed; AGT-B43, B44 new
- `docs/specs/settings.spec.md`: Purpose; `## Depends on` new; CFG-B8 and CFG-AC8 changed; CFG-B11, B12 new
- `docs/specs/question-journal.spec.md`: JRN-B2
- `docs/specs/speaker-setup.spec.md`: Purpose; SPS-B19 to B23 new
- `docs/specs/overview.spec.md`: Purpose names the new spec
- `docs/adr/voice-connection-with-follow-up-turns.adr.md`: new; it replaces the record on the speaker connection, which stays as it was
- `docs/research/library-log-lines-that-quote-a-transcript.rsrch.md`: new
- `docs/research/esphome-voice-connection.rsrch.md`: finding F12 and conclusion 7

## Decisions

- G1: answered a. The record is replaced by one that restates what still holds and says what changes
- U1: answered a
- U2: answered a
- U3: answered b
- U4: answered a
- U5: answered a
- U6: answered b
- U7: answered a
- The follow-up rules have a spec of their own, as `voice-turn.spec.md` is near its size limit
- The names `listen`, `pause_ms`, `follow-up` and `wake_word_in_follow_up` are fixed in the record and the specs, as gateway and firmware must agree on them
- CFG-B8 excepts every DEBUG line of the agent's turn on a follow-up question that was not meant for the speaker, lines that quote nothing included, as telling the quoting lines of a library apart would be fragile

## Inferred behaviours

- CFG-B8, the exception: read in `src/homespeaker/logs.py` (lines 75-148) and `src/homespeaker/gateway/turn.py` (lines 246-255, 281-287, 501-510), tested in `tests/test_logs.py` (lines 102-150); criterion 6 asks only that the words are in no log
- FUP-B15: line 37 of `docs/tasks/talking-on.task.md`; no criterion asks for it
- GATE-B13, the follow-up turn nobody asked for: line 19 of the task file
- SPK-B29, a call outside a turn: line 17 of the task file; criterion 2 asks for the rest
- SPK-B8, the 30 seconds starting again at the wake word: follows from "the full times" of criterion 8
- GATE-B23: read and tested, `src/homespeaker/gateway/connection.py` (lines 66-72), `tests/test_gateway_connection.py` (lines 233-248)
- GATE-B24: the same sources for `barge_in` and `speak`; the device without `listen` is criterion 1 and line 18 of the task file
- GATE-B25: tested, `tests/test_say.py` (lines 153-175, 212-236); `src/homespeaker/gateway/say.py` (lines 199-201), `src/homespeaker/gateway/service.py` (lines 169-170)
- GATE-B26, the variables besides the three follow-up settings: `docker-compose.yml` (lines 255-263), `tests/test_gateway_compose.py` (lines 131-134)

## Open questions

- A follow-up turn whose reply is refused, cut off or without words, with no tool called, makes the speaker say that it could not finish (TURN-B6, AGT-B35), although nothing shows the speech was meant for it; its words are not logged or traced (FUP-B13, FUP-B14). Options: a) speak it, as in other turns; b) end without a sound, as a failure does (FUP-B11). Until answered: a

## Left to the plan

- U9: the window bounds the start of speech, which the detector reports a little later. The recorder's wall-clock guards of 6 s and 22 s (`src/homespeaker/voice/detector.py`, lines 22-26) must follow a window of up to 15 s
- U10: the names are those of SPK-B28 and SPK-B31
- U11: `run_turn` reports tool calls only when it returns, and FUP-B11 needs to know of one while the agent still runs
- A window near 15 s with 15 s of speech reaches the speaker's 30 seconds (SPK-B8) as the recording ends
- In a follow-up turn the DEBUG lines of the transcript and the answer, the Claude client's request log and the trace must wait until the outcome is known (FUP-B13, FUP-B14). The other DEBUG lines of the agent's turn may wait and be dropped with them (CFG-B8), which is what `src/homespeaker/logs.py` does, so CFG-B8 asks for no code change; the plan's R11 and the test at `tests/test_logs.py` (line 102) do not name CFG-B8 or CFG-AC8
- A call of `listen` that fails must not fail the turn that was answered
- A follow-up turn that was asked for and never starts (mute, wake word, `say`) must leave no expectation behind in the gateway
- On a takeover, audio that arrived before the report and is still queued is dropped too; a report after the recording has ended changes nothing
- `speech_playing` is set by a 100 ms tick (`firmware/speaker.yaml`, lines 640-654), so `listen` can arrive before it is set for a very short answer
- The ring shows listening for every recording that is not `say` (`firmware/speaker.yaml`, line 536), and mute treats it so: the firmware needs to tell a follow-up turn apart
- After mute and unmute in a follow-up turn, no behaviour names the ring's look (it is not follow-up listening, SPK-B32), and "Hey Jarvis" does nothing until that turn has ended (SPK-B1, SPK-B31)
- Suggested look for follow-up listening: the blue of listening with a slow pulse
- The follow-up instruction should be the tried wording, lines 41-42 of the task file; the fingerprint of `homespeaker eval` covers only `instructions.md`
- `tests/test_speaker_voice.py` (lines 339-347) asserts that only the wake word and `speak` start a turn

## Reach

- `src/homespeaker/gateway/service.py` (lines 110-208): starts a turn by its phrase, ends it on `barge_in` of type `wake_word`, a lost connection and `say`
- `src/homespeaker/gateway/connection.py` (lines 37-78): finds the `speak` action and the `barge_in` event at connecting and passes event types on
- `src/homespeaker/gateway/say.py` (lines 195-244): connects to the speaker itself with the same controls and ends on any `barge_in` type
- `src/homespeaker/voice/stages.py` (lines 42-86): the answering stage, also called by `src/homespeaker/telegram/brain.py` (line 58) and `src/homespeaker/voice/check.py` (line 90)
- `src/homespeaker/agent_evaluation.py` (lines 37-45) and `src/homespeaker/cli.py` (lines 72-77): call `run_turn`
- `src/homespeaker/journal.py` (lines 58-98): writes the entry of a turn
- `src/homespeaker/logs.py` (lines 75-194): holds back the DEBUG lines of one question and sets up logging, the libraries' lines included
## Reading list

- `docs/specs/follow-up-turn.spec.md` (FUP-B1 to FUP-B15): the gateway's rules
- `docs/specs/speaker-voice.spec.md` (SPK-B2, B3, B8, B14, B19, B28 to B33): the firmware's rules
- `docs/adr/voice-connection-with-follow-up-turns.adr.md` (lines 48-60): the contract between gateway and firmware
- `docs/specs/voice-turn.spec.md` (TURN-B5, B6, B12, B14, B20, B21): the changed rules of a turn
- `docs/specs/voice-gateway.spec.md` (GATE-B10, B13, B23 to B26): `say`, unasked turns, older devices, Compose
- `docs/specs/text-agent.spec.md` (AGT-B5, B6, B43, B44): the instructions
- `docs/specs/settings.spec.md` (CFG-B8, CFG-AC8, CFG-B11, CFG-B12): what the log level writes, and the three settings
- `src/homespeaker/logs.py` (lines 75-167): where DEBUG lines are held, written or dropped
- `tests/test_logs.py` (lines 102-150): the test of the held lines, lines that quote nothing included
- `docs/specs/speaker-setup.spec.md` (SPS-B19 to B23): what the guide says
- `docs/research/library-log-lines-that-quote-a-transcript.rsrch.md` (F1 to F5): the log lines to hold back
- `docs/research/esphome-voice-connection.rsrch.md` (F12): how the device goes on by itself
- `docs/tasks/talking-on.task.md` (lines 13-21, 39-54, 66-80): suggested mechanism, tried wording, settings and limits
- `firmware/speaker.yaml` (lines 82-106, 340-505, 536, 640-678): `speak`, wake word, events, scripts, ring, tick
- `src/homespeaker/gateway/turn.py` (lines 66, 119-293, 458-523): time limit, journal and trace, stages, log lines and where they are held
- `src/homespeaker/gateway/service.py` (lines 105-208): where a turn starts and ends
- `src/homespeaker/voice/detector.py` (lines 19-36, 113-185): recording limits and guards
- `src/homespeaker/agent.py` (lines 77-201): instructions, tool rounds, what a turn returns
- `src/homespeaker/settings.py` (lines 104-187): the settings' fields and checks
- `docker-compose.yml` (lines 254-263) and `.env.example` (lines 46-79): the settings' other places
- `docs/speaker-guide.md` (lines 103-137): use, buttons and ring table
- `docs/setup-guide.md` (lines 63-91): the settings table
- `tests/fake_device.py` (lines 69-231, 296-361): the device and rig the gateway tests use
- `tests/test_gateway_turn.py` (lines 35-105): the pattern of a turn test
- `tests/test_speaker_voice.py` (lines 339-347, 636-722): the firmware's turn-start and ring tests
- `tests/test_gateway_privacy.py` (lines 28-90): what may be written or logged
- `tests/test_speaker_setup.py` (lines 48-62, 184-219): how the guide is tested
