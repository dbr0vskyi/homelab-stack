---
task: m4-voice-gateway
complexity: complex
status: planned
specs: [docs/specs/voice-turn.spec.md, docs/specs/voice-gateway.spec.md, docs/specs/settings.spec.md, docs/specs/text-agent.spec.md, docs/specs/dev-checks.spec.md, docs/specs/overview.spec.md]
---

# Plan: the voice gateway

## 0. Hand-off

- Triage note: `docs/tasks/m4-voice-gateway.triage.md`
- Discovery hand-off: `docs/tasks/m4-voice-gateway.handoff.md`
- Specs read: `docs/specs/voice-turn.spec.md`, `docs/specs/voice-gateway.spec.md`, `docs/specs/settings.spec.md`, `docs/specs/text-agent.spec.md`, `docs/specs/dev-checks.spec.md`, `docs/specs/overview.spec.md`
- Contract with the firmware: `docs/adr/voice-connection-between-gateway-and-speaker.adr.md` and `docs/research/esphome-voice-connection.rsrch.md`. Follow them and change neither file, also not the record's `Current state`: the firmware run holds the same copies.
- Why this design: the speech stages are plain modules under `src/homespeaker/voice/` that the gateway and `voice-check` share. The connection, the turns and `say` live under `src/homespeaker/gateway/`, where each turn is one Pipecat pipeline that is cancelled to end the turn. The device and the three speech models sit behind small `Protocol` classes, so that tests use fakes and mypy checks that the real library fits the same shape.
- Extra files opened beyond the reading list: `src/homespeaker/tools.py` (whether it logs), `tests/test_agent.py` (the fake Claude), `README.md` and `docs/setup-guide.md` (which lines become false), `scripts/setup.sh` (how volumes are made), `docs/adr/remove-n8n-and-ollama-from-the-stack.adr.md` (whether it becomes false: it does not), and a search of `tests/` for assertions on an empty standard error.

**Design, settled here. Nothing below was run: check every library signature and option in the installed package before using it.**

- **Dependencies** (`pyproject.toml`, `uv.lock`): main: `pipecat-ai[silero]`, `aioesphomeapi==46.34.0`, `loguru`. Optional extra `speech`: `piper-tts` and the speech-to-text engine (both candidates until phase 2 ends; `moonshine-voice` with a platform marker for arm64 macOS and arm64 Linux, as CI is x86_64). CI and `make check` install no extra, so the engine is imported inside functions and gets a mypy override. If the libraries do not install on Python 3.14, end blocked.
- **Files**: `src/homespeaker/logs.py`; `voice/` with `audio.py`, `models.py`, `detector.py`, `speech_to_text.py`, `text_to_speech.py`, `stages.py`, `check.py`; `gateway/` with `device.py`, `pacing.py`, `turn.py`, `service.py`, `connection.py`, `control.py`, `say.py`, `health.py`; `place_names.txt`. Test fakes: `tests/fake_device.py`, `tests/fake_speech.py`. Heavy libraries are imported inside the command handlers of `cli.py` (TRAM-B31).
- **Settings**: `speaker_host: str | None`, `speaker_api_key: SecretStr | None`, `language` as a `StrEnum` with the one value `en`. Tests: defaults in `tests/test_settings.py`.
- **Logging** (`logs.py`): `configure_logging(level)` is called by `_load_settings` in `cli.py`. It sets the root level and replaces its own stderr handler, never removing other handlers. It wraps the record factory once, so that an argument that is a `VoiceAssistantAudio` message, or a `bytes` value over 32 bytes, is shown as its size: the line is still written (CFG-B8) with no audio (TURN-B18). Read every debug line of `aioesphomeapi`'s `connection.py` and `_frame_helper/` for other carriers of message content. `forward_loguru()` removes loguru's default sink and adds one (`level=0`, `diagnose=False`, `backtrace=False`) that passes each line to the stdlib logger of the same level number. The voice and gateway commands, and their tests, call it **before the first import of `pipecat`**, which logs on import.
- **Existing tests that change**: with a handler at `INFO`, the HTTP client's request lines reach standard error. Set `SPEAKER_LOG_LEVEL=WARNING` in the `api_key` fixture of `tests/test_cli.py`, the `langfuse_keys` fixture of `tests/test_tracing.py` and `test_failed_model_call_raises_one_line_cause` of `tests/test_agent.py`, which compares standard error. `tests/conftest.py` gets an autouse fixture that restores the root logger's level and handlers and the record factory. Pytest `addopts` gains `--allow-unix-socket` (asyncio and the control socket need it; TCP stays blocked), `-m "not real_models"`, and the marker `real_models` is registered. `tests/test_stack.py` gains `gateway` in its set of services.
- **Measurement** (phase 2): a temporary script in a `mktemp -d` folder, not committed. Recordings: macOS `say` with two or more English voices speaking "When is the next tram from <name>?" for each listed name, as 16 kHz mono WAV, also not committed. Candidates: Moonshine Tiny Streaming, Moonshine Small Streaming and faster-whisper `base.en`, each with the names as hints; faster-whisper with 1, 2 and 4 threads, Moonshine held to one. First check that the released `moonshine-voice` reads `MOONSHINE_ORT_SINGLE_THREAD`; if not, take `base.en`. Time each idle and with one busy process per core. Compare names with `homespeaker.trams.stops.fold`. Take the smallest by size on disk that writes every name, else the one that writes most; take the thread count with the lowest time under load. Also time the voice (first audio and all of a two-sentence answer) and the detector (per chunk), idle and loaded, and note the peak memory of the chosen set. The records name the Mac by hardware model, chip and macOS version, never by host name, and say that the Pi is still to be measured. If the models cannot be downloaded, end blocked: no model is chosen without numbers.
- **Place names**: `src/homespeaker/place_names.txt`, one name per line, `#` comments and blank lines skipped, holding Salwator, Rondo Mogilskie and Bronowice. Read when the transcriber is built. A missing file stops the start; an empty one gives no hints.
- **Models** (`models.py`): all under `<SPEAKER_DATA_DIR>/models/<name and version>/`, no new setting. A file that is there is used with no network call (for faster-whisper, local files only). A missing one is downloaded under a temporary name and renamed when whole (the voice's two files with `urllib`, from pinned addresses; the engine's model with its own downloader). `python -m homespeaker.voice.models` fetches them for the real-model test.
- **Recorder** (`detector.py`): `SileroVADAnalyzer` behind a `Protocol` that says per chunk whether speech is going on, with `reset()` between turns; confidence, start time and volume at Pipecat's defaults, end pause `stop_secs=1.0`. Constants: 5 s to the first speech, 15 s from where speech began, counted in received samples; a wall-clock guard of 5 s and 20 s ends a turn whose audio stops arriving. It keeps at most 1 s of audio before the speech, so the buffer is bounded. It also reports the trailing silence.
- **Speech-to-text**: `transcribe(pcm: bytes) -> str` on the chosen engine with an explicit thread count, the language and all hints, from memory, never a file. One worker thread per model. A transcript with no letter or digit once bracketed sound labels are removed is no words.
- **Piper**: one long-lived process started with the models, run with `sys.executable -m <module of the installed command line>`. The answer's line breaks become spaces and it is split after `.`, `!` or `?` followed by a space; one sentence per input line. To know where a sentence's audio ends, take the first of these that the installed command line offers: (1) a line it writes after each input line's audio, used as the end marker; (2) else `--output-dir` in a temporary folder, writing after each sentence a short filler line, so that the sentence's file is whole when the next file exists (answer audio only, deleted once read). If neither exists, end blocked. Never load the voice per answer (GATE-B9) and never import Piper. A cancelled turn does not cancel the task reading a sentence, so no old audio stays in the pipe; a sentence that takes over 20 s, or a dead process, is killed and started anew at the next use. Resample to 16 kHz when the voice's rate differs.
- **Stages** (`stages.py`): timed functions for transcribe, answer and speak, returning `StageTime(name, started_ns, ended_ns)` (a new dataclass in `records.py`) named `speech-to-text`, `agent`, `text-to-speech`. `send_trace` gains `stages: Sequence[StageTime] = ()`: one child span per stage, never a root attribute, and the root spans them too, so no existing test of `tests/test_tracing.py` or `agent_evaluation.py` changes. The agent runs `run_turn` with `default_tools` in a thread, in a task that cancelling the turn does not cancel. Its trace is sent once, after the answer is spoken or the turn has ended, in a background task that the next turn does not wait for. An exception other than `ModelCallError` becomes a `FailedTurn` whose cause is the error's type, so it is traced too.
- **Device** (`device.py`): `DeviceClient` is a `Protocol` of the `APIClient` methods used; `make_device(settings)` returns `APIClient(host, 6053, None, noise_psk=key)`, which mypy checks against it. The fake implements it with the library's own types and errors, accepts only the right key, can be switched off and dropped, holds 16 KiB of answer audio drained at 32000 bytes per second, and offers `wake`, `send_speech`, `barge_in` and the `speak` action (contract points 1 to 5).
- **Turn** (`turn.py`): one `Pipeline` per turn run by a `PipelineTask`, with no idle timeout: recorder, transcription, agent, speech, device output, each a `FrameProcessor` over Pipecat's audio, transcription and text frames; incoming chunks queue in a bounded buffer. Each processor catches its own errors, so Pipecat never logs them. Events: `RUN_START` after `handle_start` has returned 0; `STT_VAD_END` when the recording ends; before the first audio `TTS_START` with a fixed text, `TTS_STREAM_START` and `TTS_END` with a fixed URL; then audio, `TTS_STREAM_END`, `RUN_END`. No answer: `STT_VAD_END`, `RUN_END`.
- **Apology**: "Sorry, I cannot answer that at the moment.", synthesized once at start and kept in memory. The deadline is 20 s minus the trailing silence after the recording ends, until the first answer audio is sent. A failure or the deadline cancels the pipeline and speaks the apology once, also after part of an answer was sent.
- **Ending** (`service.py`): one current turn. A `barge_in` event of type `wake_word` or a stop request ends it and sends what closes it (`STT_VAD_END` if not sent, `TTS_STREAM_END` if a stream is open, `RUN_END`). A new start request or a lost connection ends it and sends nothing. The end acts on the turn that was current when the signal arrived. In `client.py`, check what `handle_stop`'s `abort` means: a stop request ends the turn, an end of audio only ends the recording.
- **Pacing** (`pacing.py`): chunks of 1024 bytes; keep the time until which sent audio plays and send only while the unplayed bytes stay within 8192, half the device's buffer, so that network delay cannot overflow it.
- **Logging of words**: transcripts, answers and `say` texts only at `DEBUG`; a warning names the stage and the error's type, never its message.
- **Connection** (`connection.py`): connect with a 10 s limit per try; after a loss or failure wait 1, 2, 4, 8, 16, then 20 s, so tries start at most 30 s apart; after `InvalidEncryptionKeyAPIError` (also a malformed key) wait 30 s. Two flags give the log lines of GATE-B5 and GATE-B6 and reset on success, which is logged once at `INFO`. On connect, find the event entity `barge_in` and the action `speak`, subscribe to states and to the voice assistant; a missing one is a warning.
- **Start and stop**: check the three settings, open the control socket, load the models in a thread, then connect, so no turn arrives while they load. A model that cannot be fetched or loaded is logged once and the command exits 1; Compose starts it again. `SIGTERM` and `SIGINT` disconnect and remove the socket. A socket file nobody answers is removed; if one answers, a second gateway exits.
- **Control socket** (`control.py`): `~/.local/share/homespeaker/run/gateway.sock`, mode 600, one JSON line in and one out, for `say` and `health`. Tests set a short path under `/tmp`, as a Unix socket path has about 100 characters at most. `health.py` (`python -m homespeaker.gateway.health`, 5 s limit) exits 0 only on the answer `ready`.
- **say** (`say.py`): use the socket; only when nothing listens there, connect to the device, take the voice assistant and serve its own `say` turn. The gateway refuses while a turn is under way; else it calls `speak`, serves the turn with phrase `say` (ignore its audio, `STT_VAD_END` at once), and drops the request after 5 s with no turn or when a wake word comes first.
- **Container**: `config/gateway/Dockerfile` on `python:3.14-slim` with uv, `uv sync --locked --no-dev --extra speech`, a user of uid 1000 (the first user of Raspberry Pi OS) owning `/data` and the socket folder, `USER` set, plus any system library the engine needs to import. A root `.dockerignore` excludes everything but `pyproject.toml`, `uv.lock`, `src/` and the three files the thermal exporter's build copies. Compose: service `gateway`, profile `gateway`, `network_mode: host` (so a `.local` address resolves; nothing listens on TCP), `deploy.resources.limits.memory: 1G` (twice the measured peak if that is over 512 MB), `cpu_shares: 2048`, `restart: unless-stopped`, the settings listed one by one in `environment` (never the whole `.env`), `SPEAKER_DATA_DIR=/data`, the external volume `homelab_gateway_data` at `/data`, a bind of the host's socket folder, and a health check (30 s interval, 10 s timeout, 3 retries, 15 min start period). `scripts/lib/services.sh` creates the volume and the socket folder and starts the service when `ENABLE_GATEWAY=true`; `.env.example` gains that line and the three settings. Try `docker compose --profile gateway build` and report it in the code report.
- **voice-check**: accepts 16-bit PCM WAV, mono or stereo, any rate, converted in memory; prints `Transcript:`, `Answer:` and one time per stage on standard output; writes no audio; traces after printing.
- **Real-model test**: `tests/test_real_models.py`, marked `real_models`, carries no criterion id, so `make check` leaves it out and section 3 does not run it (it needs fetched models and the extra). It speaks each place name with Piper and transcribes it. Run it once by hand with `uv run pytest -m real_models` and report it.

**The hand-off's traps and detail rows.** Debug dump of audio, loguru: Logging (R2, R16). Piper in process and threads: Piper (R7). Apology as audio: Apology (R9). Hints and threads: Speech-to-text (R17). `say` into the container: Control socket and Container (R13, R15). Blocking trace and agent: Stages (R4, R9). Tram download during a turn: it may end in the apology, the call goes on and fills `/data`, which the volume keeps (R9, R15). Event before start request: Ending (R10). Silero's short stop: Recorder (R5). Ignored `*.wav`: tests make their WAV files in `tmp_path`. Root attributes: Stages (R4). U9: Models and Start (R12). U10: Recorder (R5). U11: names above (R15, R17). U12: voice-check (R14). U13: Device and the `addopts` line (R18). U14: Container (R15). U15: `.dockerignore` (R15).

**Cases no criterion asks for.** These are ordinary error handling and claim no new behaviour.

- `say`: blank text is refused like a blank question of `ask` (exit 2). Missing device settings without a gateway are named (exit 2). Busy, unreachable, rejected key, no `speak` action, no turn or models loading: one line on standard error, exit 1 (R13).
- `voice-check`: missing key, unreadable or unsupported file: one line, exit 2. No words: says so, no model call, exit 1. Failed model call or speech stage: one line, exit 1. It loads its own models beside a running gateway, for the length of one run (R14).
- Gateway: a model that fails to load and a malformed key: above. A restored connection: one `INFO` line. The client library's own per-try lines are written by level (CFG-B8) and are not the gateway's line. A `.local` address: host network (R11).
- Turns: a wake word while models load cannot arrive; audio after listening ended is ignored; one apology (R9); sentence splitting and wording above; a tool that runs on finishes in its thread and is traced (R4); answers and `say` texts at `DEBUG` (R16).
- Place-name list: above; an engine's hint limit is far above three names (R17).
- Models: a new version has a new folder, a partial download is never read, a removed volume is fetched again, and the volume is external like the others (R12, R15).
- `README.md` and `.env.example`: phase 7 (R15). The n8n record: its decision stands and no line of it becomes false. The research note on libraries stays as the record of what was read.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 9 | `SPEAKER_HOST`, `SPEAKER_API_KEY` (a secret) and `SPEAKER_LANGUAGE` (only `en`) are settings, shown by `config`, the key masked everywhere | CFG-B2, CFG-B4, CFG-B5, CFG-B6, CFG-B7, CFG-AC2, CFG-AC5, CFG-AC7 |
| R2 | AC 12 | Every command writes exactly the log lines of the program and its libraries at `SPEAKER_LOG_LEVEL` or higher, keys masked | CFG-B8, CFG-B5, CFG-AC8 |
| R3 | - | The test of the blank question of `ask` carries the criterion it proves | AGT-B38, AGT-AC37 |
| R4 | AC 2 | A turn or `voice-check` run that asked the agent is traced once, however it ends, with the transcript, the outcome and the times of the stages that ran, and no audio; a turn that did not ask it sends nothing | TURN-B21, TURN-B22, AGT-B37, TURN-AC21, TURN-AC22, AGT-AC36 |
| R5 | AC 1, AC 4, AC 5 | The speech after a wake word is the recording; it ends after the end pause or at 15 seconds of speech; with no speech within 5 seconds, or no word written, the turn ends with no model call | TURN-B1, TURN-B2, TURN-B3, TURN-B4, TURN-AC1 to TURN-AC4 |
| R6 | AC 1, AC 2 | The text agent, with all its registered tools, answers the transcript and the answer is spoken on the device | TURN-B5, TURN-B6, AGT-B9, AGT-B20, AGT-B28, TURN-AC5, TURN-AC6 |
| R7 | AC 3 | Speech is made by Piper as a process of its own, an optional dependency with no Piper code in the repository, and the first sentence's audio is sent before the last sentence is synthesized | TURN-B7, TURN-B23, TURN-B26, TURN-B27, TURN-AC7, TURN-AC23, TURN-AC26, TURN-AC27 |
| R8 | AC 1 | The device is told to stop listening and that the turn has ended; audio is 16 kHz, 16 bit, mono and never exceeds what the device can hold | TURN-B8, TURN-B9, TURN-B10, TURN-B11, TURN-AC8 to TURN-AC11 |
| R9 | AC 6 | A failed agent or speech model, or no answer audio 20 seconds after the speech ended, makes the device say one sentence that it cannot answer at the moment, and the next turn works | TURN-B12, TURN-B13, TURN-AC12, TURN-AC13 |
| R10 | AC 7 | A wake word, a stop or a new start ends the turn under way, and nothing of an ended turn's answer is spoken | TURN-B14, TURN-B15, TURN-AC14, TURN-AC15 |
| R11 | AC 8, AC 9 | `homespeaker gateway` refuses to start without its three settings, connects out with encryption, listens on no TCP port, reconnects at most 30 seconds apart, logs a loss and a rejected key once each as the spec says, and drops the turn of a lost connection | GATE-B1 to GATE-B8, GATE-AC1 to GATE-AC8 |
| R12 | AC 11 | Each speech model is loaded once, and models that have been fetched are read from disk with no download | GATE-B9, GATE-B19, GATE-AC9, GATE-AC19 |
| R13 | AC 10 | `homespeaker say` speaks a text on the device, through a running gateway or by itself, never interrupting a turn; a `say` turn nobody asked for ends unanswered | GATE-B10 to GATE-B13, GATE-AC10 to GATE-AC13 |
| R14 | AC 10 | `homespeaker voice-check` runs a WAV file through the three stages without a device and prints the transcript, the answer and the three times | TURN-B24, TURN-B25, TURN-AC24, TURN-AC25 |
| R15 | AC 11 | `docker-compose.yml` defines the `gateway` service under its own profile with a memory limit, no published port, a health check, a user that is not root and a named volume | GATE-B14 to GATE-B19, SYS-B1, GATE-AC14 to GATE-AC19, SYS-AC1 |
| R16 | AC 12 | No audio of a recording is written to a file or a log line or sent to another computer, and no line above `DEBUG` quotes a transcript | TURN-B18, TURN-B19, TURN-B20, TURN-AC18, TURN-AC19, TURN-AC20 |
| R17 | AC 13 | Speech-to-text, chosen by measurement, gets every name of the repository's place-name list as a hint and speaks the language of the settings, as does the voice | TURN-B16, TURN-B17, TURN-AC16, TURN-AC17 |
| R18 | - | The checks need no sound device and no model, and the tests marked as using real speech models run only when asked for | DEV-B7, DEV-B8, DEV-B9, DEV-AC8, DEV-AC9 |

## 2. Phases

### Phase 1: Libraries, settings and logging

Goal: the new libraries install on Python 3.14 (R7, R18), the three settings exist (R1), the log level picks the lines of the program and its libraries without ever printing audio (R2, R16), and tests may open Unix sockets while the network stays blocked (R18). The existing blank-question test is tagged `AGT-AC37` (R3).
Weight: light

### Phase 2: Measure the speech models and choose

Goal: the place-name list exists, the three speech-to-text candidates, the voice and the detector are timed on the run's Mac, idle and under CPU load, the speech-to-text model is chosen by the record's rule, the losing engine leaves the dependencies and the three records hold the numbers (R17). This phase ends before any speech-to-text code is written.
Weight: heavy (long-running)

### Phase 3: Speech stages

Goal: models are fetched once into the data folder (R12), and there are tested modules for hinted speech-to-text (R17), speech from a Piper process sentence by sentence (R7), the end of a recording (R5), 16 kHz audio and the reading of a WAV file (R8, R14).
Weight: heavy (many-tests)

### Phase 4: Answering, tracing and voice-check

Goal: a transcript is answered by the agent and the turn is traced with stage times (R4, R6), and `homespeaker voice-check` runs end to end without a device (R14).
Weight: light

### Phase 5: A spoken turn against the fake device

Goal: a fake device with the library's API drives one Pipecat pipeline per turn, which follows the contract's events, paces the audio, apologises, gives way to a new wake word and keeps audio and transcripts private (R4, R5, R6, R7, R8, R9, R10, R16).
Weight: heavy (large-context)

### Phase 6: Connection, say and the gateway command

Goal: `homespeaker gateway` loads its models once, connects and reconnects, answers its Unix socket for `say` and the health check, and `homespeaker say` works with and without a running gateway (R11, R12, R13, R15).
Weight: heavy (many-tests)

### Phase 7: Container and documents

Goal: the `gateway` Compose service is built and listed (R15), the real-model test exists and is off by default (R18), and the Piper record, `README.md` and the setup guide say what the system now does (R7, R15).
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `docs/adr/piper-runs-as-a-program-of-its-own.adr.md`: new decision record on how Piper (GPL-3.0) is used, which the task asks for.
- `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md`: gets the Mac, the times of each candidate and the chosen model; its `Current state` says that no library is declared and no time measured.
- `docs/adr/piper-voice-en-us-ryan-low.adr.md`: gets the voice's times; its `Current state` says that no library and no voice are declared.
- `docs/adr/silero-vad-detects-the-end-of-speech.adr.md`: gets the detector's time and the end pause; its `Current state` says that no detector is declared.
- `README.md`: says the project stops at the text agent, lists the services without the gateway and says `uv sync` installs all dependencies.
- `docs/setup-guide.md`: says `uv sync` installs every dependency and has nothing on the gateway, `say` or `voice-check`.
