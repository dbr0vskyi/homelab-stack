# Speaker setup

## Purpose

Speaker setup covers how the speaker's firmware is built and installed and how the speaker is reached: the repository pins ESPHome and takes the secrets from a file that git does not see, the speaker joins Wi-Fi and takes another network over USB, it accepts a client only with its API encryption key and an update only with its update password, and a guide says how to save, flash, update, read and restore it, how to talk with it after an answer and how to tune its wake word.

## Depends on

- `follow-up-turn.spec.md`: what the guide tells about talking on after an answer
- `speaker-voice.spec.md`: the cutoff of the wake word, which the guide says how to change
- Outside: ESPHome, which builds the firmware and runs it on the board
- Outside: the Improv Serial protocol, which takes a Wi-Fi network over USB
- Outside: git, which the secrets file is kept out of
- Outside: the Waveshare ESP32-S3-AUDIO-Board

## Does not own

- What the speaker hears, plays and shows: `speaker-voice.spec.md`
- The check of the firmware configuration before a merge: `dev-checks.spec.md`
- The scan for secrets in commits: `dev-checks.spec.md`

## Behaviours

### SPS-B1 One ESPHome version for every command

WHEN a command of the repository runs ESPHome THE repository SHALL run the one ESPHome version that it pins.

- GIVEN a machine with another ESPHome version installed WHEN a command of the repository runs ESPHome THEN the pinned version runs

### SPS-B2 The firmware builds

WHEN the firmware is compiled with the pinned ESPHome and a secrets file that holds every value it reads THE build SHALL produce a firmware image that the board can be flashed with.

- GIVEN a fresh checkout and the example copied as the secrets file WHEN the firmware is compiled THEN the compile exits 0 and writes an image

### SPS-B3 The secrets come from one file

WHEN the firmware is built THE build SHALL take the Wi-Fi name and password, the API encryption key and the update password from the firmware's secrets file.

- GIVEN a secrets file without the update password WHEN the configuration is validated THEN it is rejected and the missing value is named

### SPS-B4 Git does not see the secrets

WHEN git looks for files to commit THE repository SHALL leave out the firmware's secrets file and every file that a build of the firmware writes.

- GIVEN a filled secrets file and a finished build WHEN `git status` runs THEN it lists neither the secrets file nor a file of the build

### SPS-B5 The example holds placeholders only

WHEN the example secrets file is read THE repository SHALL hold in it, for each value that the build takes from the secrets file, a placeholder: a name or password that starts with `your_` or `change_me`, or an API encryption key whose 32 bytes all hold one value other than zero.

- GIVEN the example as the secrets file WHEN the configuration is validated THEN it is accepted
- GIVEN the example WHEN the secret scan runs THEN it reports nothing

### SPS-B6 The speaker joins the configured network

WHEN the speaker starts while it keeps no network given over USB (SPS-B8) THE speaker SHALL join the Wi-Fi network of the secrets file it was built with.

- GIVEN a speaker built with the name of a network in reach WHEN it starts THEN it joins that network

### SPS-B7 Another network over USB

WHEN the name and password of a Wi-Fi network in reach are sent over the speaker's USB port with the Improv Serial protocol THE speaker SHALL join that network.

- GIVEN the configured network cannot be joined WHEN another network is sent over USB THEN the speaker joins it

### SPS-B8 A network given over USB is kept

WHEN the speaker starts after it joined a network given over USB THE speaker SHALL join that network, not the configured one, until a firmware with another configuration or ESPHome version is installed.

- GIVEN a network given over USB WHEN the speaker restarts THEN it joins that network
- GIVEN a network given over USB WHEN a firmware with a changed configuration is installed THEN the speaker joins the configured network

### SPS-B9 The speaker opens no open network

WHEN the speaker is running THE speaker SHALL open no Wi-Fi network that can be joined without a password.

- GIVEN a speaker that cannot join its network WHEN someone lists the Wi-Fi networks nearby THEN none that needs no password comes from the speaker

### SPS-B10 The API needs the key

WHEN a client connects to the speaker's native API without the speaker's API encryption key THE speaker SHALL refuse the connection.

- GIVEN a client that connects without encryption WHEN it connects THEN it is refused
- GIVEN a client with another key WHEN it connects THEN it is refused

### SPS-B11 Updates over the air need the password

WHEN a firmware is sent to the speaker over the air without the update password THE speaker SHALL refuse it.

- GIVEN an update sent with a wrong password WHEN it arrives THEN the speaker keeps the firmware it runs

### SPS-B12 No web server

WHEN a web browser opens the speaker's address THE speaker SHALL serve no page.

- GIVEN a speaker on the network WHEN a browser opens its address THEN the connection is refused

### SPS-B13 A speaker that no client reaches restarts

WHEN no client holding the API encryption key has been connected to the speaker for 15 minutes THE speaker SHALL restart.

- GIVEN a speaker with no Wi-Fi WHEN 15 minutes pass THEN it restarts
- GIVEN a gateway that stays connected WHEN an hour passes THEN the speaker does not restart

### SPS-B14 The guide saves the flash first

WHEN the speaker's guide is read THE repository SHALL give in it, before any step that writes to the board, the steps to save a full copy of the board's flash.

- GIVEN the guide WHEN it is read from the top THEN saving the copy comes before the first flashing

### SPS-B15 The guide restores the copy

WHEN the speaker's guide is read THE repository SHALL give in it the steps to write the saved copy back to the board.

- GIVEN the guide WHEN it is read THEN it shows how to restore the copy

### SPS-B16 The guide builds and flashes over USB

WHEN the speaker's guide is read THE repository SHALL give in it the steps to build the firmware and flash it over USB.

- GIVEN the guide WHEN it is read THEN it shows how to build and how to flash over USB

### SPS-B17 The guide updates over the air

WHEN the speaker's guide is read THE repository SHALL give in it the steps to update the firmware over the air.

- GIVEN the guide WHEN it is read THEN it shows how to update a speaker on the network

### SPS-B18 The guide reads the logs

WHEN the speaker's guide is read THE repository SHALL give in it the steps to read the speaker's logs.

- GIVEN the guide WHEN it is read THEN it shows how to read the logs

### SPS-B19 The guide explains talking on

WHEN the speaker's guide is read THE repository SHALL explain in it that the speaker listens again after an answer (FUP-B1), so that a further question needs no "Hey Jarvis".

- GIVEN the guide WHEN it is read THEN it says when the speaker listens again and what its ring shows while it does

### SPS-B20 The guide says how a conversation ends

WHEN the speaker's guide is read THE repository SHALL give in it the ways to end a conversation: saying nothing, saying a word of ending (FUP-B7) and muting the speaker.

- GIVEN the guide WHEN it is read THEN it names all three, with words of ending as examples

### SPS-B21 The guide turns talking on off

WHEN the speaker's guide is read THE repository SHALL give in it how listening again after an answer is turned off (FUP-B4).

- GIVEN the guide WHEN it is read THEN it shows that `SPEAKER_FOLLOW_UP_SECONDS` or `SPEAKER_FOLLOW_UP_TURNS` set to `0` turns it off

### SPS-B22 The guide says what goes to Claude

WHEN the speaker's guide is read THE repository SHALL say in it that what a follow-up turn hears goes to Claude as text and never as sound, also when it was not meant for the speaker.

- GIVEN the guide WHEN it is read THEN it says that words of a television or of people talking, heard in a follow-up turn, reach Claude as text

### SPS-B23 The guide says what is not kept

WHEN the speaker's guide is read THE repository SHALL say in it that words not meant for the speaker are not kept in the conversation, in a log or in a trace (FUP-B13, FUP-B14).

- GIVEN the guide WHEN it is read THEN it names the three places that do not keep such words

### SPS-B24 The guide says how to tune the wake word

WHEN the speaker's guide is read THE repository SHALL give in it how the cutoff of "Hey Jarvis" (SPK-B34) is changed: raised when the speaker wakes without those words, lowered when it misses them, after which the speaker is flashed again.

- GIVEN a speaker that wakes without "Hey Jarvis" WHEN the guide is read THEN it says to raise `probability_cutoff` in `firmware/speaker.yaml` and to flash the speaker again
- GIVEN a speaker that misses "Hey Jarvis" WHEN the guide is read THEN it says to lower `probability_cutoff` and to flash the speaker again

## Acceptance criteria

- SPS-AC1 (SPS-B1): The repository names one exact ESPHome version and its commands run that one
- SPS-AC2 (SPS-B2): Compiling the configuration with the pinned version and the example values copied as secrets exits 0
- SPS-AC3 (SPS-B3): The configuration names each of the four secrets and holds no value for any, and validation fails when one is missing
- SPS-AC4 (SPS-B4): `git status` shows neither the secrets file nor any file of a build
- SPS-AC5 (SPS-B5): Every value of the example secrets file is a placeholder of the stated form, and the example validates and passes the secret scan
- SPS-AC6 (SPS-B6): A speaker that keeps no network given over USB joins the network of its secrets file
- SPS-AC7 (SPS-B7): A network sent over USB with Improv Serial is joined when the configured one cannot be
- SPS-AC8 (SPS-B8): After a restart the speaker joins the network given over USB, and a firmware with a changed configuration makes it join the configured one
- SPS-AC9 (SPS-B9): No Wi-Fi network without a password is opened by the speaker, whether or not it joins its own
- SPS-AC10 (SPS-B10): A connection to the API without encryption, or with another key, is refused
- SPS-AC11 (SPS-B11): An update over the air with no password or a wrong one is refused
- SPS-AC12 (SPS-B12): A browser gets no page from the speaker
- SPS-AC13 (SPS-B13): The speaker restarts after 15 minutes without a client holding the API encryption key, and not while one is connected
- SPS-AC14 (SPS-B14): The guide gives the steps to save a full copy of the flash before any step that writes to the board
- SPS-AC15 (SPS-B15): The guide gives the steps to write the saved copy back
- SPS-AC16 (SPS-B16): The guide gives the steps to build and flash over USB
- SPS-AC17 (SPS-B17): The guide gives the steps to update over the air
- SPS-AC18 (SPS-B18): The guide gives the steps to read the logs
- SPS-AC19 (SPS-B19): The guide says that the speaker listens again after an answer without "Hey Jarvis", and what the ring shows then
- SPS-AC20 (SPS-B20): The guide names silence, a word of ending and mute as the ways to end a conversation
- SPS-AC21 (SPS-B21): The guide gives the setting that turns listening again off
- SPS-AC22 (SPS-B22): The guide says that the words of a follow-up turn go to Claude as text, also when not meant for the speaker, and that the sound does not
- SPS-AC23 (SPS-B23): The guide says that words not meant for the speaker are not kept in the conversation, in a log or in a trace
- SPS-AC24 (SPS-B24): The guide names `probability_cutoff` in `firmware/speaker.yaml`, says to raise it when the speaker wakes without "Hey Jarvis" and to lower it when it misses the phrase, and that the speaker is flashed again
