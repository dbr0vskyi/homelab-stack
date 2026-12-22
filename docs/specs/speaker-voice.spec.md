# Speaker voice

## Purpose

The speaker is the voice device of the home assistant: it hears its wake word by itself, sends what is said after it to the voice gateway, plays what the gateway answers, shows what it is doing on its LED ring, and lets its owner mute it and set its volume with buttons. The gateway is the client of the speaker's native API that has subscribed to its voice assistant; a client that only reads logs is not one. A voice turn runs from the wake word, or a client's request to speak, until the speaker ends it (SPK-B6, SPK-B7, SPK-B11); a voice turn of the wake word is one that a wake word started, the one that follows an interruption included. An interruption is the wake word stopping speech that plays (SPK-B9). A muted speaker has its microphones muted and still plays.

## Depends on

- Outside: ESPHome's voice assistant, which carries a voice turn's audio and events over the speaker's native API
- Outside: the Waveshare ESP32-S3-AUDIO-Board, with its microphones, loudspeaker, LED ring and buttons

## Does not own

- The speaker's network, keys, secrets file and guide: `speaker-setup.spec.md`

## Behaviours

### SPK-B1 The wake word starts a voice turn

WHEN someone says "Hey Jarvis" while the speaker has a gateway, runs no voice turn and is not muted THE speaker SHALL start a voice turn.

- GIVEN a ready speaker WHEN someone says "Hey Jarvis" THEN a voice turn starts and the gateway is told of it
- GIVEN a ready speaker WHEN someone talks without saying "Hey Jarvis" THEN no voice turn starts
- GIVEN a speaker with no gateway WHEN someone says "Hey Jarvis" THEN no voice turn starts

### SPK-B2 Only a voice turn of the wake word carries what the microphones hear

WHEN someone speaks while no voice turn of the wake word is recording THE speaker SHALL send none of that sound off the device.

- GIVEN a ready speaker with a gateway WHEN people talk without saying "Hey Jarvis" THEN no audio leaves the speaker
- GIVEN a voice turn that `speak` started WHEN someone talks during it THEN the gateway receives silence only

### SPK-B3 A voice turn of the wake word sends the speech

WHEN a voice turn of the wake word starts THE speaker SHALL send the gateway what its unmuted microphones then hear, until the recording ends, as 16 kHz, 16 bit, mono audio on the connection the gateway opened.

- GIVEN a voice turn started by "Hey Jarvis" WHEN someone then asks a question THEN the gateway receives the audio of the question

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

WHEN the gateway stays connected but, for 30 seconds from the start of a voice turn, does not end the recording or, for 30 seconds from the end of the recording or from the last speech that played, sends no speech THE speaker SHALL end that voice turn with no sound.

- GIVEN a listening speaker and a gateway that sends nothing WHEN 30 seconds pass THEN the microphones' sound is no longer sent and the ring shows ready
- GIVEN a speaker that shows thinking and a gateway that sends nothing WHEN 30 seconds pass THEN the ring shows ready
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

WHEN the speaker is running THE speaker SHALL show its state on its LED ring with a different look for each of no Wi-Fi, no gateway, muted, listening, thinking, speaking and ready.

- GIVEN any two of the seven states WHEN the ring shows each of them THEN their colours or animations differ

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

### SPK-B20 Thinking

WHEN an unmuted speaker on a Wi-Fi network with a gateway runs a voice turn whose recording has ended and in which none of the gateway's speech has played yet, or whose speech the wake word has just stopped, THE speaker SHALL show thinking.

- GIVEN a listening speaker WHEN the gateway ends the recording THEN the ring shows thinking until the answer starts to play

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

## Acceptance criteria

- SPK-AC1 (SPK-B1): Saying "Hey Jarvis" to a ready speaker makes the gateway receive the start of a voice turn, and talk without it starts none
- SPK-AC2 (SPK-B2): While people talk near a ready speaker without the wake word, no audio reaches a connected client
- SPK-AC3 (SPK-B3): After the wake word the gateway receives 16 kHz, 16 bit, mono audio of what is then said
- SPK-AC4 (SPK-B4): After the gateway ends the recording the speaker sends it no further audio of that voice turn
- SPK-AC5 (SPK-B5): Speech that the gateway sends during a voice turn with no interruption is heard from the speaker to its end
- SPK-AC6 (SPK-B6): After the gateway ends a voice turn that has no answer the speaker plays nothing and takes the next wake word
- SPK-AC7 (SPK-B7): Dropping the connection during a voice turn leaves the speaker silent and showing no gateway
- SPK-AC8 (SPK-B8): With a connected gateway that sends nothing, the speaker is ready again 30 seconds after the wake word, after the end of the recording, or after the last speech of an answer that broke off, and a playing answer is not cut short
- SPK-AC9 (SPK-B9): "Hey Jarvis" said during an answer stops the sound, and does not while the speaker is muted
- SPK-AC10 (SPK-B10): The gateway receives the event `barge_in` with type `wake_word` when the wake word stops a playback
- SPK-AC11 (SPK-B11): After an interruption one new voice turn starts, when the gateway ends the old one and otherwise 2 seconds after the wake word
- SPK-AC12 (SPK-B12): Calling `speak` on a ready speaker starts a voice turn with the phrase `say`, and speech then sent is heard
- SPK-AC13 (SPK-B13): Calling `speak` during an answer changes nothing the speaker does
- SPK-AC14 (SPK-B14): The seven states each have a look on the ring that no other state has
- SPK-AC15 (SPK-B15): While an answer plays the ring shows speaking, muted or not
- SPK-AC16 (SPK-B16): A speaker that is not on a Wi-Fi network and plays nothing shows no Wi-Fi, muted or not
- SPK-AC17 (SPK-B17): A speaker on Wi-Fi with no voice subscriber shows no gateway, a connected log reader or not
- SPK-AC18 (SPK-B18): A muted speaker with a gateway shows muted whenever it plays no speech, in a voice turn or not
- SPK-AC19 (SPK-B19): From the start of a voice turn of the wake word until its recording ends an unmuted speaker shows listening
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
