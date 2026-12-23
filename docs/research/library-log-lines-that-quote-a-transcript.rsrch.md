# Which log lines can quote a transcript before its answer is known?

## Problem statement

The words of a follow-up turn are to be written nowhere unless the model's reply shows that they were meant for the speaker, and `SPEAKER_LOG_LEVEL=DEBUG` writes the debug lines of libraries and child processes too. Which lines hold the words of a recording, and whether they are written before there is a reply, was unknown. It decides what the gateway has to hold back (gap G11 of `docs/tasks/talking-on.triage.md`).

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Anthropic Python SDK 2.24.0, request sending | code | https://raw.githubusercontent.com/anthropics/anthropic-sdk-python/v2.24.0/src/anthropic/_base_client.py |
| Pipecat 1.19.0, frame processor | code | https://raw.githubusercontent.com/pipecat-ai/pipecat/v1.19.0/src/pipecat/processors/frame_processor.py |
| Pipecat 1.19.0, pipeline worker | code | https://raw.githubusercontent.com/pipecat-ai/pipecat/v1.19.0/src/pipecat/pipeline/worker.py |
| faster-whisper 1.2.1, transcription | code | https://raw.githubusercontent.com/SYSTRAN/faster-whisper/v1.2.1/faster_whisper/transcribe.py |
| The program's logging, turns and Whisper process | code | `src/homespeaker/logs.py`, `src/homespeaker/settings.py`, `src/homespeaker/gateway/turn.py`, `src/homespeaker/voice/speech_to_text.py`, `src/homespeaker/voice/whisper_program.py` |

The versions are those of `uv.lock`.

## Key findings

### F1 The program's own lines write the transcript and the answer at DEBUG `supported`

The gateway logs `Transcript: …` as soon as speech-to-text has written it, before the agent is asked, and `Answer: …` when the agent returns (`src/homespeaker/gateway/turn.py`, lines 400 and 427).

### F2 The Claude client writes every request in full at DEBUG `supported`

Before it sends a request, the SDK's `_build_request` writes `Request options: %s` with the request's options, its body and so its messages included, whenever DEBUG is enabled for its logger. The program sets the level of the root logger and none for the SDK's logger (`src/homespeaker/logs.py`, `configure_logging`), so at `SPEAKER_LOG_LEVEL=DEBUG` the line is written before there is any reply.

### F3 Pipecat writes a frame with its words at TRACE only, which the program never writes `supported`

The two lines of the frame processor that write a pushed frame are `logger.trace` calls. The program passes loguru's level number on (`src/homespeaker/logs.py`, `forward_loguru`), TRACE lies below DEBUG, and `SPEAKER_LOG_LEVEL` allows nothing below DEBUG (`src/homespeaker/settings.py`, `LogLevel`).

### F4 The pipeline worker's debug lines write frames that hold no words `inferred`

Its `logger.debug` lines that write a frame are in the methods that handle the start, the end, the cancelling and the draining of a pipeline, whose frames carry no text.

### F5 Nothing of Whisper writes a transcript `supported`

No logger call in faster-whisper's `transcribe.py` holds transcribed text: they give durations, the language, thresholds and times. The Whisper program writes no line of its own, its standard output carries only the replies, and its standard error is forwarded at DEBUG (`src/homespeaker/voice/whisper_program.py`, lines 137-146; `src/homespeaker/voice/speech_to_text.py`, lines 184-193).

## Conclusions

1. At `SPEAKER_LOG_LEVEL=DEBUG` two lines hold the words of a recording before the model has replied: the program's own transcript line and the Claude client's request line (F1, F2).
2. No line of Pipecat or of Whisper that was read holds them at a level the program writes (F3, F4, F5).

## Open questions

- Not read: the debug lines of the HTTP library under the Claude client, of the speech detector and of Pipecat's other parts, and what the native libraries under Whisper print.
