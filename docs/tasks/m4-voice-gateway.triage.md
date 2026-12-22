# Triage: m4-voice-gateway

## Task

Source: `docs/tasks/m4-voice-gateway.task.md`. A service, `homespeaker gateway`, takes speech from the home speaker over ESPHome's native API, turns it into text on the Pi, asks the text agent and speaks the answer on the same device.

## Acceptance criteria

1. When the device reports a wake word, the gateway receives the speech that follows, finds its end by silence, and answers with speech on the same device.
2. The answer comes from the text agent with all its tools, and the turn's trace holds the transcript, the answer and the time taken by speech-to-text, the agent and text-to-speech, and never audio.
3. The first sentence of an answer starts to play before the last one has been turned into speech.
4. When no speech follows the wake word within 5 seconds, the turn ends without an answer and without a call to Claude.
5. A turn records at most 15 seconds of speech.
6. When the agent or a speech model fails, or a turn takes longer than 20 seconds to give its first sound, the speaker says one short sentence that it cannot answer now, and the next turn works.
7. A wake word during an answer stops the answer and starts a new turn.
8. When the connection to the device is lost, the gateway connects again by itself, waiting at most 30 seconds between tries, and logs each loss once.
9. The device's address and its encryption key are settings; the key is a secret, is never printed, and the gateway refuses to start without it.
10. `homespeaker say "<text>"` speaks a text on the device, and `homespeaker voice-check <file.wav>` runs a recording through speech-to-text, the agent and text-to-speech without a device and prints the transcript, the answer and the time of each stage.
11. The gateway runs as a service of `docker-compose.yml` under its own profile, with a memory limit, no published port, a health check, a user that is not root, and its models in a named volume so that a restart downloads nothing.
12. Speech recordings are never written to disk or sent anywhere, and transcripts appear in logs only at the DEBUG level.
13. Place names the user asks about, such as Salwator, Rondo Mogilskie and Bronowice, are given to speech-to-text as hints where the chosen model supports it, and the list is a file in the repository.

## Intent

- Goal: the owner asks the home speaker a question aloud and hears the agent's answer, with speech handled on the Pi, the Claude API as the only paid provider, and no speech recording kept.
- In scope: `homespeaker gateway` built on Pipecat; speech-to-text (Whisper `base.en` or Moonshine) and text-to-speech (Piper) running locally; the connection to the device with `aioesphomeapi`; the commands `say` and `voice-check`; the Compose service; the language as a setting; tests against a fake device that use no network, sound device or real model, and a separate marked test with real models that is off by default; a spec and decision records that say why each model is chosen, with measured times; a decision record on how Piper (GPL-3.0) is used.
- Out of scope: the speaker's firmware (`docs/tasks/m5-speaker-firmware.task.md`); wake word detection in the gateway; Home Assistant; any port opened or published by the gateway and any remote access to it; memory or a follow-up question without a new wake word; languages other than English; paid speech services and other model providers; new agent tools or changes to what the agent answers; Kokoro.
- Assumptions:
  - A1: "with all its tools" means the tools the text agent has registered when the gateway runs; this task registers no new tool (`default_tools` registers only the date and time tool on this branch). If wrong: wiring the tram departures tool into the agent is added to this task.
  - A2: the language setting accepts only English for now, and another value is an invalid setting. If wrong: model choice, voice and agent instructions must follow the language.
  - A3: the gateway refuses to start without the device address and without `ANTHROPIC_API_KEY` too, as `homespeaker ask` does for the key (AGT-B2). If wrong: the start-up rules of the gateway are rewritten.
  - A4: each turn is independent; nothing of an earlier turn is given to the agent. If wrong: conversation state and its life are new behaviours.
  - A5: a first connection that fails is retried and logged like a lost connection, and a turn that is under way when the connection is lost is dropped without being resumed. If wrong: the connection and turn behaviours are rewritten.
  - A6: "the machine at hand" for the measured times is the machine the run works on, and the documents name it; times on the Pi are measured later by the owner. If wrong: the model choice rests on times that do not hold on the Pi.
  - A7: the gateway is verified against the fake device only; a check on the real board follows flashing, by the operator. If wrong: the task cannot be called done without the m5 firmware and the board.

## Existing documents

- `docs/specs/text-agent.spec.md`: the agent's turn, its tools, its limits on model calls (AGT-B21, AGT-B22), its spoken-style instructions (AGT-B6) and the trace of a typed turn (AGT-B15 to AGT-B19, AGT-B23 to AGT-B27); says nothing about speech or stage times
- `docs/specs/settings.spec.md`: the settings, their defaults, invalid values and the hiding of secrets (CFG-B5); no device or speech setting
- `docs/specs/overview.spec.md`: names the voice gateway in its Purpose; SYS-B1 and SYS-AC1 allow exactly eight Compose services, none of them the gateway; SYS-B2 keeps the tailnet node from publishing anything
- `docs/specs/dev-checks.spec.md`: `make check`, CI and tests without network (DEV-B7)
- `docs/specs/tram-departures.spec.md` (in the capability list): departures and stop names; nothing about speech
- `docs/specs/evaluation.spec.md` (in the capability list): golden cases for text answers; nothing about speech
- `docs/adr/python-version-3-14.adr.md`: Python 3.14; its assumption A1 leaves installing `pipecat-ai[silero]` to be checked in milestone 4
- `docs/adr/python-project-at-the-repository-root.adr.md`: the gateway is a module of the one package, its container builds from the root; assumption A1 on one shared dependency set
- `docs/adr/remove-n8n-and-ollama-from-the-stack.adr.md`: the gateway is never exposed with Tailscale Funnel; to be revisited when the gateway service is added to the Compose file
- `docs/tasks/m5-speaker-firmware.task.md`: the device's side of the same connection (wake word "Okay Nabu", playback, barge-in, encryption key)

No criterion contradicts an accepted decision record. No spec is marked as architectural.

## Uncertainties

- U1 actors: what does a wake word do while the gateway is still listening to or working on the last one, before any answer plays? Shapes the turn behaviours, as criterion 7 speaks only of "during an answer". Route: owner
- U2 actors: what does `homespeaker say` do while the gateway service holds the device's voice connection or an answer is playing? Shapes whether `say` connects by itself, is refused or interrupts; depends on what the device's API allows. Route: source
- U3 limits: when speech is still going on at 15 seconds, is the recorded part answered or the turn given up? Shapes the behaviour of criterion 5. Route: owner
- U4 limits: from which moment do the 20 seconds to the first sound of criterion 6 count? Shapes when the apology is spoken; two model tries of 15 seconds (AGT-B22) can pass it. Route: owner
- U5 failures: what happens when something is heard but speech-to-text returns no words? Shapes whether Claude is called and what the speaker says. Route: owner
- U6 failures: what does the gateway do when the device rejects the encryption key? Shapes the reconnect behaviour: keep trying or stop. Route: owner
- U7 side effects: which turns are traced besides an answered one: no speech, no words, failed, timed out, interrupted, and `voice-check`? Shapes what leaves the Pi for Langfuse and what happens to an abandoned agent call. Route: owner
- U8 life cycle: what does the health check of criterion 11 report as unhealthy: a stopped process, models not loaded, or also a device that cannot be reached? Shapes the health behaviour. Route: owner
- U9 life cycle: how are the models fetched into an empty volume, and what happens when the download fails on the first start? Detail of start-up. Route: plan
- U10 terms: how long a silence ends the speech, and what counts as speech rather than noise? Detail of the end detection. Route: plan
- U11 names: the variable names of the new settings, the profile and volume names and the path of the place-name file; the names must agree with the firmware's secrets where they share a value. Detail of naming. Route: plan
- U12 data: which WAV formats does `voice-check` accept, and does it refuse or convert others? Detail of the command. Route: plan
- U13 dependencies: how does a fake device "speak the same API" while tests open no network connection (DEV-B7)? Detail of the test design. Route: plan
- U14 limits: the memory limit of the service, given the loaded models and Tempergraph on the same Pi. Detail of the Compose service. Route: plan
- U15 side effects: how is `.env` kept out of the image when its context is the repository root, which has no `.dockerignore`? Detail of the image build. Route: plan

## Gaps

- G1 spec gap: the voice turn (wake word, listening, end by silence, no speech, 15-second limit, answer on the device, a new wake word during an answer). No spec owns it yet: a new voice gateway capability. Searched `docs/specs/` for "speech", "wake", "voice", "gateway": only the Purpose of the overview and "voice assistant". Findable
- G2 spec gap: speaking an answer sentence by sentence, and the one sentence said when the agent or a speech model fails or the first sound is late. Owner: the new voice gateway capability. Searched `docs/specs/` for "speech", "sentence", "spoken": only AGT-B6 on the answer's length. Findable
- G3 spec gap: speech-to-text and its place-name hints. Owner: the new voice gateway capability. Searched `docs/specs/` for "transcri", "whisper", "hint": nothing. Findable
- G4 spec gap: the connection to the device (encrypted, outgoing only, reconnect, one log line per loss, refusal to start without the key). Owner: the new voice gateway capability. Searched `docs/specs/` for "device", "reconnect", "esphome": nothing. Findable
- G5 spec gap: the commands `homespeaker say` and `homespeaker voice-check`. Owner: the new voice gateway capability. Searched `docs/specs/` for "say", "voice-check", "wav": nothing. Findable
- G6 spec gap: keeping recordings off disk and network, and transcripts out of logs above DEBUG. Owner: the new voice gateway capability. Searched `docs/specs/` for "recording", "audio", "transcript": nothing. Findable
- G7 spec gap: the gateway's Compose service (own profile, memory limit, no published port, health check, not root, models kept in a volume). Owner: the new voice gateway capability. Searched `docs/specs/` for "health", "volume", "container": nothing. Findable
- G8 spec update: the services of the stack. `docs/specs/overview.spec.md` (SYS-B1, SYS-AC1) lists exactly eight and criterion 11 adds one; its Purpose also has to name the new spec. Findable
- G9 spec update: the settings for the device address, the encryption key and the language. `docs/specs/settings.spec.md` (CFG-B2) lists none of them. Findable
- G10 spec update: the effect of the log level. `docs/specs/settings.spec.md` defines `SPEAKER_LOG_LEVEL` but states no effect on which lines are logged, and a search of `src/` for "basicConfig" and "setLevel" finds none; criterion 12 depends on it. Findable
- G11 spec update: the trace of a spoken turn, with the transcript, the answer, the time of each of the three stages and no audio. `docs/specs/text-agent.spec.md` owns tracing (AGT-B15 to AGT-B17) and states no stage times. Findable
- G12 existing behaviour: a turn also answers that it could not finish when the model's reply is refused, cut off or holds no words (`src/homespeaker/agent.py`); the speaker will say this. Owner: `docs/specs/text-agent.spec.md`, where AGT-B13 states it only for the limit of tool rounds. Findable
- G13 existing behaviour: `homespeaker ask` refuses an empty question with code 2 (`src/homespeaker/cli.py`), the rule next to an empty transcript and an empty `say` text. Owner: `docs/specs/text-agent.spec.md`; searched `docs/specs/` for "empty question", "question is empty": nothing. Findable
- G14 spec update: a marked test with real models that the checks leave out by default. `docs/specs/dev-checks.spec.md` (DEV-B1, DEV-B7) says nothing about tests left out. Findable
- G15 research needed: what ESPHome's native API and `aioesphomeapi` give a client that is not Home Assistant: audio in both directions, a wake word during playback, stopping playback, and speech sent without a wake word (for `say`) with no port opened. Owner: the new voice gateway capability. Searched `docs/research/` for "esphome", "voice": nothing. Findable
- G16 research needed: the speech-to-text model (Whisper `base.en` or Moonshine), the Piper voice and the silence detector, with their hint support and measured times, and whether `pipecat-ai` with them installs on Python 3.14 (assumption A1 of `docs/adr/python-version-3-14.adr.md`). Owner: the new voice gateway capability. Searched `docs/research/` and `docs/adr/` for "whisper", "moonshine", "piper": no choice recorded. Findable
- G17 decision needed: how Piper (GPL-3.0) is used by this MIT repository. No spec or decision record owns it; searched `docs/adr/` for "GPL", "licence", "license", "piper": only the wheel named in the Python version record. Owner decision

## Owner decisions

- G17: How may this MIT repository use Piper, which is GPL-3.0?
  - Options: a) run Piper as a separate program that the gateway calls, installed as an optional dependency, with no Piper code copied into the repository; b) import `piper-tts` as a library and record that the built image as a whole is under GPL terms
  - Default: a
  - If wrong: the text-to-speech adapter is rewritten as a library call, or the reverse, and the record is replaced
- U1: What should a new wake word do while the gateway is still listening or preparing the last answer?
  - Options: a) drop the earlier turn and start a new one, as during an answer; b) ignore it until the earlier turn has ended
  - Default: a
  - If wrong: a user cannot restart a misheard question, or loses one by a false wake word
- U3: When the user is still speaking after 15 seconds, what happens?
  - Options: a) answer what was recorded in those 15 seconds; b) give up the turn and say that it cannot answer now
  - Default: a
  - If wrong: the agent answers a cut-off question, or a long question gets no answer
- U4: From which moment do the 20 seconds to the first sound count?
  - Options: a) from the end of the recorded speech; b) from the wake word
  - Default: a
  - If wrong: the apology comes later or earlier than wanted, by up to the length of the recording
- U5: When speech-to-text finds no words in what was recorded, what happens?
  - Options: a) end the turn silently without calling Claude, as with no speech; b) say that it cannot answer now, without calling Claude
  - Default: a
  - If wrong: the user gets no sign that they were not understood
- U6: When the device rejects the encryption key, what should the gateway do?
  - Options: a) log it and keep trying as after a lost connection; b) log it and exit with an error
  - Default: a
  - If wrong: a wrong key goes unnoticed behind a running service
- U7: Which turns send a trace to Langfuse?
  - Options: a) every turn that called the agent, including failed, timed-out and interrupted ones and `voice-check`; b) only answered turns of the gateway; c) every turn that started, including those without speech or words
  - Default: a
  - If wrong: failures that never reached the agent are invisible, or unwanted data is sent
- U8: When should the gateway's health check report unhealthy?
  - Options: a) when the gateway process is stuck or its models are not loaded, whatever the device does; b) also when the device has not been reachable for some minutes
  - Default: a
  - If wrong: an unreachable speaker does not show in the service's health

## Route

- Deliver: code
- Route: discovery
