# Review: m4-voice-gateway

## Findings

1. `scripts/lib/services.sh:24` blocking: failure on the documented setup. `docs/setup-guide.md:69` and `.env.example:35` say that `ENABLE_GATEWAY=true` in `.env` makes the scripts create the gateway's volume and socket folder and start it, but no script loads `.env` or reads this variable from it, so `./scripts/setup.sh volumes` (`docs/setup-guide.md:80`) skips `init_gateway_storage`. `docker compose --profile gateway up -d gateway` then has no `homelab_gateway_data`, an external volume (`docker-compose.yml:303`), and the socket folder is not created for the user who runs the scripts. No test covers the variable.
2. `src/homespeaker/gateway/say.py:141` blocking: wrong result when `say` connects to the device itself (no gateway running). `_say_on` connects with no `on_stop` (`src/homespeaker/gateway/say.py:190`), and `_send_audio` and `_event` swallow `APIConnectionError`. If the connection drops while the text is being sent, every later send fails in silence, `_speak` still sets `failure = None`, and the command exits 0 although the device did not get the whole text. No test in `tests/test_say.py` drops the connection during a direct `say`.
3. `CHANGELOG.md:57` not blocking: the changelog has no entry for the voice gateway, `homespeaker say`, `homespeaker voice-check` or the settings `SPEAKER_HOST`, `SPEAKER_API_KEY` and `SPEAKER_LANGUAGE`.
4. `src/homespeaker/voice/audio.py:15` not blocking: `pipecat_resampler`, like `numpy` (`src/homespeaker/voice/audio.py:11`), is imported directly but is not among the dependencies of `pyproject.toml`; both arrive only through other packages.

## Examined


1. `src/homespeaker/gateway/turn.py:330` the recorder stage takes the audio after the start, the end pause ends it (`src/homespeaker/voice/detector.py:174`) and the answer is sent to the same device; `tests/test_gateway_turn.py:33` runs that path against the fake device
2. `src/homespeaker/gateway/turn.py:150` `settle` sends one trace with question, outcome and the stage times and no audio; the agent gets `default_tools` (`src/homespeaker/voice/stages.py:58`); `tests/test_gateway_tracing.py:68` covers it
3. `src/homespeaker/voice/text_to_speech.py:102` one piece of audio per sentence, pushed on as it is made (`src/homespeaker/gateway/turn.py:387`); `tests/test_gateway_turn.py:98` checks that the first is received before the second is made
4. `src/homespeaker/voice/detector.py:170` the recording is empty after 5 seconds without speech, with a wall-clock guard when no audio arrives, and no stage follows; `tests/test_gateway_turn.py:76` covers it
5. `src/homespeaker/voice/detector.py:169` the recording is cut 15 seconds after the speech began; `tests/test_gateway_turn.py:62` covers it
6. `src/homespeaker/gateway/turn.py:215` a failed stage or the deadline, counted from the end of the speech, leads to the apology made at start; `tests/test_gateway_failures.py:42` and `tests/test_gateway_failures.py:75` cover failures, the 20 seconds and the next turn
7. `src/homespeaker/gateway/service.py:137` the `barge_in` event ends the turn and closes it on the device, and the next start request begins a new one; `tests/test_gateway_ending.py:35` covers it
8. `src/homespeaker/gateway/connection.py:91` the waits between tries are at most 30 seconds and a loss is logged once; `tests/test_gateway_connection.py:135` and `tests/test_gateway_connection.py:153` cover it
9. `src/homespeaker/cli.py:195` the gateway exits 2 naming a missing address or key; the key is a `SecretStr` (`src/homespeaker/settings.py:104`) and is redacted from log records; `tests/test_gateway_command.py:124` covers the refusal
10. `src/homespeaker/cli.py:213` `say` goes through a running gateway or connects itself, and `voice-check` prints transcript, answer and three times (`src/homespeaker/voice/check.py:77`); `tests/test_say.py:48` and `tests/test_voice_check.py:82` cover it; see finding 2
11. `docker-compose.yml:241` own profile, memory limit, no `ports`, health check, named volume, and the image runs as `gateway` (`config/gateway/Dockerfile:25`); `tests/test_gateway_compose.py:47` covers it; see finding 1
12. `src/homespeaker/gateway/turn.py:346` transcript and answer are logged at DEBUG, and audio is kept in memory and masked in log records; `tests/test_gateway_privacy.py:28` and `tests/test_gateway_privacy.py:68` cover it
13. `src/homespeaker/voice/speech_to_text.py:86` the names of `src/homespeaker/place_names.txt` are passed as `hotwords`; `tests/test_speech_to_text.py:47` covers it
