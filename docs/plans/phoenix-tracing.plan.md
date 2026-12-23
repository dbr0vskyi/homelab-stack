---
task: phoenix-tracing
complexity: complex
status: planned
specs: [docs/specs/trace-store.spec.md, docs/specs/text-agent.spec.md, docs/specs/overview.spec.md, docs/specs/settings.spec.md, docs/specs/telegram-bot.spec.md, docs/specs/voice-gateway.spec.md, docs/specs/voice-turn.spec.md, docs/specs/agent-evaluation.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: traces go to Phoenix on the Pi

## 0. Hand-off

- Triage note: `docs/tasks/phoenix-tracing.triage.md`; hand-off: `docs/tasks/phoenix-tracing.handoff.md`; task facts: `docs/tasks/phoenix-tracing.task.md` (lines 7-16)
- Specs read: those of the front matter; the records `docs/adr/phoenix-replaces-langfuse.adr.md`, `docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`, `docs/adr/gateway-keys-as-compose-secrets.adr.md` and the note `docs/research/phoenix-limits-keys-and-cost.rsrch.md`
- Why this design: the programs keep OpenTelemetry over HTTP and change the attribute names to OpenInference's. They send the request themselves with `urllib`, because the SDK's HTTP exporter answers only success or failure and writes log lines of its own, while AGT-B47 asks for a line that says why, with no key and no question. The service is one Compose entry plus a short start-up program.
- Opened beyond the reading list: `tests/conftest.py` (it already refuses `urllib.request.urlopen`, the boundary of the sender), `pyproject.toml` and `uv.lock` (the dependency), `scripts/setup.sh` and `scripts/manage.sh` (which commands reach the volume step, what reset removes), `src/homespeaker/redaction.py`, `logs.py`, `records.py`, `voice/stages.py`, `cli.py`, `gateway/turn.py`, `telegram/brain.py` and `agent.py` (callers and records), `tests/test_gateway_tracing.py` and `tests/test_telegram_bot.py` (stand-ins), `README.md`, `docs/specs/dev-checks.spec.md` (DEV-B1)

### Design

- **Sender.** In `src/homespeaker/tracing.py`, `make_exporter(settings) -> SpanExporter` stays the boundary tests replace. It returns a class of this module, `PhoenixExporter(SpanExporter)`. Its `export` serialises the spans with `encode_spans(spans).SerializeToString()` (`opentelemetry.exporter.otlp.proto.common.trace_encoder`) and POSTs them once, with `urllib.request.urlopen` and a timeout of `SEND_TIMEOUT_SECONDS`, to `<PHOENIX_URL without a trailing slash>/v1/traces` with `Content-Type: application/x-protobuf` and `Authorization: Bearer <PHOENIX_API_KEY>`. The `Request` and `urlopen` lines carry `# noqa: S310` with the reason: the settings accept only http and https.
- **Dependency.** `pyproject.toml` replaces `opentelemetry-exporter-otlp-proto-http` with `opentelemetry-exporter-otlp-proto-common>=1.46.2`, and `uv.lock` is rewritten with `uv lock`, never by hand (the gateway's image installs with `--locked`). Both files get a row.
- **Log lines.** All at DEBUG, from `homespeaker.tracing`, built from fixed text, an HTTP status and an exception's type name only, never its message or the reply's body. HTTP 401 or 403: Phoenix refused the key. 503: Phoenix is too busy. 507: Phoenix's storage is full. Another status: Phoenix answered with an error. `URLError`: Phoenix could not be reached, or no answer in time when its reason is a `TimeoutError`; a bare `TimeoutError`: no answer in time. `HTTPError` is caught before `URLError`. Any other exception, in the sending thread or while the spans are built: its type name. When the sending thread is still alive after `join(SEND_TIMEOUT_SECONDS)`, `send_trace` itself writes that there was no answer in 5 seconds.
- **Attributes (OpenInference).** Resource: `service.name` = `homespeaker`, `openinference.project.name` = `homespeaker` or, with `evaluation`, `homespeaker-evaluation`. Turn (name `turn`): `openinference.span.kind` = `AGENT`, `input.value`, and `output.value` when answered. Model call (`model-call`): kind `LLM`, `llm.model_name`, `llm.provider` = `anthropic`, `llm.token_count.prompt`, `.completion`, `.total` (their sum); a failed call has no token counts. Tool call (the tool's name): kind `TOOL`, `tool.name`, `input.value` (the arguments as JSON), `output.value`. Stage (its name): kind `CHAIN`. Errors are the OpenTelemetry status `ERROR`: the failed model call and the turn that ended in it with the cause as description, a failed tool call with none; nothing else sets a status. Every text that came from a person, a model, a tool or a provider goes through `redact`. Start and end times stay as `_build_spans` sets them now.
- **Phoenix's secrets.** `config/phoenix/start.py`, mounted read-only at `/opt/homelab/start.py`, is the service's `command` (the image's entry point is Python). It reads `/run/secrets/PHOENIX_SECRET`, `PHOENIX_API_KEY` and `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` into the variables `PHOENIX_SECRET`, `PHOENIX_ADMIN_SECRET` and `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD`, exits with a message naming the secret when one is empty (and prints no value), and replaces itself by `os.execve(sys.executable, [sys.executable, "-m", "phoenix.server.main", "serve"], env)` with `# noqa: S606`. It has a function that takes the secrets folder, so a test loads the file by path and calls it. The image runs Python 3.13: the file uses no 3.14 syntax and no `except` clause with more than one type, which the formatter would rewrite for 3.14.
- **Generated values.** `p0` followed by `openssl rand -hex 24`: 50 characters with a lower case letter and a digit by construction, not by chance. `generate_password` is not used and `scripts/lib/common.sh` does not change.

### Left to the plan

- U9: R12. U10: R11. U11: R14 (no `.env`, a kept short value) and R17 (guide). U12: R6 and the sender above. U13: R13; the check is the settings in the Compose file, and no watcher of connections is built. U14: R17; `scripts/lib/backup.sh` and `scripts/manage.sh` do not change.
- Upgrade, `.env` without the new lines: R14 and R17. Upgrade, `manage.sh update` recreates no service with a profile: R17. Switching off: R17. Empty first password: R15. Docker older than 28.0.0: R17, no check in code. Retention made once and a missed weekly run: R17.
- Failure of a stage outside the model: needs no change. It stays a failed model call whose cause is a type name, and AGT-B45 shows that turn as failed, which it did.

### Reach

- No change: `cli.py`, `agent_evaluation.py`, `gateway/service.py`, `voice/check.py`, `voice/stages.py`, `records.py`, `redaction.py` (it masks `PHOENIX_API_KEY` because it is a `SecretStr` setting), `scripts/lib/docker.sh`, `scripts/manage.sh`, `config/gateway/Dockerfile`.
- Only words change: the Langfuse mentions in `agent.py`, `gateway/turn.py` and `telegram/brain.py`.

### For the rows

- Tests that need a Phoenix that hangs or is slow force it with a `threading.Event` and a patched `SEND_TIMEOUT_SECONDS`, never with a sleep that a loaded machine can outrun. HTTP cases replace `urllib.request.urlopen`. Fake keys carry `# gitleaks:allow`.
- `tests/test_tracing.py` exports the fake keys that other test files import, so each of those files changes with it (phase 2).
- The existing setup tests stay in `tests/test_gateway_compose.py` (phase 4, with the Compose assertions they share the file with); the new tests of SYS-B11 to SYS-B15 go to `tests/test_setup.py` (phase 3).
- `make check` starts no container. The tests prove TRC-AC7, AC8, AC12, AC13, AC14, AC21, the health check and AGT-AC42 as far as the files and the attributes go. Their behaviour in a running Phoenix (the volume is writable by the image's user, `/usr/bin/python3` exists, the sign-in, the refusal, the cost shown) is checked on the Pi by the owner; the code report lists these as not run.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1, AC 3, AC 7 | The settings are `PHOENIX_URL` (`HttpUrl`, default `http://127.0.0.1:6006`) and `PHOENIX_API_KEY` (`SecretStr`, not set), in place of the three Langfuse settings; `config` shows both, the key masked | CFG-B1, CFG-B2, CFG-B5, CFG-B6, CFG-AC2, CFG-AC6, CFG-AC9 |
| R2 | AC 1, AC 3 | With the key set, `send_trace` (same name, arguments and promises) sends one trace to `PHOENIX_URL` with the key as bearer key; without it nothing is built or sent and answers are as before; a turn returns before anything is sent and `ask` prints first | AGT-B15, AGT-B18, AGT-B23, AGT-B24, AGT-AC15, AGT-AC18, AGT-AC22, AGT-AC23 |
| R3 | AC 1 | A trace holds the question, the answer, each model call with model, provider and tokens, each tool call with input and output, and each stage, every entry with its OpenInference kind and its times, under the names of section 0, so that Phoenix works out a cost | AGT-B16, AGT-B17, AGT-B37, AGT-B43, AGT-B46, AGT-AC16, AGT-AC17, AGT-AC36, AGT-AC42, AGT-AC43, AGT-AC46 |
| R4 | AC 2 | A failed model call and a failed tool call have the error status; a turn that ended in a failed model call has it too, with the cause and no key; an answered turn does not | AGT-B26, AGT-B27, AGT-B44, AGT-B45, AGT-AC26, AGT-AC44, AGT-AC45 |
| R5 | AC 4 | A trace of an evaluation goes to the project `homespeaker-evaluation`, every other to `homespeaker` | AGT-B36, AGT-B48, AEV-B11, AGT-AC35, AEV-AC12, AEV-AC13 |
| R6 | AC 5 | A Phoenix that is stopped, slow, refuses the key or never answers fails no turn and keeps the caller at most 5 seconds; a DEBUG line says why, with no key and no word of the question, and the sender writes no other log line about a failure | AGT-B19, AGT-B25, AGT-B47, AGT-AC19, AGT-AC24, AGT-AC47 |
| R7 | AC 5 | No answer waits for a trace in the bot, the gateway or `voice-check`, and the time an evaluation reports for a case leaves out the sending | TGB-B29, TURN-B38, TURN-B39, AEV-B19, TGB-AC28, TURN-AC39, TURN-AC40, AEV-AC22 |
| R8 | AC 1, AC 3 | Each question the bot, the gateway or `voice-check` puts to the agent is traced once with its stage times, and a command or a turn without words is not traced | TGB-B28, TURN-B21, TURN-B22, TGB-AC27, TURN-AC21, TURN-AC22 |
| R9 | AC 6 | No audio, no key, no Telegram account number and no name of an account or chat is added to a trace | CFG-B5, TURN-B19, TGB-B42, CFG-AC5, TURN-AC19, TGB-AC44 |
| R10 | AC 7 | No setting, code, Compose entry, script, guide or spec names Langfuse (decision records, research, `docs/tasks/`, `docs/plans/` and tests are outside this), and a test scans the tracked files for it; an `.env` that still has `LANGFUSE_*` lines is read without error | CFG-B3, CFG-AC3 |
| R11 | AC 8 | `docker-compose.yml` has `phoenix` under profile `tracing` alone: image `arizephoenix/phoenix:version-23.2.0-nonroot`, `container_name: homelab-phoenix`, `restart: unless-stopped`, network `homelab`, memory `1G`, `cpus: '1.0'`, external volume `homelab_phoenix_data` mounted at `/home/nonroot` with `PHOENIX_WORKING_DIR=/home/nonroot`, the label `com.centurylinklabs.watchtower.enable=false`, `TZ`, and a health check `CMD /usr/bin/python3 -c` that opens `http://127.0.0.1:6006/healthz` with `urllib` (interval 30s, timeout 10s, retries 3, start_period 120s); no script starts it; `setup.sh volumes` creates the volume whatever is enabled | TRC-B1, TRC-B2, TRC-B3, TRC-B4, TRC-B7, TRC-B8, TRC-B9, TRC-B10, SYS-B1, SYS-B11, TRC-AC1, TRC-AC2, TRC-AC3, TRC-AC6, TRC-AC7, TRC-AC8, TRC-AC9, SYS-AC1, SYS-AC11 |
| R12 | AC 9 | `phoenix` publishes only `127.0.0.1:6006:6006`; `gateway` gets `PHOENIX_URL=${PHOENIX_URL:-}` (the default, the host's loopback) and `telegram` gets `PHOENIX_URL=${PHOENIX_URL:-http://phoenix:6006}`; `.env.example` has an empty `PHOENIX_URL=` line whose comment says to leave it empty for this stack, as a value applies to the host, the gateway and the bot alike | TRC-B11, TRC-B12, TRC-AC10, TRC-AC11 |
| R13 | AC 8, AC 10 | The environment of `phoenix` sets `PHOENIX_ENABLE_AUTH=true`, `PHOENIX_ENABLE_MCP_SERVER=false`, `PHOENIX_ALLOWED_SANDBOX_PROVIDERS=NONE`, `PHOENIX_DISABLE_AGENT_ASSISTANT=true`, `PHOENIX_TELEMETRY_ENABLED=false`, `PHOENIX_ALLOW_EXTERNAL_RESOURCES=false`, `PHOENIX_DEFAULT_RETENTION_POLICY_DAYS=30`, `PHOENIX_MAX_SPANS_QUEUE_SIZE=2000`, `PHOENIX_DATABASE_ALLOCATED_STORAGE_CAPACITY_GIBIBYTES=2` and `PHOENIX_DATABASE_USAGE_INSERTION_BLOCKING_THRESHOLD_PERCENTAGE=100` | TRC-B5, TRC-B6, TRC-B13, TRC-B16, TRC-B17, TRC-B18, TRC-AC4, TRC-AC5, TRC-AC12, TRC-AC15, TRC-AC16, TRC-AC17 |
| R14 | AC 11 | `setup.sh volumes` writes a value of section 0 for `PHOENIX_API_KEY`, `PHOENIX_SECRET` and `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` where the last line of that name is missing or empty (nothing, `""` or `''`, then only white space or a comment after white space), keeps every other value, even a short one, prints no value and sets `.env` to mode 600; without a `.env` it creates none and warns to run `setup.sh env` first; when `openssl` fails it stops and writes no value; setup adds a line for each of the six secret names of the Compose file for an enabled gateway or bot; `.env.example` has the three lines empty | SYS-B10, SYS-B12, SYS-B13, SYS-B14, SYS-B15, SYS-AC10, SYS-AC12, SYS-AC13, SYS-AC14, SYS-AC15 |
| R15 | AC 11 | `gateway` and `telegram` get `PHOENIX_API_KEY`, and no other Phoenix value, as a Compose secret; `phoenix` gets its three values as Compose secrets with an `environment:` source, none in its `environment:`, through the start-up program of section 0, which refuses an empty one | GATE-B20, TGB-B16, TRC-B14, TRC-B15, TRC-B19, TRC-B22, GATE-AC20, TGB-AC4, TRC-AC13, TRC-AC14, TRC-AC18, TRC-AC21 |
| R16 | AC 9 | The setup guide's part on traces gives, with the placeholder `<pi-name>.<tailnet-name>.ts.net`, `sudo tailscale serve --bg --https=8446 http://127.0.0.1:6006` as the one added entry and `sudo tailscale serve --https=8446 off` as its removal, says to check with `tailscale serve status` that the port is free, how to run both through the `homelab-tailscale` container, never to use `serve reset`, and holds no Funnel command | TRC-B21, TRC-AC20 |
| R17 | AC 12 | The same part, headed `## Traces`, says: run `setup.sh volumes`, then `docker compose --profile tracing up -d phoenix`, then recreate the gateway and the bot (Compose starts neither while a secret's line is missing); check that `docker version` is 28.0.0 or newer; sign in at `http://127.0.0.1:6006` as `admin@localhost` with the value of `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` in `.env`, set a new password (the `.env` value then no longer applies); open the project `homespeaker` or `homespeaker-evaluation` and a trace; delete all traces by removing the `phoenix` container and the volume, running `setup.sh volumes` and starting it (users and passwords go too); the weekly deletion (Sunday 00:00 UTC, so up to 37 days; a run missed while stopped is not made up; the age is set when the store is new); the 2 GiB stop; traces are in no backup and `manage.sh reset` keeps the volume; after a changed `PHOENIX_*` value recreate the services (a new `PHOENIX_SECRET` signs everyone out; a value Phoenix rejects as too short is emptied and written again by setup); `manage.sh update` does not update Phoenix, the Compose `up -d` command does; stop it with `stop phoenix`, and stop sending by emptying `PHOENIX_API_KEY` until setup fills it again | TRC-B20, TRC-AC19 |
| R18 | AC 13 | `make check` exits 0 with all of the above | DEV-B1, DEV-AC1 |

## 2. Phases

### Phase 1: Phoenix settings, trace and sender

Goal: `tracing.send_trace` sends the trace of section 0 to Phoenix and explains a failure at DEBUG, with tests in `tests/test_tracing.py` and `tests/test_settings.py` and changes in `src/homespeaker/settings.py`, `src/homespeaker/tracing.py`, `pyproject.toml` and `uv.lock` (R1, R2, R3, R4, R5, R6, R9, R10).
Weight: heavy (many-tests)

### Phase 2: Every caller traces to Phoenix

Goal: the tests of each caller run against the Phoenix settings and prove that it traces once, never makes an answer wait and adds nothing private (`tests/test_cli.py`, `test_stages.py`, `test_voice_check.py`, `test_gateway_tracing.py`, `test_gateway_privacy.py`, `test_telegram_bot.py`, `test_agent_evaluation.py`), and the Langfuse words leave `src/homespeaker/agent.py`, `gateway/turn.py` and `telegram/brain.py` (R2, R5, R6, R7, R8, R9, R10).
Weight: heavy (many-tests)

### Phase 3: Setup prepares the trace store

Goal: `setup.sh volumes` creates the volume and the three values as R14 says, with tests in a new `tests/test_setup.py` that run `scripts/setup.sh` with a stand-in `docker`, and changes in `scripts/lib/services.sh`, `scripts/lib/environment.sh` (its message names no Langfuse key and says setup writes the Phoenix values) and `.env.example` (R11, R12, R14).
Weight: light

### Phase 4: The phoenix service and the keys of the services

Goal: the stack defines `phoenix` and hands each service its keys, with tests in a new `tests/test_trace_store.py` (the Compose entry, the health check's command with `urlopen` replaced, and the start-up program), `tests/test_stack.py` (eleven services) and `tests/test_gateway_compose.py` (the secrets of the three services, and the exact `.env` text of its setup tests), and changes in `docker-compose.yml` and a new `config/phoenix/start.py` (R11, R12, R13, R15).
Weight: light

### Phase 5: The guide and no trace of Langfuse

Goal: the owner can run, read, empty and reach the trace store from the guide and nothing offers Langfuse, with tests of the guide and the scan of R10 in `tests/test_trace_store.py` and changes in `docs/setup-guide.md` and `README.md` (R10, R16, R17, R18).
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `docs/setup-guide.md`: it describes the Langfuse keys for `ask` and for the gateway, says nothing about Phoenix, and its setup steps do not say that `volumes` writes values to `.env`
- `README.md`: its table of the stack's services and its infrastructure line lack `phoenix`
