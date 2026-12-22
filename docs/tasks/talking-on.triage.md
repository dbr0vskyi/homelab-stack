# Triage: talking-on

## Task

Source: `docs/tasks/talking-on.task.md`. After an answer the speaker listens again for a few seconds without "Hey Jarvis" and goes on turn by turn while someone talks to it. The task also gives the mechanism it suggests (an API action `listen`, a wake-word event during a follow-up turn), the word of silence and the added instructions that were tried with the real model, three settings, the privacy text and limits on what may be touched. The later steps read the task file for that detail.

## Acceptance criteria

1. After an answer to a voice turn of the wake word or a follow-up turn has been sent to its end, the gateway asks the device once to listen again, with the pause of the setting. It does not after `say`, a failed turn, the apology, the "could not finish" sentence, a turn without words, an answer that was cut short, with the mode turned off, or on a device without the action.
2. The device starts the follow-up turn only when the answer has been played to its end and the pause is over. It does not when it is muted, has lost the gateway or was interrupted, when no answer was played, or after a `say` turn; and it starts at most one for each answer.
3. A follow-up turn without speech ends within the seconds of the setting, with no sound, and the speaker then waits for "Hey Jarvis". Words made up from noise end it in the same way.
4. A question in a follow-up turn is answered with the earlier exchanges of the conversation, is remembered as every other, and is followed by the next follow-up turn, up to the number of the setting; "Hey Jarvis" starts the count again.
5. A transcript that holds only words of ending ends the conversation without a sound, a call to the model or a further follow-up turn. "No" and a sentence that holds such a word among others are answered.
6. When the model says that a follow-up message is not meant for it, nothing is spoken, no further follow-up turn starts, and its words are in no log at any level, no trace and not in the conversation. The tokens are in the journal.
7. A follow-up turn that fails or runs out of time before the model has answered or called a tool ends without a sound; the failure is logged and in the journal. After a tool call it ends with the apology, as other turns do.
8. "Hey Jarvis" during a playing answer interrupts it as today. During a follow-up turn that records, what is said after it is recorded from its beginning with the full times and answered like a question after the wake word.
9. Mute wins: pressed at any moment of the pause or of the follow-up turn, nothing that the microphones hear leaves the device after it.
10. The ring shows a follow-up turn that records with a look that no other state has, and only then.
11. No sound of the microphones leaves the device except in a voice turn of the wake word or a follow-up turn; the specs and the decision record say so, and what of it goes to Claude, and no document still promises more.
12. The three settings have the defaults and limits above, a wrong value is refused at the start like that of other settings, and Docker Compose passes them to the gateway.
13. The model is told of the follow-up only in follow-up turns, and the instructions hold the wording for a talk that was measured above.
14. The speaker guide says how the mode works, how to end a conversation and turn the mode off, what goes to Claude, and what is not kept.

## Intent

- Goal: a person can hold a conversation with the speaker without saying "Hey Jarvis" before each sentence, without the speaker answering a television or people talking to each other, and without keeping what was not meant for it
- In scope: the follow-up turn (gateway and firmware), "Hey Jarvis" during a follow-up turn that records, the ring's look for it, the rules for who is spoken to (window, noise, words of ending, the model's silence, the turn limit), silent failure of a follow-up turn, longer answers for a talk, the three settings and their passing through Compose, the privacy statements in specs and a decision record, the speaker guide
- Out of scope: deciding by the level of speech (it is only logged); changing `src/homespeaker/tracing.py`, `src/homespeaker/telegram/`, `src/homespeaker/trams/` or `evals/golden.yaml`; changing the signatures in `gateway/control.py` or `Exchange.question` and `Exchange.answer`; flashing, playing sound or claiming a measurement in the room; a new dependency; taking a wake word during a turn that has stopped recording and is waiting for the model; a follow-up turn after `say`
- Assumptions:
  - A1: a follow-up turn that "Hey Jarvis" takes over counts as a turn of the wake word in every rule: no added instruction, no words of ending, apology on failure, the count starts again. Confirmed by the operator. If wrong: the rules of G3 and G4 are rewritten
  - A2: an answer "cut short" in criterion 1 is one cut short by anything: the wake word, a lost connection or a stop request. Confirmed by the operator. If wrong: one scenario of the gateway's asking changes
  - A3: the decision to remember a cut-short answer whole (`docs/adr/cut-short-answers-are-remembered-whole.adr.md`) stays, although answers of 50 words meet its "Revisit when" line. Confirmed by the operator. If wrong: more unheard text is remembered, and a new record and TURN-B32 change
  - A4: "for the seconds of the setting" in the privacy text bounds the wait for speech only; a question then records as long as any other, and with a hung gateway until the speaker's 30 second limit (SPK-B8), which is enough: the firmware gets no limit of its own for a follow-up turn. Confirmed by the operator. If wrong: the firmware needs a time limit of its own for a follow-up turn
  - A5: the device's rule bounds `listen` to once per turn and lets a follow-up turn earn the next one; the number of turns is bounded by the gateway only. Confirmed by the operator. If wrong: the firmware needs its own count
  - A6: a follow-up turn that ends on words of ending or without words is not traced and adds no journal entry, as no model was asked (TURN-B22, JRN-B2). Confirmed by the operator. If wrong: the journal and trace rules gain a case

## Existing documents

- `docs/specs/speaker-voice.spec.md`: wake word, what audio leaves the device, `speak`, `barge_in`, the seven ring states, mute, the 30 second limit
- `docs/specs/voice-turn.spec.md`: recording, the no-speech time, the apology, logging and tracing of words, noise words, what is remembered (TURN-B30 with TURN-AC30: earlier exchanges are given to every question asked on the device; TURN-B31 with TURN-AC32: every turn is remembered; both already hold for a follow-up question)
- `docs/specs/voice-gateway.spec.md`: the gateway, `say`, the unasked `say` turn, the Compose service
- `docs/specs/text-agent.spec.md`: the instructions, the 25 word limit, earlier exchanges, traces
- `docs/specs/conversation-memory.spec.md`: exchanges and the quiet time; the task changes none of it
- `docs/specs/settings.spec.md`: settings, defaults, refusal of a wrong value, the log level
- `docs/specs/question-journal.spec.md`: one entry for a spoken turn that asked the agent or failed
- `docs/specs/speaker-setup.spec.md`: owns what the speaker guide says about setup
- `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`: the contract with the firmware (one event entity, one action `speak`), constraint C2 "before the wake word no audio leaves the device"
- `docs/adr/cut-short-answers-are-remembered-whole.adr.md`: what of an interrupted answer is remembered
- `docs/speaker-guide.md`: use of the speaker and the ring's table; says nothing of follow-up

## Uncertainties

- U1 actors: what happens to the awaited follow-up turn when `say` arrives during the pause, when no turn runs on the device? Shapes the rules for `say` and for dropping a follow-up. Route: owner
- U2 data: a follow-up turn fails, runs out of time or is ended (stop request, lost connection, mute) before it is known whether it was meant for the speaker, and the agent may finish afterwards. May its transcript be logged or traced, as TURN-B20 and TURN-B21 do today? Shapes the logging and tracing rules. Route: owner
- U3 side effects: in a turn of the wake word the model writes the word of silence. It is not spoken; is the turn otherwise handled as usual (traced, journalled) and is a follow-up turn still asked for? Shapes the rule for the word of silence. Route: owner
- U4 terms: which answer counts as the word of silence (letter case, other punctuation, quotes, more words around it)? Shapes criterion 6 and the word-of-silence rule. Route: owner
- U5 terms: which transcripts "hold only words of ending": the exact list, whether "okay" alone ends, and how case and punctuation count? Shapes the ending rule of criterion 5. Route: owner
- U6 limits: what is a wrong value beyond the one limit given (0 to 15 seconds): the range of the pause and of the number of turns, whether 0 turns is allowed, whether seconds may be a fraction? Shapes the settings behaviours of criterion 12. Route: owner
- U7 failures: criterion 9 says nothing leaves "after" the mute press; if mute is pressed and released within the same follow-up turn, does sound go again, as SPK-B24 allows today ("until they are unmuted")? Shapes the mute rule. Route: owner
- U9 limits: criterion 3's "within the seconds of the setting": is it counted as the start of speech, with the detector reporting it a little later, as for TURN-B4? Detail of the recorder. Route: plan
- U10 names: the names of the new API action, its argument, the new event type and the follow-up phrase (the task suggests `listen`, `follow-up`). Detail that the gateway and firmware of this run agree on. Route: plan
- U11 dependencies: how does the gateway learn that a tool was called while the agent's turn still runs, when the deadline passes? Detail of how criterion 7 is met. Route: plan

## Gaps

- G1 decision needed: criterion 11 against `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`, whose constraint C2 and rationale say that no sound the microphones hear leaves the device without a wake word, and whose contract holds one action and one `barge_in` type. No other record replaces it. The owner changes the promise on purpose: a new record replaces this one, restates what still holds and says honestly what changes. Owner decision
- G2 spec gap: the gateway's side of a follow-up turn. (1) It asks the device to listen again: when it does and when not; searched `docs/specs/` for "listen", "follow-up", "again": nothing. (2) The limit on follow-up answers in a row and its reset by the wake word; searched for "in a row", "follow-up": nothing. (3) The recording of a follow-up turn: it is a question, its wait for speech is the setting, and it ends silently without speech or words; TURN-B1 and TURN-B4 speak of the wake word only. (4) A follow-up turn that the gateway did not ask for ends unanswered; GATE-B13 in `docs/specs/voice-gateway.spec.md` covers `say` turns only. Owner spec `docs/specs/voice-turn.spec.md`, with (4) beside GATE-B13. Findable
- G3 existing behaviour: how voice turns start on the speaker and what the wake word does during one. (1) The speaker starts a turn on the gateway's request after an answer: the pause, when it refuses or drops it, once per answer; SPK-B12 and SPK-B13 cover `speak` only. (2) Today the speaker ignores the wake word while a voice turn runs and plays nothing (`firmware/speaker.yaml`, `on_wake_word_detected`); SPK-B1 states only when a turn starts. (3) The wake word during a follow-up turn that records: SPK-B1, SPK-B9 and SPK-B10 report one only when it stops a playback, and TURN-B14 in `docs/specs/voice-turn.spec.md` ends the turn under way on a reported wake word. Owner spec `docs/specs/speaker-voice.spec.md`. Findable
- G4 spec update: what the speaker sends and shows in a follow-up turn. (1) What of the microphones' sound leaves the device (SPK-B2, SPK-AC2, and the Purpose's account of voice turns). (2) The ring states: SPK-B14 counts seven, SPK-B19 and SPK-B20 name turns of the wake word, and the follow-up look and the ready look of the pause are lacking. Owner spec `docs/specs/speaker-voice.spec.md`. Findable
- G9 spec gap: how a follow-up turn ends without an answer. (1) Words of ending end the conversation; searched `docs/specs/` for "thanks", "goodbye", "never mind": nothing. (2) The word of silence is never spoken and ends a follow-up without a sound; searched for "SILENT", "not meant": nothing. (3) A failed follow-up turn ends silently until the model has answered or called a tool; TURN-B12 always apologises. (4) The journal entry of a follow-up turn that fails silently: JRN-B2 in `docs/specs/question-journal.spec.md` defines a failed turn by TURN-B12, the apology. Owner spec `docs/specs/voice-turn.spec.md`, with (4) in the journal spec. Findable
- G11 spec update: when words are logged and traced. TURN-B20 allows any transcript at DEBUG and TURN-B21 traces every turn that asked the agent; a follow-up transcript waits for the answer and a message not meant for the speaker is kept nowhere. Also the level of a follow-up recording logged at DEBUG. Also to be read in the code: whether the DEBUG lines of libraries and child processes (the Claude client's request, Pipecat's frames, Whisper's output) quote a transcript, which criterion 6 forbids for a message not meant for the speaker; `src/homespeaker/logs.py` says libraries log whole messages at DEBUG and removes only audio. Owner spec `docs/specs/voice-turn.spec.md`. Findable
- G16 spec update: what the model is told. (1) The length of an answer: AGT-B6 and AGT-AC6 allow 25 words and no longer talk. (2) Instructions added for a follow-up turn only: AGT-B5 sends one file's text on every call; searched the spec for "wake word", "heard", "television": nothing. Owner spec `docs/specs/text-agent.spec.md`. Findable
- G18 spec update: the three settings. (1) Their defaults and limits: CFG-B2 in `docs/specs/settings.spec.md` lists none of them. (2) Compose passes the gateway its non-secret settings as environment variables (`docker-compose.yml`), which the code does today and GATE-B20 in `docs/specs/voice-gateway.spec.md` states only for the keys. Owner spec `docs/specs/settings.spec.md`, with (2) in the gateway spec. Findable
- G21 existing behaviour: the gateway runs on with a device that lacks `barge_in` or `speak` and warns at connecting (`src/homespeaker/gateway/connection.py`, `_connect`); no spec states it, nor how old and new gateway and firmware work together. Owner spec `docs/specs/voice-gateway.spec.md`. Findable
- G23 spec gap: the speaker guide explaining the follow-up mode. Owner spec `docs/specs/speaker-setup.spec.md`, whose SPS-B14 to SPS-B18 cover setup, flashing and logs only. Searched it for "mute", "conversation": nothing. Findable

## Owner decisions

All of these are answered by the operator, whom the owner has told to decide, and all are easy to change later. Each default is the operator's answer, so none is left open.

- G1: The task's privacy change contradicts the accepted record on the speaker connection ("no sound leaves without a wake word"). Replace the record, or keep it? Answered by the operator: a. The owner asked to be able to talk to the speaker without more ado, and the task changes the promise on purpose.
  - Options: a) follow criterion 11 and replace the record in this run with a new one that restates the parts that still hold and says honestly what changes; b) keep the record and stop for a changed request
  - Default: a
  - If wrong: the promise about the microphones is changed against the owner's wish, and the new record and the mode have to be taken back
- U1: `say` arrives in the pause before a follow-up turn. What happens? Answered by the operator: a.
  - Options: a) the text is spoken and the follow-up turn is dropped; b) `say` is refused as busy until the follow-up turn is over; c) the text is spoken and the follow-up turn starts after it
  - Default: a
  - If wrong: a conversation ends early whenever the home announces something
- U2: A follow-up turn fails or is ended before anyone knows whether it was meant for the speaker. May its words be logged and traced? Answered by the operator: a.
  - Options: a) its words are logged and traced only once the model has answered with words or called a tool, and the kind of the failure is logged and in the journal; b) yes, as for other failed turns
  - Default: a
  - If wrong: failed follow-up questions are harder to diagnose
- U3: The model writes the word of silence in a turn of the wake word. How is the turn handled? Answered by the operator: b.
  - Options: a) like a silent follow-up turn: not traced, not remembered, no follow-up; b) only not spoken and not remembered, with no follow-up turn, and traced and in the journal as any turn of the wake word
  - Default: b
  - If wrong: speech that the model judged not meant for it stays in a trace
- U4: Which answer of the model counts as the word of silence? Answered by the operator: a.
  - Options: a) the whole answer is the word, whatever its case, punctuation, quotes or spaces around it, and also any answer that holds the word in capitals as a word of its own, because that is never meant to be read aloud; b) only `SILENT`, with or without a full stop; c) any answer that begins with the word
  - Default: a
  - If wrong: a variant is treated differently than wanted: spoken or dropped
- U5: Which transcripts end the conversation? Answered by the operator: a.
  - Options: a) only the listed words and their combinations, without regard to case and punctuation, with "okay" counting only beside one of them; b) the same, and "okay" alone also ends
  - Default: a
  - If wrong: an "okay" alone reaches the model, which costs one call
- U6: Which values of the three settings are refused? Answered by the operator: b.
  - Options: a) all three are whole numbers of 0 or more, seconds at most 15, with no upper limit on pause or turns; b) all three are whole numbers: seconds 0 to 15, pause 0 to 5000 ms, turns 0 to 20, where 0 turns also means that the mode is off
  - Default: b
  - If wrong: a value someone wants is refused at the start until the limit is changed
- U7: Mute is pressed and released again during one follow-up turn. May sound leave the speaker after the release? Answered by the operator: a.
  - Options: a) no, once mute was pressed nothing more of that follow-up turn is sent; b) yes, as for a turn of the wake word
  - Default: a
  - If wrong: a person who unmutes at once has to say "Hey Jarvis" again

## Route

- Deliver: code
- Route: discovery
