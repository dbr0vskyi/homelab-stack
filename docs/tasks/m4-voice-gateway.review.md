# Review: m4-voice-gateway

## Findings

1. `src/homespeaker/voice/speech_to_text.py:74` not blocking: speech-to-text has one worker thread and no time limit, and its work goes on after the turn has apologised or ended, so a later turn's transcription waits behind it. A transcription that takes well over 20 seconds, or hangs, makes the following turns apologise too, against criterion 6 and TURN-B13, and only a restart ends a hang. Piper has a per-sentence limit and is restarted; this stage has nothing like it, and the tests only cover a transcriber that raises
2. `src/homespeaker/gateway/connection.py:118` not blocking: when the device closes the connection and gives a reason, `aioesphomeapi` writes its own INFO line "Device requested disconnect, reason: ..." (`log_errors=False` does not suppress it), so at the default level that loss leaves two lines, where criterion 8 and GATE-B5 ask for one. The fake device has no such case
3. `src/homespeaker/gateway/service.py:184` not blocking: on SIGTERM, `close` waits without limit for each turn's agent call and trace, and the Compose service sets no stop grace period. A stop during a call that lasts more than Docker's 10 seconds ends in SIGKILL, which loses that trace and skips the closing of Piper
4. `src/homespeaker/voice/models.py:96` not blocking: a fetch that is killed (a stop or restart during the first start's download) leaves its `.partial` folder in the volume, and no later start removes it, so each such stop can leave up to a model's size behind
5. `docker-compose.yml:270` not blocking: the control socket works only when the host account that owns this folder is uid 1000. With another uid the gateway gets a `PermissionError` when it makes the socket, which `run` does not catch, so it ends with a traceback and is restarted again and again. The setup guide says the container runs as user 1000, not that the host account must be that user
6. `src/homespeaker/cli.py:39` not blocking: every command that reads the settings now configures logging at INFO by default, so `ask`, `eval` and `trams next` also print library lines, such as the HTTP client's request lines, to standard error, where they wrote none before. CFG-B8 asks for this; the older tests now set `WARNING` to keep their output
7. `src/homespeaker/voice/audio.py:11` not blocking: `numpy` and `pipecat_resampler` are imported directly but `pyproject.toml` declares neither; both arrive only through `pipecat-ai`
8. `CHANGELOG.md:8` not blocking: the Unreleased section has no entry for the voice gateway, `homespeaker say` or `homespeaker voice-check`

## Examined


1. `src/homespeaker/gateway/turn.py:326` the recorder stage takes the audio after a start request, the recorder ends it on the end pause, and the answer goes back to the same device; `tests/test_gateway_turn.py` covers this against the fake device
2. `src/homespeaker/gateway/turn.py:150` a turn that asked the agent is traced once with the transcript, the outcome and the times of the stages that ran; the agent is built with `default_tools`; the trace gets no audio
3. `src/homespeaker/gateway/turn.py:375` text-to-speech pushes one piece per sentence while the device stage plays; `tests/test_gateway_turn.py:108` shows the first piece arriving before the second is made
4. `src/homespeaker/voice/detector.py:170` with no speech after 5 seconds plus the detector's delay the recording is empty, so no model is called; `tests/test_gateway_turn.py:91` covers it
5. `src/homespeaker/voice/detector.py:169` the recording is cut 15 seconds after the speech began, with up to 1 second of lead before it
6. `src/homespeaker/gateway/turn.py:191` a failed stage or a passed deadline leads to the apology, whose audio is made at start; `tests/test_gateway_failures.py:45` covers raising stages; see finding 1 for a slow speech-to-text
7. `src/homespeaker/gateway/service.py:137` the `barge_in` wake word ends the turn under way and closes it on the device, and the next start request begins a new one
8. `src/homespeaker/gateway/connection.py:26` delays up to 20 seconds with a try limit of 10, and 30 after a rejected key; one gateway line per loss; see finding 2
9. `src/homespeaker/cli.py:193` `gateway` exits 2 naming each missing setting before anything is loaded or connected; the key is a `SecretStr`, shown masked by `config`
10. `src/homespeaker/voice/check.py:50` `voice-check` prints the transcript, the answer and three stage times with no device; `say` goes through the gateway's socket or connects itself
11. `docker-compose.yml:241` the `gateway` service has its own profile, a 1600M limit, no published port, a health check and a named volume for `/data`; the image switches to a non-root user
12. `src/homespeaker/logs.py:32` audio in log arguments is replaced by its size; no code path read here writes a recording to a file; transcripts are logged at DEBUG only
13. `src/homespeaker/voice/speech_to_text.py:86` the names of `src/homespeaker/place_names.txt` are passed to faster-whisper as `hotwords`

## Earlier review

1. `src/homespeaker/voice/detector.py:24` not blocking: the 20 s wall-clock limit on a whole recording equals the 5 s wait for speech plus the 15 s of speech, with no margin, and it starts before the device has sent any audio. When speech begins close to 5 s and lasts about 15 s, the limit ends the recording before the last fraction of a second (the device's start delay) has arrived
2. `docker-compose.yml:270` not blocking: the gateway runs as uid 1000 and writes its socket into a folder of the host user. If that user is not uid 1000, or Docker created the folder as root because the setup script did not run first, `control.serve` raises `PermissionError`, which `run` does not catch (`src/homespeaker/gateway/service.py`, line 266), and the service restarts in a loop. The setup guide says the gateway runs as user 1000 but not that the host user must be that user
3. `src/homespeaker/gateway/service.py:185` not blocking: on SIGTERM `close` waits without a limit for the agent call of an ended turn, which can take longer than Docker's default 10 s before it kills the container (the service sets no `stop_grace_period`). That question's trace is then lost and Piper is not closed
4. `src/homespeaker/gateway/say.py:238` not blocking: when `say` connects by itself and the connection drops after the `speak` action was called and before the turn starts, the command reports that the speaker is busy instead of that the connection was lost
5. `tests/test_gateway_failures.py:43` not blocking: the failure cases are the model call, speech-to-text and text-to-speech. No case makes the speech detector fail, although the spec counts it among the speech models whose failure must be answered with the apology
6. `pyproject.toml:19` not blocking: the code imports `numpy` and `pipecat_resampler` directly (`src/homespeaker/voice/audio.py`, lines 11-15) and neither is declared as a dependency, so a change in Pipecat's own dependencies would break the import
7. `CHANGELOG.md:16` not blocking: the list of additions names nothing of this change: no `gateway`, `say` or `voice-check` command and no speaker settings
