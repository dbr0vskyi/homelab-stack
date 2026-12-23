# Speaker voice

## Purpose

The speaker is the voice device of the home assistant: it hears its wake word by itself, sends what is said after it to the voice gateway, plays what the gateway answers, shows what it is doing on its LED ring, and lets its owner mute it and set its volume with buttons. The gateway is the client of the speaker's native API that has subscribed to its voice assistant; a client that only reads logs is not one. A voice turn runs from the wake word, or a client's request to speak or to listen again, until the speaker ends it (SPK-B6, SPK-B7, SPK-B11). A follow-up turn is a voice turn that the speaker starts without a wake word because a client asked it to listen again after an answer (SPK-B28). A voice turn of the wake word is one that a wake word started, the one that follows an interruption included, or a follow-up turn during which the wake word was said, which is from then on no follow-up turn (SPK-B31). An interruption is the wake word stopping speech that plays (SPK-B9). A muted speaker has its microphones muted and still plays.

## Depends on

- Outside: ESPHome's voice assistant, which carries a voice turn's audio and events over the speaker's native API
- Outside: the Waveshare ESP32-S3-AUDIO-Board, with its microphones, loudspeaker, LED ring and buttons
- Outside: ESPHome's wake word detection and the microWakeWord model of "Hey Jarvis", which reports how probable it is that the phrase was said

## Does not own

- The speaker's network, keys, secrets file and guide: `speaker-setup.spec.md`
- When the speaker is asked to listen again, and what is made of what is then heard: `follow-up-turn.spec.md`

## Behaviours

### SPK-B1 The wake word starts a voice turn

WHEN someone says "Hey Jarvis" while the speaker has a gateway, runs no voice turn and is not muted THE speaker SHALL start a voice turn.

- GIVEN a ready speaker WHEN someone says "Hey Jarvis" THEN a voice turn starts and the gateway is told of it
- GIVEN a ready speaker WHEN someone talks without saying "Hey Jarvis" THEN no voice turn starts
- GIVEN a speaker with no gateway WHEN someone says "Hey Jarvis" THEN no voice turn starts

### SPK-B2 Only a voice turn of the wake word and a follow-up turn carry what the microphones hear

WHEN someone speaks while no voice turn of the wake word and no follow-up turn is recording THE speaker SHALL send none of that sound off the device.

- GIVEN a ready speaker with a gateway that has not asked it to listen again WHEN people talk without saying "Hey Jarvis" THEN no audio leaves the speaker
- GIVEN a voice turn that `speak` started WHEN someone talks during it THEN the gateway receives silence only
- GIVEN the pause before a follow-up turn WHEN people talk THEN no audio leaves the speaker

### SPK-B3 A voice turn of the wake word and a follow-up turn send the speech

WHEN a voice turn of the wake word or a follow-up turn starts THE speaker SHALL send the gateway what its unmuted microphones then hear, until the recording ends or a mute press silences that follow-up turn (SPK-B33), as 16 kHz, 16 bit, mono audio on the connection the gateway opened.

- GIVEN a voice turn started by "Hey Jarvis" WHEN someone then asks a question THEN the gateway receives the audio of the question
- GIVEN a follow-up turn WHEN someone speaks without saying "Hey Jarvis" THEN the gateway receives the audio of what is said

### SPK-B4 The gateway ends the recording

WHEN the gateway says that the user's speech in a voice turn has ended THE speaker SHALL stop sending sound in that voice turn.

- GIVEN a listening speaker WHEN the gateway ends the recording THEN the speaker sends no more audio and shows thinking

### SPK-B5 The speaker plays what the gateway sends

WHEN the gateway sends speech during a voice turn that has had no interruption THE speaker SHALL play it, muted or not, taking it as 16 kHz, 16 bit, mono audio from the connection the gateway opened.

- GIVEN a voice turn whose recording has ended WHEN the gateway sends an answer THEN the speaker plays it to its end
- GIVEN mute pressed while a voice turn records WHEN the gateway then sends the answer THEN the speaker plays it
- GIVEN an answer is playing WHEN the mute button is pressed THEN the answer plays on

### SPK-B6 A voice turn the gateway ends is over once its speech has played

WHEN the gateway ends a voice turn THE speaker SHALL end it once the speech received in it has played or been silenced by an interruption.

- GIVEN a voice turn in which nobody spoke WHEN the gateway ends it without an answer THEN the speaker plays nothing and is ready
- GIVEN an answer is playing WHEN the gateway ends the voice turn THEN the answer plays to its end

### SPK-B7 A lost gateway ends the voice turn

WHEN the connection to the gateway is lost during a voice turn THE speaker SHALL end that voice turn with no sound to report the loss.

- GIVEN a listening speaker WHEN the connection of the gateway drops THEN the voice turn ends, nothing is played and the ring shows no gateway

### SPK-B8 A silent gateway does not hold the speaker

WHEN the gateway stays connected but does not end the recording within 30 seconds of the start of a voice turn that is no follow-up turn, or 40 seconds of the start of a follow-up turn, or 30 seconds of a wake word said during its follow-up recording (SPK-B31), or sends no speech for 30 seconds from the end of the recording or from the last speech that played, THE speaker SHALL end that voice turn with no sound.

- GIVEN a speaker that listens after "Hey Jarvis" or shows thinking, and a gateway that sends nothing WHEN 30 seconds pass THEN the microphones' sound is no longer sent and the ring shows ready
- GIVEN a follow-up turn that records and a gateway that sends nothing WHEN 30 seconds have passed since its start THEN it still listens, and WHEN 40 seconds have passed THEN the ring shows ready
- GIVEN an answer that takes a minute WHEN the gateway sends it all THEN it is heard to its end, and WHEN the gateway stops halfway THEN the ring shows ready 30 seconds later

### SPK-B9 The wake word silences what is playing

WHEN someone says "Hey Jarvis" while the speaker, not muted, plays speech of the gateway THE speaker SHALL play no more of the speech of that voice turn.

- GIVEN an answer is playing WHEN someone says "Hey Jarvis" THEN the speaker falls silent
- GIVEN an answer that "Hey Jarvis" has stopped WHEN the gateway sends more of it before the new voice turn starts THEN nothing of it is heard
- GIVEN a muted speaker playing an answer WHEN someone says "Hey Jarvis" THEN the answer plays on

### SPK-B10 An interruption is reported to the gateway

WHEN the wake word stops a playback THE speaker SHALL fire its event `barge_in` with the event type `wake_word`.

- GIVEN a gateway that follows the events of the speaker WHEN someone says "Hey Jarvis" during an answer THEN the gateway receives `barge_in` with `wake_word`

### SPK-B11 An interruption starts a new voice turn

WHEN the wake word stops a playback and the gateway stays connected THE speaker SHALL start one new voice turn, when the gateway ends the old one and at the latest 2 seconds after the wake word.

- GIVEN a stopped answer WHEN the gateway ends the old voice turn after half a second THEN a new voice turn starts and records what follows
- GIVEN a stopped answer and a gateway that sends nothing WHEN 2 seconds have passed THEN the speaker starts the new voice turn

### SPK-B12 The gateway can have the speaker speak

WHEN a client calls the speaker's API action `speak`, which has no arguments, while the speaker has a gateway and runs no voice turn THE speaker SHALL start a voice turn whose start carries the phrase `say`.

- GIVEN a ready speaker WHEN the gateway calls `speak` and then sends speech THEN the speaker plays it without any wake word
- GIVEN a muted speaker with a gateway WHEN the gateway calls `speak` and then sends speech THEN the speaker plays it and stays muted

### SPK-B13 A speaker in a voice turn ignores a request to speak

WHEN the action `speak` is called while a voice turn runs THE speaker SHALL ignore the call.

- GIVEN a speaker playing an answer WHEN `speak` is called THEN the answer plays on and no second voice turn starts

### SPK-B14 Each state has a look of its own

WHEN the speaker is running THE speaker SHALL show its state on its LED ring with a different look for each of no Wi-Fi, no gateway, muted, listening, follow-up listening, thinking, speaking and ready.

- GIVEN any two of the eight states WHEN the ring shows each of them THEN their colours or animations differ

### SPK-B15 Speaking

WHEN the speaker plays speech of the gateway THE speaker SHALL show speaking.

- GIVEN a muted speaker WHEN it plays an answer THEN the ring shows speaking, and muted once the answer is over

### SPK-B16 No Wi-Fi

WHEN the speaker is not on a Wi-Fi network and plays no speech THE speaker SHALL show no Wi-Fi.

- GIVEN a muted speaker WHEN its Wi-Fi network is gone THEN the ring shows no Wi-Fi

### SPK-B17 No gateway

WHEN the speaker is on a Wi-Fi network, has no gateway and plays no speech THE speaker SHALL show no gateway.

- GIVEN a speaker on Wi-Fi with only a client that reads logs WHEN the ring is read THEN it shows no gateway

### SPK-B18 Muted

WHEN a muted speaker on a Wi-Fi network with a gateway plays no speech THE speaker SHALL show muted.

- GIVEN a muted speaker in a voice turn that records WHEN the ring is read THEN it shows muted

### SPK-B19 Listening

WHEN an unmuted speaker on a Wi-Fi network with a gateway records a voice turn of the wake word and plays no speech THE speaker SHALL show listening.

- GIVEN a ready speaker WHEN someone says "Hey Jarvis" THEN the ring shows listening
- GIVEN a follow-up turn that records WHEN someone says "Hey Jarvis" THEN the ring shows listening

### SPK-B20 Thinking

WHEN an unmuted speaker on a Wi-Fi network with a gateway runs a voice turn whose recording has ended and in which none of the gateway's speech has played yet, in whose speech nothing has played for a second, or whose speech the wake word has just stopped, THE speaker SHALL show thinking.

- GIVEN a listening speaker WHEN the gateway ends the recording THEN the ring shows thinking until the answer starts to play
- GIVEN a gateway that has said `Let me check.` WHEN it sends nothing for 5 seconds THEN the ring shows thinking from the second second on, and speaking once the answer goes on

### SPK-B21 Ready

WHEN an unmuted speaker on a Wi-Fi network with a gateway runs no voice turn THE speaker SHALL show ready.

- GIVEN an unmuted speaker whose voice turn ended without an answer WHEN the ring is read THEN it shows ready

### SPK-B22 The mute button

WHEN the mute button is pressed THE speaker SHALL switch its microphones between muted and unmuted.

- GIVEN an unmuted speaker WHEN the button is pressed THEN the speaker is muted
- GIVEN a muted speaker WHEN the button is pressed THEN the speaker is unmuted

### SPK-B23 A muted speaker takes no wake word

WHEN someone says "Hey Jarvis" while the microphones are muted THE speaker SHALL start no voice turn.

- GIVEN a muted speaker with a gateway WHEN someone says "Hey Jarvis" THEN no voice turn starts

### SPK-B24 Muted microphones send nothing

WHEN the mute button mutes the microphones THE speaker SHALL send off the device nothing that they hear until they are unmuted.

- GIVEN a listening speaker WHEN the button is pressed THEN the gateway receives no more of what is said

### SPK-B25 Mute is kept

WHEN the speaker starts after a restart or a power cut, or ends a voice turn, THE speaker SHALL have its microphones muted or unmuted as the mute button last left them.

- GIVEN a muted speaker WHEN its power is cut and restored THEN it starts muted
- GIVEN a muted speaker WHEN a voice turn that `speak` started ends THEN it is muted

### SPK-B26 The volume buttons

WHEN a volume button is pressed THE speaker SHALL change the volume of what it plays by one step in the direction of that button.

- GIVEN a speaker below its highest volume WHEN volume up is pressed THEN what it plays is one step louder
- GIVEN a speaker at its highest volume WHEN volume up is pressed THEN the volume stays the highest

### SPK-B27 The volume is kept over a restart

WHEN the speaker restarts THE speaker SHALL play at the volume it had before.

- GIVEN a volume lowered with the button WHEN the speaker restarts THEN it plays at that lower volume

### SPK-B28 The gateway can have the speaker listen again

WHEN a client calls the speaker's API action `listen`, whose one argument `pause_ms` is a pause in milliseconds, during a voice turn of the wake word or a follow-up turn in which speech plays THE speaker SHALL start one voice turn with the phrase `follow-up` once that speech has played to its end and then the pause has passed.

- GIVEN an answer playing in a voice turn of the wake word WHEN `listen` is called with 300 and the gateway ends the turn THEN a follow-up turn starts, without any wake word, 300 milliseconds after the answer has played
- GIVEN a follow-up turn whose answer is playing WHEN `listen` is called twice THEN one further follow-up turn follows it
- GIVEN an answer in a turn in which no client calls `listen` WHEN it has played THEN no voice turn starts

### SPK-B29 A call to listen outside an answer is ignored

WHEN `listen` is called while no voice turn of the wake word and no follow-up turn runs, or in a voice turn in which no speech plays, THE speaker SHALL start no follow-up turn for that call.

- GIVEN a ready speaker with a gateway WHEN `listen` is called THEN no voice turn starts and no audio leaves the speaker
- GIVEN a voice turn that `speak` started WHEN `listen` is called during it THEN no follow-up turn follows it
- GIVEN a voice turn in which `listen` is called WHEN the gateway ends it without any speech THEN no follow-up turn starts

### SPK-B30 A follow-up turn that is due can be dropped

WHEN the speaker is muted at any moment from the start of a voice turn in which `listen` is called until the follow-up turn it asked for has started, or loses its gateway, is interrupted or starts another voice turn from that call until then, THE speaker SHALL start no follow-up turn for that call.

- GIVEN a voice turn or the pause after it WHEN the mute button is pressed, and pressed again at once, THEN no follow-up turn starts, whether `listen` is called before the press or after it
- GIVEN the pause before a follow-up turn WHEN someone says "Hey Jarvis" or a client calls `speak` THEN that voice turn starts and the follow-up turn of the earlier call never does
- GIVEN an answer playing after `listen` was called WHEN "Hey Jarvis" stops it THEN the follow-up turn of that call never starts

### SPK-B31 The wake word takes over a follow-up turn

WHEN someone says "Hey Jarvis" while an unmuted speaker sends what its microphones hear in a follow-up turn THE speaker SHALL fire its event `barge_in` with the event type `wake_word_in_follow_up`.

- GIVEN a follow-up turn that records WHEN someone says "Hey Jarvis" and asks a question THEN the gateway receives that event and then the question, in the same voice turn
- GIVEN "Hey Jarvis" said 20 seconds into a follow-up turn and a gateway that sends nothing WHEN 30 seconds have passed since the wake word THEN the speaker ends the turn (SPK-B8), and not before
- GIVEN a follow-up turn whose recording the gateway has ended WHEN someone says "Hey Jarvis" THEN no event is fired and no voice turn starts

### SPK-B32 Follow-up listening

WHEN an unmuted speaker on a Wi-Fi network with a gateway plays no speech THE speaker SHALL show follow-up listening exactly while it sends what its microphones hear in a follow-up turn.

- GIVEN a follow-up turn that has just started WHEN the ring is read THEN it shows follow-up listening
- GIVEN the pause before a follow-up turn WHEN the ring is read THEN it shows ready
- GIVEN a follow-up turn whose recording the gateway has ended WHEN the ring is read THEN it shows thinking

### SPK-B33 Mute ends the listening of a follow-up turn

WHEN the mute button mutes the microphones during a follow-up turn THE speaker SHALL send off the device nothing that they hear for the rest of that voice turn, also once they are unmuted.

- GIVEN a follow-up turn that records WHEN the mute button is pressed and then pressed again THEN the gateway receives no more of what is said in that turn
- GIVEN that turn is over WHEN someone says "Hey Jarvis" to the unmuted speaker THEN a voice turn starts and sends what is said

### SPK-B34 How sure the speaker must be of its wake word

WHEN the average of the last 5 probabilities that its wake word model reports for "Hey Jarvis" is over the cutoff of 0.90 THE speaker SHALL take "Hey Jarvis" as said, for starting a voice turn (SPK-B1), silencing speech (SPK-B9) and taking over a follow-up turn (SPK-B31) alike.

- GIVEN a ready speaker WHEN what it hears brings the average to 0.92 THEN a voice turn starts
- GIVEN a ready speaker WHEN what it hears brings the average to 0.88 and no higher THEN no voice turn starts
- GIVEN an answer is playing WHEN what it hears brings the average to 0.92 THEN the speaker falls silent

## Acceptance criteria

- SPK-AC1 (SPK-B1): Saying "Hey Jarvis" to a ready speaker makes the gateway receive the start of a voice turn, and talk without it starts none
- SPK-AC2 (SPK-B2): While people talk near a speaker that records no voice turn of the wake word and no follow-up turn, the pause before a follow-up turn included, no audio reaches a connected client
- SPK-AC3 (SPK-B3): After the wake word, and from the start of a follow-up turn, the gateway receives 16 kHz, 16 bit, mono audio of what is then said
- SPK-AC4 (SPK-B4): After the gateway ends the recording the speaker sends it no further audio of that voice turn
- SPK-AC5 (SPK-B5): Speech that the gateway sends during a voice turn with no interruption is heard from the speaker to its end
- SPK-AC6 (SPK-B6): After the gateway ends a voice turn that has no answer the speaker plays nothing and takes the next wake word
- SPK-AC7 (SPK-B7): Dropping the connection during a voice turn leaves the speaker silent and showing no gateway
- SPK-AC8 (SPK-B8): With a connected gateway that sends nothing, the speaker is ready again 30 seconds after the wake word, one said during a follow-up turn included, 40 seconds after the start of a follow-up turn that still records, 30 seconds after the end of the recording, or after the last speech of an answer that broke off, and a playing answer is not cut short
- SPK-AC9 (SPK-B9): "Hey Jarvis" said during an answer stops the sound, and does not while the speaker is muted
- SPK-AC10 (SPK-B10): The gateway receives the event `barge_in` with type `wake_word` when the wake word stops a playback
- SPK-AC11 (SPK-B11): After an interruption one new voice turn starts, when the gateway ends the old one and otherwise 2 seconds after the wake word
- SPK-AC12 (SPK-B12): Calling `speak` on a ready speaker starts a voice turn with the phrase `say`, and speech then sent is heard
- SPK-AC13 (SPK-B13): Calling `speak` during an answer changes nothing the speaker does
- SPK-AC14 (SPK-B14): The eight states each have a look on the ring that no other state has
- SPK-AC15 (SPK-B15): While an answer plays the ring shows speaking, muted or not
- SPK-AC16 (SPK-B16): A speaker that is not on a Wi-Fi network and plays nothing shows no Wi-Fi, muted or not
- SPK-AC17 (SPK-B17): A speaker on Wi-Fi with no voice subscriber shows no gateway, a connected log reader or not
- SPK-AC18 (SPK-B18): A muted speaker with a gateway shows muted whenever it plays no speech, in a voice turn or not
- SPK-AC19 (SPK-B19): From the start of a voice turn of the wake word, and from "Hey Jarvis" in a follow-up turn, until the recording ends an unmuted speaker shows listening
- SPK-AC20 (SPK-B20): From the end of the recording until the answer starts, and between an interruption and the new voice turn, an unmuted speaker shows thinking
- SPK-AC21 (SPK-B21): An unmuted speaker with a gateway and no voice turn shows ready
- SPK-AC22 (SPK-B22): Each press of the mute button switches between muted and unmuted
- SPK-AC23 (SPK-B23): A muted speaker starts no voice turn on "Hey Jarvis"
- SPK-AC24 (SPK-B24): Once mute is pressed, during a voice turn or not, no sound of the microphones reaches the gateway
- SPK-AC25 (SPK-B5): Speech the gateway sends to a muted speaker is heard
- SPK-AC26 (SPK-B25): A muted speaker is muted after a restart, after a power cut and after a voice turn started by `speak`
- SPK-AC27 (SPK-B26): Each volume button moves the volume one step and no further than its limit
- SPK-AC28 (SPK-B27): The volume after a restart is the volume before it
- SPK-AC29 (SPK-B9): After "Hey Jarvis" has stopped an answer, speech that the gateway sends before the new voice turn starts is not heard
- SPK-AC30 (SPK-B28): After `listen` is called during an answer, one follow-up turn starts once the answer has played and the pause has passed, also when it is called twice, and none starts without a call
- SPK-AC31 (SPK-B29): `listen` called outside a voice turn, in a turn that `speak` started or in a turn that plays no speech starts no follow-up turn
- SPK-AC32 (SPK-B30): Muting in the turn of a call of `listen`, before or after the call, or in the pause, also when undone at once, a lost gateway, an interruption, "Hey Jarvis" in the pause and `speak` in the pause each keep the follow-up turn of that call from starting
- SPK-AC33 (SPK-B31): "Hey Jarvis" during a follow-up turn that sends sound fires `barge_in` with `wake_word_in_follow_up` and starts no further voice turn, and nothing is fired once the recording has ended
- SPK-AC34 (SPK-B32): The ring shows follow-up listening while a follow-up turn sends sound and at no other time, the pause before it included
- SPK-AC35 (SPK-B33): After mute is pressed during a follow-up turn no sound of the microphones reaches the gateway for the rest of that turn, also after unmuting
- SPK-AC36 (SPK-B20): While nothing of an answer has played for a second, an unmuted speaker shows thinking, a muted one shows muted, both show speaking once it goes on, and "Hey Jarvis" stops the answer as during its speech
- SPK-AC37 (SPK-B34): The model of "Hey Jarvis" has a cutoff of 0.90 over the average of its last 5 probabilities
- SPK-AC38 (SPK-B34): The speaker has one wake word model with one cutoff, and it serves for starting a voice turn, silencing speech and taking over a follow-up turn
