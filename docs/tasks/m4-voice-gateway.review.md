# Review: m4-voice-gateway

## Findings

1. `scripts/lib/services.sh:24` blocking: `ENABLE_GATEWAY=true` in `.env`, as `.env.example` and `docs/setup-guide.md` tell the owner to set it, has no effect, because no script loads `.env` into the shell (`setup.sh` only exports `ENABLE_MONITORING`). Following the guide, `./scripts/setup.sh volumes` creates neither `homelab_gateway_data` nor the socket folder, so `docker compose --profile gateway up -d gateway` fails on the missing external volume. If the volume is then made by hand, Docker creates a missing socket folder as root and the gateway (uid 1000) cannot open its socket. The same condition at line 93 means the scripts never start the service. No test runs these functions with the value in `.env`.
2. `src/homespeaker/gateway/say.py:190` blocking: wrong result of `homespeaker say` with no gateway running. The command connects with no `on_stop`, and `_send_audio` and `_event` swallow `APIConnectionError` (lines 135-145). When the connection drops while the text is being sent, the rest is discarded, `SayTurn.failure` still becomes `None`, and the command exits 0 as if the text had been spoken. The path through a gateway reports this case, because `connection_lost` cancels the turn. No test drops the connection during a direct `say`.
3. `CHANGELOG.md:54` not blocking: the changelog has no entry for `homespeaker gateway`, `homespeaker say`, `homespeaker voice-check`, the `gateway` Compose service or the new `SPEAKER_HOST`, `SPEAKER_API_KEY` and `SPEAKER_LANGUAGE` settings.

## Examined


1. `src/homespeaker/gateway/turn.py:238` the pipeline runs recorder, speech-to-text, agent, text-to-speech and device; the recorder ends on the detector's end pause, and `tests/test_gateway_turn.py` proves the played answer against the fake device
2. `src/homespeaker/gateway/turn.py:150` a turn that asked the agent is traced with question, outcome and stage times, the agent gets `default_tools` (`voice/stages.py`), and no audio is passed to the trace
3. `src/homespeaker/gateway/turn.py:386` each sentence's audio is pushed to the device stage as it is made; `tests/test_gateway_turn.py` checks the first arrives before the second is made
4. `src/homespeaker/voice/detector.py:170` with no speech in 5 s (plus the detector's start delay) the recording is empty, so neither speech-to-text nor the agent runs
5. `src/homespeaker/voice/detector.py:169` the recording is cut 15 s after the speech began, with up to about 1.4 s of lead before it
6. `src/homespeaker/gateway/turn.py:222` the deadline counts from the end of the speech and each stage failure sets the apology; `tests/test_gateway_failures.py` covers model, speech-to-text, text-to-speech and timeout, each followed by an answered turn
7. `src/homespeaker/gateway/service.py:137` the `barge_in` wake word closes and cancels the turn; `tests/test_gateway_ending.py` proves the stop and the next answer
8. `src/homespeaker/gateway/connection.py:91` retries are spaced at most 30 s apart including the 10 s try limit, and a loss is logged once; `tests/test_gateway_connection.py` covers it
9. `src/homespeaker/cli.py:193` the gateway names each missing setting and exits 2; the key is a `SecretStr` in `settings.py` and is redacted from logs
10. `src/homespeaker/voice/check.py:65` `voice-check` prints transcript, answer and three times with no device; `say` goes through the socket or connects itself (finding 2)
11. `docker-compose.yml:241` own profile, 1600M limit, no ports, health check, named external volume, and the Dockerfile ends as user `gateway`; starting it by the documented setup is finding 1
12. `src/homespeaker/gateway/turn.py:346` transcript and answer are logged at DEBUG, warnings carry only stage and error type, and recordings stay in memory
13. `src/homespeaker/voice/speech_to_text.py:86` the names of `src/homespeaker/place_names.txt`, which lists the three examples, are passed as `hotwords`
