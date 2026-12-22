# Speaker voice

## Purpose

The speaker is the voice device of the home assistant: it hears its wake word by itself, sends what is said after it to the voice gateway, plays what the gateway answers, shows what it is doing on its LED ring, and lets its owner mute it and set its volume with buttons. The gateway is the client of the speaker's native API that has subscribed to its voice assistant; a client that only reads logs is not one. A turn runs from the wake word, or the gateway's request to speak, until the speaker is done with it.

## Depends on

- Outside: ESPHome's voice assistant, which carries a turn's audio and events over the speaker's native API
- Outside: the Waveshare ESP32-S3-AUDIO-Board, with its microphones, loudspeaker, LED ring and buttons

## Does not own

- The speaker's network, keys, secrets file and guide: `speaker-setup.spec.md`

## Behaviours

### SPK-B1 The wake word starts a turn

WHEN someone says "Okay Nabu" while the speaker has a gateway, runs no turn and is not muted THE speaker SHALL start a turn.

- GIVEN a ready speaker WHEN someone says "Okay Nabu" THEN a turn starts and the gateway is told of it
- GIVEN a ready speaker WHEN someone talks without saying "Okay Nabu" THEN no turn starts
- GIVEN a speaker with no gateway WHEN someone says "Okay Nabu" THEN no turn starts

### SPK-B2 Only a turn of the wake word carries what the microphones hear

WHEN someone speaks while no turn that the wake word started is recording THE speaker SHALL send none of that sound off the device.

- GIVEN a ready speaker with a gateway WHEN people talk without saying "Okay Nabu" THEN no audio leaves the speaker
- GIVEN a turn that the gateway asked for WHEN someone talks during it THEN the gateway receives silence only

### SPK-B3 A turn of the wake word sends the speech

WHEN the wake word starts a turn THE speaker SHALL send the sound that follows to the gateway, as 16 kHz, 16 bit, mono audio on the connection the gateway opened, until the recording ends or the microphones are muted.

- GIVEN a turn started by "Okay Nabu" WHEN someone then asks a question THEN the gateway receives the audio of the question

### SPK-B4 The gateway ends the recording

WHEN the gateway says that the speech of a turn has ended THE speaker SHALL stop sending sound in that turn.

- GIVEN a listening speaker WHEN the gateway ends the recording THEN the speaker sends no more audio and shows thinking

### SPK-B5 The speaker plays what the gateway sends

WHEN the gateway sends speech during a turn THE speaker SHALL play it, muted or not, taking it as 16 kHz, 16 bit, mono audio from the same connection.

- GIVEN a turn whose recording has ended WHEN the gateway sends an answer THEN the speaker plays it to its end
- GIVEN mute pressed while a turn records WHEN the gateway then sends the answer THEN the speaker plays it
- GIVEN an answer is playing WHEN the mute button is pressed THEN the answer plays on

### SPK-B6 A turn the gateway ends is over once its speech has played

WHEN the gateway ends a turn THE speaker SHALL end it once the speech received in it has played or the wake word has stopped that speech.

- GIVEN a turn in which no speech was heard WHEN the gateway ends it without an answer THEN the speaker plays nothing and is ready
- GIVEN an answer is playing WHEN the gateway ends the turn THEN the answer plays to its end

### SPK-B7 A lost gateway ends the turn

WHEN the connection to the gateway is lost during a turn THE speaker SHALL end the turn without playing a sound.

- GIVEN a listening speaker WHEN the connection of the gateway drops THEN the turn ends, nothing is played and the ring shows no gateway

### SPK-B8 The speaker puts no time limit on a turn

WHEN a turn runs with a connected gateway THE speaker SHALL end it only when the gateway ends it or the wake word stops its playback, never on a time limit of its own.

- GIVEN a speaker that shows thinking and a gateway that stays connected and sends nothing WHEN 10 minutes pass THEN it still shows thinking

### SPK-B9 The wake word stops what is playing

WHEN someone says "Okay Nabu" while the speaker, not muted, plays speech of the gateway THE speaker SHALL stop the playback.

- GIVEN an answer is playing WHEN someone says "Okay Nabu" THEN the speaker falls silent
- GIVEN a muted speaker playing an answer WHEN someone says "Okay Nabu" THEN the answer plays on

### SPK-B10 An interruption is reported to the gateway

WHEN the wake word stops a playback THE speaker SHALL fire its event `barge_in` with the event type `wake_word`.

- GIVEN a gateway that follows the events of the speaker WHEN someone says "Okay Nabu" during an answer THEN the gateway receives `barge_in` with `wake_word`

### SPK-B11 An interruption starts a new turn

WHEN the wake word stops a playback THE speaker SHALL start one new turn, when the gateway ends the old one and at the latest 2 seconds after the wake word.

- GIVEN a stopped answer WHEN the gateway ends the old turn after half a second THEN a new turn starts and records what follows
- GIVEN a stopped answer and a gateway that sends nothing WHEN 2 seconds have passed THEN the speaker starts the new turn

### SPK-B12 The gateway can have the speaker speak

WHEN a client calls the speaker's API action `speak`, which has no arguments, while no turn runs THE speaker SHALL start a turn whose start carries the phrase `say`.

- GIVEN a ready speaker WHEN the gateway calls `speak` and then sends speech THEN the speaker plays it without any wake word
- GIVEN a muted speaker WHEN the gateway calls `speak` and then sends speech THEN the speaker plays it and stays muted

### SPK-B13 A speaker in a turn ignores a request to speak

WHEN the action `speak` is called while a turn runs THE speaker SHALL ignore the call.

- GIVEN a speaker playing an answer WHEN `speak` is called THEN the answer plays on and no second turn starts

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

WHEN a muted speaker with a gateway plays no speech THE speaker SHALL show muted.

- GIVEN a muted speaker in a turn that records WHEN the ring is read THEN it shows muted

### SPK-B19 Listening

WHEN an unmuted speaker records a turn that the wake word started THE speaker SHALL show listening.

- GIVEN a ready speaker WHEN someone says "Okay Nabu" THEN the ring shows listening

### SPK-B20 Thinking

WHEN an unmuted speaker runs a turn whose recording has ended and none of whose speech has played yet THE speaker SHALL show thinking.

- GIVEN a listening speaker WHEN the gateway ends the recording THEN the ring shows thinking until the answer starts to play

### SPK-B21 Ready

WHEN an unmuted speaker with a gateway runs no turn THE speaker SHALL show ready.

- GIVEN a turn that ended without an answer WHEN the ring is read THEN it shows ready

### SPK-B22 The mute button

WHEN the mute button is pressed THE speaker SHALL switch its microphones between muted and unmuted.

- GIVEN an unmuted speaker WHEN the button is pressed THEN the speaker is muted
- GIVEN a muted speaker WHEN the button is pressed THEN the speaker is unmuted

### SPK-B23 A muted speaker takes no wake word

WHEN someone says "Okay Nabu" while the microphones are muted THE speaker SHALL start no turn.

- GIVEN a muted speaker with a gateway WHEN someone says "Okay Nabu" THEN no turn starts

### SPK-B24 Muted microphones send nothing

WHEN the mute button mutes the microphones THE speaker SHALL send off the device nothing that they hear until they are unmuted.

- GIVEN a listening speaker WHEN the button is pressed THEN the gateway receives no more of what is said

### SPK-B25 Mute is kept

WHEN the speaker starts after a restart or a power cut, or ends a turn, THE speaker SHALL have its microphones muted or unmuted as the mute button last left them.

- GIVEN a muted speaker WHEN its power is cut and restored THEN it starts muted
- GIVEN a muted speaker WHEN a turn that the gateway asked for ends THEN it is muted

### SPK-B26 The volume buttons

WHEN a volume button is pressed THE speaker SHALL change the volume of what it plays by one step in the direction of that button.

- GIVEN a speaker below its highest volume WHEN volume up is pressed THEN what it plays is one step louder
- GIVEN a speaker at its highest volume WHEN volume up is pressed THEN the volume stays the highest

### SPK-B27 The volume is kept over a restart

WHEN the speaker restarts THE speaker SHALL play at the volume it had before.

- GIVEN a volume turned down with the button WHEN the speaker restarts THEN it plays at that lower volume

## Acceptance criteria

- SPK-AC1 (SPK-B1): Saying "Okay Nabu" to a ready speaker makes the gateway receive the start of a turn, and talk without it starts none
- SPK-AC2 (SPK-B2): While people talk near a ready speaker without the wake word, no audio reaches a connected client
- SPK-AC3 (SPK-B3): After the wake word the gateway receives 16 kHz, 16 bit, mono audio of what is then said
- SPK-AC4 (SPK-B4): After the gateway ends the recording the speaker sends it no further audio of that turn
- SPK-AC5 (SPK-B5): Speech that the gateway sends during a turn is heard from the speaker to its end
- SPK-AC6 (SPK-B6): After the gateway ends a turn that has no answer the speaker plays nothing and takes the next wake word
- SPK-AC7 (SPK-B7): Dropping the connection during a turn leaves the speaker silent and showing no gateway
- SPK-AC8 (SPK-B8): With a connected gateway that sends nothing after ending the recording, the speaker still shows thinking after 10 minutes
- SPK-AC9 (SPK-B9): "Okay Nabu" said during an answer stops the sound, and does not while the speaker is muted
- SPK-AC10 (SPK-B10): The gateway receives the event `barge_in` with type `wake_word` when the wake word stops a playback
- SPK-AC11 (SPK-B11): After an interruption one new turn starts, when the gateway ends the old turn and otherwise 2 seconds after the wake word
- SPK-AC12 (SPK-B12): Calling `speak` on a ready speaker starts a turn with the phrase `say`, and speech then sent is heard
- SPK-AC13 (SPK-B13): Calling `speak` during an answer changes nothing the speaker does
- SPK-AC14 (SPK-B14): The seven states each have a look on the ring that no other state has
- SPK-AC15 (SPK-B15): While an answer plays the ring shows speaking, muted or not
- SPK-AC16 (SPK-B16): A speaker that is not on a Wi-Fi network and plays nothing shows no Wi-Fi, muted or not
- SPK-AC17 (SPK-B17): A speaker on Wi-Fi with no voice subscriber shows no gateway, a connected log reader or not
- SPK-AC18 (SPK-B18): A muted speaker with a gateway shows muted when idle, listening or thinking
- SPK-AC19 (SPK-B19): From the wake word until the recording ends an unmuted speaker shows listening
- SPK-AC20 (SPK-B20): From the end of the recording until the answer starts an unmuted speaker shows thinking
- SPK-AC21 (SPK-B21): An unmuted speaker with a gateway and no turn shows ready
- SPK-AC22 (SPK-B22): Each press of the mute button switches between muted and unmuted
- SPK-AC23 (SPK-B23): A muted speaker starts no turn on "Okay Nabu"
- SPK-AC24 (SPK-B24): Once mute is pressed, during a turn or not, no sound of the microphones reaches the gateway
- SPK-AC25 (SPK-B5): Speech the gateway sends to a muted speaker is heard
- SPK-AC26 (SPK-B25): A muted speaker is muted after a restart, after a power cut and after a turn started by `speak`
- SPK-AC27 (SPK-B26): Each volume button moves the volume one step and no further than its limit
- SPK-AC28 (SPK-B27): The volume after a restart is the volume before it
