# Speaker guide

How to set up, flash, update, read and restore the home speaker, a Waveshare ESP32-S3-AUDIO-Board running the firmware in `firmware/`.

You need [uv](https://docs.astral.sh/uv/), a USB cable that carries data, and Linux or a Mac with Apple silicon: ESPHome's pinned packages do not install on an Intel Mac. Run every command from the root of the repository. `uv run --project firmware --locked` runs the ESPHome and esptool versions that the repository pins, not ones installed on your machine.

In the commands, `<port>` is the board's serial port. Plug the board in and look for it:

```bash
ls /dev/cu.usbmodem*   # macOS
ls /dev/ttyACM*        # Linux
```

## 1. Set up the secrets

```bash
cp firmware/secrets.example.yaml firmware/secrets.yaml
openssl rand -base64 32   # a new API encryption key
```

Fill in `firmware/secrets.yaml`, which git ignores:

| Name | What to put there |
| --- | --- |
| `wifi_ssid`, `wifi_password` | the Wi-Fi network the speaker joins |
| `ota_password` | a password of your own, asked for by updates over the air |
| `api_encryption_key` | the output of the `openssl` command |

**Change every value.** The example's values are public: a speaker built with them has a key and a password that anyone can read in this repository.

At the voice gateway, the same key is `SPEAKER_API_KEY`, and `SPEAKER_HOST` is `homespeaker.local`.

## 2. Save the board's flash first

Do this before anything writes to the board. It reads all 16 MB of the flash, so that you can put the board back as it was.

```bash
uv run --project firmware --locked esptool --chip esp32s3 --port <port> \
    read-flash 0 0x1000000 speaker-flash.bin
wc -c speaker-flash.bin
```

`wc` must report **16777216** bytes. Any other size means the copy is incomplete: read it again.

The copy may hold Wi-Fi passwords and keys, and this repository is public, so move it out of the repository now:

```bash
mkdir -p ~/speaker-backup
mv speaker-flash.bin ~/speaker-backup/
```

**If the port does not answer**, put the board in download mode: hold BOOT, press and release RESET, then release BOOT. Look for the port again, since its name can change, and repeat the command. Press RESET afterwards to leave download mode.

## 3. Build, flash, update and read the logs

Build the firmware. The first build downloads the toolchain and takes a while.

```bash
uv run --project firmware --locked esphome compile firmware/speaker.yaml
```

Flash it over USB:

```bash
uv run --project firmware --locked esphome upload firmware/speaker.yaml --device <port>
```

Once the speaker is on the network, update it over the air. Compile first, then:

```bash
uv run --project firmware --locked esphome upload firmware/speaker.yaml --device homespeaker.local
```

The running firmware checks `ota_password`. To change that password, flash over USB.

Read the logs, over the network or over USB:

```bash
uv run --project firmware --locked esphome logs firmware/speaker.yaml --device homespeaker.local
uv run --project firmware --locked esphome logs firmware/speaker.yaml --device <port>
```

### Restore the saved copy

```bash
cp ~/speaker-backup/speaker-flash.bin .
uv run --project firmware --locked esptool --chip esp32s3 --port <port> \
    write-flash 0 speaker-flash.bin
rm speaker-flash.bin
```

## 4. Another Wi-Fi network

When the speaker cannot join the network it was built with, give it another one over USB with [Improv Serial](https://www.improv-wifi.com/): open that page in Chrome or Edge, choose to connect a device over serial, pick the board's port and enter the network. Close the log reader first, since only one program can use the port.

- The speaker keeps that network over restarts.
- Installing a firmware with any change to the configuration, or another ESPHome version, drops it: the speaker then joins the network of `secrets.yaml`.
- After a wrong password, restart the speaker and send the network again.
- The speaker restarts every 15 minutes while no client with the API key is connected, so send the network between two restarts.

The speaker never opens a Wi-Fi network of its own.

## 5. Using the speaker

Say **"Hey Jarvis"**, then speak. Saying it again during an answer stops the answer and starts a new turn. If the gateway hangs, the speaker gives up after 30 seconds (40 while it listens for a follow-up question) and is ready again.

If the speaker wakes by itself, without "Hey Jarvis", raise `probability_cutoff` in `firmware/speaker.yaml`, and if it misses "Hey Jarvis", lower it; then compile and flash the speaker again ([section 3](#3-build-flash-update-and-read-the-logs)). The [research note](research/wake-word-cutoff.rsrch.md) shows what a higher or lower value changes.

For a question that needs current information, such as news or opening hours, the speaker says `Let me check.`: the question is handed over to the [smart agent](setup-guide.md#the-smart-agent), the brain, and its text goes to the brain and to web searches. An answer that takes longer comes by Telegram instead, while the bot runs and `TELEGRAM_ACCOUNTS` names an owner; without one the speaker says that it could not finish in time. Saying "Hey Jarvis" while the speaker still waits for the brain cancels the question.

A hand-over with one search costs 3 to 4 cents, against 0.1 cent for a normal question. The sum added up from the journal leaves out the text agent's model calls of a question whose reply was pending, or that was cancelled while the brain worked on it.

| Button | What it does |
| --- | --- |
| KEY1 | mutes and unmutes the microphones; kept over a restart and a power cut |
| KEY2 | volume one step down |
| KEY3 | volume one step up |

The volume has ten steps, starts at step 6 and is kept over a restart. The lowest step is not silent.

The ring shows the first state in this table that holds:

| Ring | State |
| --- | --- |
| solid green | speaking |
| red, slow pulse | no Wi-Fi |
| orange, slow pulse | no gateway |
| solid red | muted |
| blue, slow pulse | listening again after an answer, with no "Hey Jarvis" needed |
| solid blue | listening |
| purple, fast pulse | thinking; also while an answer pauses, as after `Let me check.`, and just after an interruption, when nothing said is sent yet |
| dim white | ready |

### Talking on

After an answer to a question, the speaker listens again, so you can ask the next one without saying "Hey Jarvis". It starts shortly after the answer has played, and the ring pulses blue slowly while it listens. It waits 5 seconds for you to start speaking. It does this for up to 8 follow-up answers in a row; then say "Hey Jarvis" again, which also starts the count anew. It does not listen again after an announcement it was asked to speak.

To end a conversation, do any of these:

- say nothing: the turn ends without a sound
- say only words of ending, such as "thanks", "that's all", "never mind" or "goodbye"
- mute the microphones with KEY1, which ends the conversation: nothing more is sent from then on, also if you unmute straight away, but what you said before the press may still be answered. After unmuting, "Hey Jarvis" is heard again once the turn has ended, within a few seconds

Saying "Hey Jarvis" while the ring pulses starts your question over, as a normal one.

To turn talking on off, set `SPEAKER_FOLLOW_UP_SECONDS` or `SPEAKER_FOLLOW_UP_TURNS` to `0` for the voice gateway and start it again. The [setup guide](setup-guide.md) lists these settings and the pause before listening.

### What goes to Claude and what is kept

The speaker cannot tell who you are talking to. Whatever it hears while it listens again, a television or people talking to each other included, goes to Claude as text, never as sound, also when it was not meant for the speaker. Claude is asked to say nothing to speech that was not meant for it, and it can be wrong either way.

Words that were not meant for the speaker are not kept in the conversation, in a log or in a trace. The question journal still counts the tokens the model used, without any words.

### Checks on the board

The tests of this repository run without a board. After the first flash, check these by hand:

- The I2C scan in the start-up log lists `0x18`, `0x20` and `0x40`.
- The ring's colours match the table. Swapped red and green mean a wrong `rgb_order`.
- The microphones are loud enough; if not, raise the first two `channel_gains` in `firmware/speaker.yaml`.
- The wake word is heard while an answer plays.
- With a gateway that sends nothing after an interruption, a new turn starts within 2 seconds.
- With the gateway, an interrupted turn does not disturb the one that follows it.
- An answer plays with no gap and no cut end.
- After an answer, at a high volume too, the speaker does not take the end of its own answer for a question. If it does, raise `SPEAKER_FOLLOW_UP_PAUSE_MS`.
- With a television on, see what the speaker does while it listens again: it should stay silent and stop listening.
- "Hey Jarvis", said while the ring pulses blue, turns the ring solid blue, and what you say next is answered.
- The slow blue pulse is easy to tell from solid blue and from the other looks.

## Credits

- Wake word model `hey_jarvis`: Apache-2.0, Open Home Foundation, by Kevin Ahrendt ([micro-wake-word-models](https://github.com/esphome/micro-wake-word-models)).
- Echo canceller `aec_speexdsp`: MIT, copyright (c) 2026 matt123p, with parts of SpeexDSP and Kiss FFT under a BSD licence ([esphome-aec](https://github.com/matt123p/esphome-aec); the firmware pins a [fork](https://github.com/MichalZaniewicz/esphome-aec)).
- Settings of the echo canceller and the two codecs follow [esphome-waveshare-esp32-s3-audio-va](https://github.com/MichalZaniewicz/esphome-waveshare-esp32-s3-audio-va) (MIT).
