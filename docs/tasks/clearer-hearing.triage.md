# Triage: clearer-hearing

## Task

Source: `docs/tasks/clearer-hearing.task.md`. The speaker copes with what it hears wrongly: an added instruction line for misheard questions, stop names offered by likeness of spelling or sound, and a scrap of sound after an interruption no longer taken for a question. The task's sections 1 to 3 hold the exact wording of the line, the rule for likeness by sound and the measurements; they are part of the task and are not repeated here.

## Acceptance criteria

1. Every spoken turn, a follow-up turn included, gives the agent the line above, word for word, beside today's line; `homespeaker ask` and the Telegram bot do not.
2. `homespeaker eval` can run another case file, and can add the lines of a spoken turn; without these options it does what it does today. `evals/README.md` says how to run `evals/misheard.yaml`.
3. For a name that no stop name contains, and for which the tool takes no stop, its result holds the up to 3 stop names that are most alike by spelling or by sound with a likeness of 0.55 or more, the most alike first, and no departure. It tells the agent to say that no stop has the name and to ask whether one of these is meant.
4. A name with no stop name that alike gives today's words, and every name that selects a stop or is taken for the clearly closest one today gives the same stop as before.
5. In a turn that follows an interruption, speech that is over less than 0.28 s after the turn's first sound is not transcribed, not answered, not noted and not in the conversation, and the turn goes on listening: speech that begins later within the 5 seconds is recorded from its first word, and without it the turn ends as a turn without speech.
6. In every other turn, and for speech that ends 0.28 s or later, nothing changes.
7. A dropped scrap writes one DEBUG line with the time its speech ended and its level, and no word.

"The line above" of criterion 1 is, as one string, the quotation in section 1 of the task file.

## Intent

- Goal: the speaker answers what the person meant, or asks, when speech is heard wrongly: a misheard question, an unclear stop name, or a scrap of sound after "Hey Jarvis"
- In scope: the second instruction line of spoken turns; `homespeaker eval` options for another case file and the lines of a spoken turn, and `evals/README.md`; the stop names offered for a name like no single stop, by `homespeaker trams next` and the tram tool, with the tool's words; dropping a scrap after an interruption and its DEBUG line
- Out of scope: any change to `evals/golden.yaml`, `evals/misheard.yaml`, `tests/test_trams_speed.py`, `src/homespeaker/telegram/`, `src/homespeaker/brain/`, `src/homespeaker/tracing.py` or the firmware; `settle` in `src/homespeaker/gateway/turn.py` and `src/homespeaker/gateway/hand_over.py` (another task changes them; other changes to `turn.py` stay small); which name selects a stop and which stop is taken as clearly closest; what a name contained in several stop names gives; finding out whether the scrap is the wake word or a rest of the answer; running the measurement with the real model (the operator does it); a new dependency; names of networks, hosts, users or people, or hints at the home's place (examples of stops are those the documents already use)
- Assumptions:
  - A1: "the lines of a spoken turn" that `eval` can add are both lines, the hand-over line and the new one, and nothing else of a follow-up turn. If wrong: the operator's measurement is repeated with other instructions and the option's behaviour is rewritten
  - A2: `homespeaker voice-check` is not a spoken turn (the Purpose of `voice-turn.spec.md` counts a turn from the device's start), so it does not get the new line. If wrong: the line's behaviour and one scenario are reworded
  - A3: a turn follows an interruption when the device starts it on the wake word after it reported `barge_in` with `wake_word` (SPK-B10, SPK-B11), whatever was playing (an answer, `Let me check.`, a `say` text) and also when the gateway had already ended the old turn. A wake word that takes over a follow-up turn (FUP-B10) and a start without that report are no interruption. If wrong: the scrap is dropped in too few or too many turns (criteria 5 and 6)
  - A4: the turn's first sound is the first audio the gateway receives in that turn, and speech is over at the last moment the detector reports speech, as in the task's method. If wrong: the 0.28 s limit is measured from other points and drops real words or keeps scraps
  - A5: "consonants" in the likeness by sound are the letters of the replaced name other than `a`, `e`, `i`, `o`, `u`. If wrong: the measured 123 of 148 is not reached

## Existing documents

- `docs/specs/voice-turn.spec.md`: the recording of a turn, the end pause (TURN-B2), 15 seconds of speech (TURN-B3), a turn without words (TURN-B4), what is logged, traced and remembered (TURN-B18, B20, B22, B33); nothing about instruction lines or a scrap
- `docs/specs/voice-hand-over.spec.md`: the hand-over line of a spoken question (HAND-B5, HAND-AC2 "end with that line"), `ask` and `voice-check` send none (HAND-B6), the second asking without "the gateway's line" (HAND-B15)
- `docs/specs/text-agent.spec.md`: a calling program adds lines to a turn's instructions, after the file's text and before the follow-up instruction (AGT-B5, AGT-B60)
- `docs/specs/agent-evaluation.spec.md`: `eval` runs the golden cases with the instructions of `ask` (AEV-B1, AEV-B22), writes a JSON report (AEV-B7) with a fingerprint of the instructions (AEV-B8); no option for a case file or spoken lines
- `docs/specs/evaluation.spec.md`: the format of a case file and its checks, which `evals/misheard.yaml` uses
- `docs/specs/tram-departures.spec.md`: names offered by `trams next` (TRAM-B4), likeness by spelling (TRAM-B40), similar from 0.7 (TRAM-B41); nothing about sound
- `docs/specs/tram-departures-tool.spec.md`: the tool offers up to 5 names (AGT-B31), takes the clearly closest stop (TTOOL-B1), says a name like no stop is unknown (TTOOL-B3)
- `docs/specs/speaker-voice.spec.md`: the wake word stops a playback, reports it and starts a new turn (SPK-B9 to SPK-B11); in a follow-up turn it reports another type (SPK-B31)
- `docs/specs/follow-up-turn.spec.md`: the wait and take-over of a follow-up turn (FUP-B6, FUP-B10)
- `docs/adr/silero-vad-detects-the-end-of-speech.adr.md`: the gateway's detector sets its own end pause; no criterion contradicts it
- `docs/adr/voice-connection-with-follow-up-turns.adr.md`: the events of an interruption; no criterion contradicts it
- `evals/README.md`: how case files are written and run from Python; says nothing about `misheard.yaml`

## Uncertainties

- U1 data: the recorder keeps about a second of audio from before speech. May the recording of a question said shortly after a scrap hold the scrap's sound, or does "forgets it" (task, section 3) leave it out? Shapes what the behaviour says the recording holds, and whether the scrap can still be transcribed (criterion 5). Route: code
- U2 actors: does the second asking of a spoken question, when the brain cannot be reached (HAND-B15, "with neither the hand-over tool nor the gateway's line"), carry the new line? Criterion 1 says every spoken turn. Shapes HAND-B15 and the new line's behaviour. Route: docs
- U3 names: what are the `eval` options for another case file and for the lines of a spoken turn called? Detail of the behaviour of criterion 2. Route: plan
- U4 side effects: a run of another case file would write over `evals/reports/latest.json`, the report of the golden cases. Does it keep that path? Detail: criterion 2 only fixes what happens without the options. Route: plan
- U5 data: in which order do the two lines of a spoken turn stand? HAND-AC2 says the instructions end with the hand-over line, so the new line before it leaves HAND-AC2 true. Detail of the order. Route: plan
- U6 limits: from where do the 15 seconds of speech (TURN-B3) and the recorder's wall-clock guards count after a dropped scrap? Detail: criterion 5 asks that the later question is recorded from its first word. Route: plan
- U7 failures: in which order do names of equal likeness stand, and what is the likeness of consonants when a name has none? Detail of the ranking. Route: plan

## Gaps

- G1 spec update: the instruction lines a spoken turn gives the agent; the line about speech recognition is new. Owner `docs/specs/voice-turn.spec.md`, with HAND-B5 and HAND-B15 of `docs/specs/voice-hand-over.spec.md` stating the hand-over line only. Searched `docs/specs/` for "line to the instructions", "instructions of", "speech recognition": only the hand-over line and the follow-up instruction. Findable
- G2 spec gap: likeness of a stop name by sound (the replacements, the share with consonants, the higher of the two likenesses). Owner `docs/specs/tram-departures.spec.md`, which states likeness by spelling (TRAM-B40). Searched `docs/specs/` for "likeness", "similar", "sound": nothing about sound. Findable
- G3 spec update: which stop names are offered for a name that no stop name contains: likeness 0.55 and up to 3, where TRAM-B4 and TRAM-B41 (TRAM-AC6, TRAM-AC54) say 0.7 and up to 5; names that contain the text stay at up to 5. Owner `docs/specs/tram-departures.spec.md`. Findable
- G4 spec update: what the tram tool's result says for a name with similar stop names and none taken: no stop has the name, ask whether one is meant, or for clearly another place only that no tram stop has it; and "similar" in TTOOL-B3. Owner `docs/specs/tram-departures-tool.spec.md` (AGT-B31, TTOOL-B3, AGT-AC30, TTOOL-AC2). Findable
- G5 existing behaviour: the stop taken as clearly closest stays decided by likeness of spelling alone, and must not follow the new ranking of offered names. Owner `docs/specs/tram-departures-tool.spec.md`. Covered by TTOOL-B1 and TTOOL-AC1
- G6 spec gap: speech that is over less than 0.28 s after the first sound of a turn that follows an interruption is no question: the turn goes on listening, and the end pause (TURN-B2) does not end it. Owner `docs/specs/voice-turn.spec.md`. Searched `docs/specs/` for "interrupt", "barge", "scrap", "end pause": the report and the new turn (SPK-B10, SPK-B11), nothing about what that turn drops. Findable
- G7 existing behaviour: a recording keeps up to 1 second of audio from before the speech began (`src/homespeaker/voice/detector.py`, `LEAD_SECONDS`), so that the first word is whole. Owner `docs/specs/voice-turn.spec.md`. Searched `docs/specs/` for "before the speech", "first word", "lead": no behaviour states it. Findable
- G8 spec gap: the DEBUG line of a dropped scrap, with the time its speech ended and its level and no word. Owner `docs/specs/voice-turn.spec.md`, which states what is logged (TURN-B18, TURN-B20). Searched `docs/specs/` for "scrap", "dropped", "level": only the level of a follow-up recording (FUP-B15). Findable
- G9 spec update: `eval` with another case file and with the lines of a spoken turn, and the README that says how to run `evals/misheard.yaml`. Owner `docs/specs/agent-evaluation.spec.md`, whose AEV-B1, AEV-B22 and "every golden case" behaviours speak only of the golden file and the instructions of `ask`. Searched it for "case file", "option": only `--compare`. Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
