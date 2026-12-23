# One trace for a spoken question and the smart agent's work on it, and turns grouped by conversation

A spoken question that the voice agent hands to the brain (`src/homespeaker/gateway/hand_over.py`, `docs/specs/voice-hand-over.spec.md`) leaves two traces in Phoenix today: the turn's, sent by `Turn.settle` in `src/homespeaker/gateway/turn.py`, and the run's, sent by `BrainService._trace`. Nothing ties them together, and nothing ties the turns of one spoken conversation together. Change the specs first: `agent-traces.spec.md`, `brain-client.spec.md`, `brain-records.spec.md`, `voice-turn.spec.md` and `voice-hand-over.spec.md` as far as each owns the behaviour.

A way that fits: OpenTelemetry's own means of joining work of two programs is the trace context, a trace id and the id of the entry to lie below (the W3C `traceparent` form). The gateway can choose both ids before it asks the brain, pass them as one optional field of `Incoming`, and use them when it builds its own trace later. Phoenix groups traces by the attribute `session.id`. Prefer the simplest thing that meets the criteria.

The gateway and the brain are updated one after the other on the Pi, so each must work with the older version of the other.

The repository is public: no real question, name, place or account number in any file. Tests never touch the network.

Acceptance criteria:

1. A spoken question that is handed over is one trace: the brain's run, with everything in it, lies below the turn's entry for the hand-over, or below the turn's own entry where that entry cannot be known in time.
2. This also holds when the brain answers later by Telegram (a pending reply), when it fails and when the question is cancelled, in whichever order the two programs send their parts.
3. A question that is not handed over, a message of Telegram, a question of the terminal and a background task are traces of their own, as before.
4. A follow-up turn that was not meant for the speaker still leaves nothing in Phoenix (FUP-B14), from either program.
5. The turns of one spoken conversation, with the follow-ups meant for the speaker, are one session in Phoenix, and the brain's part of a handed-over question is in the same session. A new conversation, after the quiet time after which the speaker forgets what was said, is a new session.
6. The session's name is random. It is made from no name, chat, account, device or time, and is in no log line above DEBUG.
7. What the turn's own entry says of its cost counts each model call once over the whole trace: the turn's entry its own calls and the run's entry the run's. The spec says so.
8. With no `PHOENIX_API_KEY`, or with a Phoenix that is down, slow or refuses the key, answers, their time and the hand-over are as before.
9. What the brain gets from its caller as a trace context is checked: a malformed one is left out and the run is traced as its own trace; it never fails a run.
10. An older gateway works with a newer brain and the other way round: the question is answered and traced as today.
11. `make check` passes.
