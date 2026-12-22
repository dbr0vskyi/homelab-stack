# Traces go to Phoenix on the Pi, in place of Langfuse

Each question the agent answers can be sent as one trace to Langfuse (`src/homespeaker/tracing.py`, `docs/specs/text-agent.spec.md` AGT-B15 to AGT-B19, AGT-B23 to AGT-B27, AGT-B36, AGT-B37; `docs/specs/voice-turn.spec.md` TURN-B19, TURN-B21, TURN-B22; `docs/specs/telegram-bot.spec.md` TGB-B28, TGB-B29). Nobody has set the Langfuse keys. The owner decided that traces stay at home: Arize Phoenix, self-hosted on the Raspberry Pi, replaces Langfuse. Write a decision record for it. Langfuse self-hosted was set aside because it needs six services, among them ClickHouse, on a Pi that also runs the speaker and Tempergraph.

Change the specs first, then the code. The function `tracing.send_trace(question, turn, settings, *, evaluation, stages)` keeps its name, arguments and promises, because the gateway, the Telegram bot, `voice-check`, the evaluation and `ask` call it. The package `src/homespeaker/brain/` is being built on another branch and is not part of this task, nor are cached tokens, web searches, sessions and nested agents in traces: they follow in a later task.

Facts checked with Phoenix 23.2.0 on a test machine:

- The image `arizephoenix/phoenix:version-23.2.0` exists for arm64 (a `-nonroot` variant too). It serves the pages and takes OpenTelemetry traces over HTTP at `/v1/traces`, both on port 6006; port 4317 (gRPC) is not needed. Data is SQLite in `PHOENIX_WORKING_DIR`. It has `/healthz`.
- Idle it uses about 480 MB of memory with `PHOENIX_ENABLE_MCP_SERVER=false` and `PHOENIX_ALLOWED_SANDBOX_PROVIDERS=NONE`, 560 MB without them.
- With `PHOENIX_ENABLE_AUTH=true`, a trace without a key gets 401. `PHOENIX_ADMIN_SECRET`, sent as `Authorization: Bearer`, is accepted as a key without creating one in the pages. It needs `PHOENIX_SECRET`; each has at least 32 characters with a digit and a lower case letter, and they differ. `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` replaces the default password `admin` of `admin@localhost`.
- `PHOENIX_TELEMETRY_ENABLED=false`, `PHOENIX_ALLOW_EXTERNAL_RESOURCES=false` and `PHOENIX_DISABLE_AGENT_ASSISTANT=true` keep it from calling out. `PHOENIX_DEFAULT_RETENTION_POLICY_DAYS` sets how long traces are kept.
- It understands OpenInference attributes: `openinference.span.kind` (`AGENT`, `LLM`, `TOOL`, `CHAIN`), `input.value`, `output.value`, `llm.model_name`, `llm.provider`, `llm.token_count.prompt`, `llm.token_count.completion`, `llm.token_count.total`, `tool.name`. An error is the span's OpenTelemetry status. The resource attribute `openinference.project.name` chooses the project. It works out the cost of a Claude call itself from the model's name and tokens.
- The gateway uses the host's network, the Telegram bot the Compose network, so the two reach Phoenix at different addresses.

The repository is public: no real key, address, host name, place or transcript in any file, commit or test. Tests never touch the network; Phoenix is replaced at its boundary.

Acceptance criteria:

1. With `PHOENIX_API_KEY` set, each traced turn arrives in Phoenix at `PHOENIX_URL` (default `http://127.0.0.1:6006`) as one trace: the question, the answer, each model call with its model and tokens, each tool call with its input and output, and the caller's stages with their times. Phoenix shows each entry as its own kind (agent, model call, tool, step), and its cost of a model call is not empty.
2. A failed model call and a failed tool call are shown as errors, and a turn that ended in a failed call is shown as failed as a whole, with the cause and no key in it.
3. Without `PHOENIX_API_KEY` nothing is sent and answers are as before.
4. Traces of an evaluation are in a Phoenix project of their own, `homespeaker-evaluation`; all others are in `homespeaker`.
5. A Phoenix that is stopped, slow, refuses the key or never answers delays no answer and fails no turn; the limit of 5 seconds stays. A log line at the DEBUG level says why, without a key or a word of the question.
6. No audio, no key, no Telegram account number and no chat's name is in a trace.
7. No setting, code, Compose entry, script, guide or spec still offers Langfuse. An old `.env` that has the `LANGFUSE_*` lines still works. Records of finished tasks in `docs/tasks/` and `docs/plans/` stay as they are.
8. `docker-compose.yml` has a service `phoenix` under its own profile, `tracing`: a pinned version, a memory limit of 1 GB, a processor limit, a health check that works in that image, a user that is not root if its volume allows it, and its data in the external volume `homelab_phoenix_data`, which `setup.sh volumes` creates. Watchtower does not update it. The Pi does not enforce the memory limit (it boots with `cgroup_disable=memory`, see `docs/adr/gateway-bounds-its-own-memory.adr.md`), so Phoenix's own settings bound what it holds in memory where it has such settings, and the decision record says what is left unbounded.
9. Phoenix is published only on the Pi's own loopback address. No other port is open. The setup guide says how the owner opens it from their own devices with Tailscale Serve, never Funnel, with a placeholder for the host name: one added entry on an HTTPS port of its own, which changes no existing entry, and how to remove only that entry.
10. Phoenix asks for a login, keeps traces for 30 days, sends no telemetry, makes no internet request of its own, and stops storing before its data grows without limit, if Phoenix offers that for SQLite.
11. `setup.sh volumes` puts random values for `PHOENIX_API_KEY`, `PHOENIX_SECRET` and the first admin password in `.env` where they are missing or empty, prints none of them, keeps every existing value and keeps the file readable by its owner only. The gateway, the bot and the evaluation get only `PHOENIX_API_KEY`, as a Compose secret and not as an environment variable. How Phoenix gets its own three follows `docs/adr/gateway-keys-as-compose-secrets.adr.md` as far as the image allows, and any difference is recorded.
12. The setup guide says how to start Phoenix, how to sign in for the first time and where the first password is, how to open a trace, and how to delete all traces.
13. `make check` passes.
