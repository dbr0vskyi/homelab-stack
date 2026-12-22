# Triage: phoenix-tracing

## Task

Source: `docs/tasks/phoenix-tracing.task.md`. Traces of the agent's turns go to a self-hosted Arize Phoenix on the Pi, in place of Langfuse: decision record, specs, code, Compose service, setup script and guide.

Constraints and facts the task states beside its criteria (the task file holds the full list of facts checked with Phoenix 23.2.0: image, ports, memory, auth, telemetry and retention settings, OpenInference attributes):

- Write a decision record: Phoenix replaces Langfuse; Langfuse self-hosted was set aside because it needs six services, among them ClickHouse.
- Specs change first, then the code.
- `tracing.send_trace(question, turn, settings, *, evaluation, stages)` keeps its name, arguments and promises.
- The repository is public: no real key, address, host name, place or transcript. Tests replace Phoenix at its boundary and never touch the network.
- The gateway uses the host's network and the bot the Compose network, so they reach Phoenix at different addresses.

## Acceptance criteria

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

## Intent

- Goal: the owner can look into what each question to the home assistant did, with its cost, in a tool that keeps the data at home and fits on the Pi
- In scope: sending traces to Phoenix instead of Langfuse; the `phoenix` service, its secrets, volume and bounds; removing Langfuse from settings, code, Compose, scripts, guides and specs; the decision record; the setup guide
- Out of scope: the package `src/homespeaker/brain/`; cached tokens, web searches, sessions and nested agents in traces; moving traces already in Langfuse; Phoenix's port 4317 (gRPC); Phoenix's MCP server, sandboxes and in-page assistant; changing the signature of `send_trace`; configuring Tailscale Serve from code
- Assumptions:
  - A1: the value of `PHOENIX_API_KEY` is what Phoenix takes as `PHOENIX_ADMIN_SECRET`, so the three generated values are the three Phoenix gets, and the programs hold a key with admin rights. If wrong: a separate key has to be made in Phoenix's pages and the setup steps change
  - A2: "a turn that ended in a failed call" is a turn that ended in a failed model call; a turn that got an answer after a failed tool call shows that call as an error and is not failed as a whole. If wrong: the rule for the whole turn's error state is rewritten
  - A3: "its cost of a model call is not empty" holds for calls that got a reply; a failed call has no tokens and may have no cost. If wrong: the failed call needs token values it does not have
  - A4: "no Telegram account number and no chat's name" is about what the programs know from Telegram and add to a trace; the text of a question, an answer or a tool's output is sent as it is (keys masked), whatever it says. If wrong: the text has to be searched and masked
  - A5: "delays no answer" keeps today's meaning: the answer is given first, and a program that waits for the send waits at most 5 seconds after it (AGT-B25). If wrong: `ask` and `voice-check` have to send without waiting
  - A6: "no other port is open" means Phoenix publishes no other port; the ports other services publish today stay. If wrong: the whole stack's ports are part of the task
  - A7: `setup.sh volumes` creates the volume and the three values whether or not Phoenix is ever started, as criteria 8 and 11 state no condition, so programs then try to send also while Phoenix is off. If wrong: both are made conditional on a switch
  - A8: earlier decision records that mention Langfuse are records and are not edited; they do not "offer" it. If wrong: criterion 7 needs replacing records

## Existing documents

- `docs/specs/text-agent.spec.md`: what a trace holds, keys, limits and failures of sending, all stated for Langfuse (AGT-B15 to B19, B23 to B27, B36, B37)
- `docs/specs/voice-turn.spec.md`: which spoken turns are traced and that no audio leaves (TURN-B19, B21, B22)
- `docs/specs/telegram-bot.spec.md`: the bot's tracing (TGB-B28, B29) and the keys its service gets (TGB-B16)
- `docs/specs/voice-gateway.spec.md`: the keys the gateway's service gets (GATE-B20, GATE-AC20)
- `docs/specs/agent-evaluation.spec.md`: evaluation runs are traced with a mark (AEV-B11, AEV-AC12, AEV-AC13)
- `docs/specs/settings.spec.md`: the Langfuse settings and defaults, unknown variables, hiding of secrets (CFG-B1, B2, B3, B5, B6)
- `docs/specs/overview.spec.md`: the fixed list of ten services, the tailnet node, the example `.env`, setup of volumes and secret lines (SYS-B1, B2, B4, B8, B10); says nothing about Phoenix
- `docs/adr/gateway-keys-as-compose-secrets.adr.md`: keys as Compose secrets from `.env`, never in a container's environment
- `docs/adr/gateway-bounds-its-own-memory.adr.md`: the Pi does not enforce memory limits
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`: names Langfuse as an option it turned down; the journal does not depend on tracing
- `docs/tailscale-setup.md`, `docs/setup-guide.md`: Tailscale without Funnel; the guide describes the Langfuse keys

## Uncertainties

- U1 actors: criterion 11 gives "the evaluation" its key as a Compose secret, but `docker-compose.yml` has no evaluation service and `homespeaker eval` is run as a command in the repository. Shapes whether a service is added. Route: owner
- U2 scope: do the setup and manage scripts start Phoenix on a switch like `ENABLE_GATEWAY`, or is it started only by hand with its profile. Shapes the behaviours of setup. Route: owner
- U3 limits: at what size of stored data does Phoenix stop storing. Shapes the storage behaviour and what can be measured for criterion 10. Route: owner
- U4 dependencies: does Phoenix 23.2.0 offer a storage limit that stops inserts with SQLite, and what does it do with new traces and old ones when the limit is reached. Shapes whether that behaviour is written and what it says. Route: source
- U5 dependencies: which of Phoenix 23.2.0's settings bound what it holds in memory, and what stays unbounded. Shapes the behaviour of criterion 8 and the decision record. Route: source
- U6 dependencies: does Phoenix 23.2.0 know a price for every model the programs use, the default `claude-haiku-5-5` among them, from the name and attributes sent. Shapes whether model prices have to be configured in Phoenix (criterion 1). Route: source
- U7 dependencies: can Phoenix read `PHOENIX_SECRET`, `PHOENIX_ADMIN_SECRET` and the first password from files, or only from environment variables, in the chosen image. Shapes how the service gets its keys and what the record says differs (criterion 11). Route: source
- U8 dependencies: can the `-nonroot` image write to the external volume, and which health check can run in it (it may lack a shell, `curl` and `wget`). Shapes the service's user and health behaviour. Route: source
- U9 names: what the bot gets as `PHOENIX_URL`, and what a value in `.env` changes for the gateway, the bot and the programs on the host. Detail of the Compose entries. Route: plan
- U10 limits: the processor limit's value and the health check's timings. Detail. Route: plan
- U11 life cycle: what the guide says about the first sign-in, a changed password or secret and deleting all traces, and what `setup.sh volumes` does without a `.env` or with a kept value Phoenix rejects as too short. Detail. Route: plan
- U12 failures: the OpenTelemetry exporter logs lines of its own on a failed send; whether they are lowered, kept or replaced so that the DEBUG line says why and none holds a key or the question. Detail. Route: plan
- U13 side effects: how "no telemetry" and "no internet request of its own" are checked. Detail: by the settings the task names, read from the Compose file, and a check on the Pi if the plan wants one. Route: plan
- U14 life cycle: whether the backup and removal scripts take in `homelab_phoenix_data` (today `scripts/lib/backup.sh` backs up the database and configuration files, and `scripts/manage.sh` removes `homelab_postgres_data`). Detail: no criterion asks for either. Route: plan

## Gaps

- G1 spec update: where a turn's trace goes and when nothing is sent (one key `PHOENIX_API_KEY`, `PHOENIX_URL`). `docs/specs/text-agent.spec.md` states it for Langfuse and two keys (AGT-B15, B18, B19, B23, B25). Findable
- G2 spec update: what the entries of a trace hold and of which kind each is (agent, model call, tool, step), with model, provider, tokens, tool input and output, and a cost Phoenix can work out. `docs/specs/text-agent.spec.md` has one entry per model and tool call (AGT-B16, B17) but no input, output or kind. Findable
- G3 existing behaviour: `src/homespeaker/tracing.py` already sends each tool call's input and output, marks a failed tool call as an error and gives each entry its start and end time; `docs/specs/text-agent.spec.md` states none of these. Findable
- G4 spec update: errors in a trace: a failed tool call, and a failed turn as a whole with its cause. `docs/specs/text-agent.spec.md` marks only the failed model call (AGT-B27). Findable
- G5 spec update: an evaluation's traces in a project of their own. `docs/specs/text-agent.spec.md` states a mark (AGT-B36), and `docs/specs/agent-evaluation.spec.md` words it for Langfuse keys (AEV-B11). Findable
- G6 spec update: a send that fails or hangs leaves a DEBUG line that says why, without a key or the question. `docs/specs/text-agent.spec.md` states the 5 seconds and no error (AGT-B19, B25); searched `docs/specs/` for "DEBUG": no behaviour about a trace's log line. Findable
- G7 spec gap: no Telegram account number and no chat's name in a trace. Searched `docs/specs/` for "account", "chat" with "trace": TGB-B12 covers the log only; no spec covers traces. Owner of the mechanism: `docs/specs/text-agent.spec.md`. Findable
- G8 spec update: no key in a trace. `docs/specs/settings.spec.md` states it. Covered by CFG-B5 and CFG-AC5
- G9 spec update: no audio in a trace. `docs/specs/voice-turn.spec.md` states it. Covered by TURN-B19 and TURN-AC19
- G10 spec update: an old `.env` with `LANGFUSE_*` lines still works. `docs/specs/settings.spec.md` ignores variables that are no setting. Covered by CFG-B3 and CFG-AC3
- G11 spec update: the settings `PHOENIX_URL` and `PHOENIX_API_KEY` in place of the three Langfuse ones. `docs/specs/settings.spec.md` (Purpose, CFG-B1, B2, B5, B6 and their scenarios). Findable
- G12 spec update: the Langfuse wording of the bot's and the spoken turn's tracing. `docs/specs/telegram-bot.spec.md` (TGB-B28, B29) and `docs/specs/voice-turn.spec.md` (TURN-B19, B21, B22). Findable
- G13 spec update: the gateway and the bot get exactly one tracing key, as a Compose secret. `docs/specs/voice-gateway.spec.md` (GATE-B20) and `docs/specs/telegram-bot.spec.md` (TGB-B16). Findable
- G14 spec update: the stack's fixed list of services gains `phoenix`. `docs/specs/overview.spec.md` (SYS-B1, SYS-AC1 name ten). Findable
- G15 spec gap: the trace store service: own profile, pinned version, memory and processor limits, bounds on what it holds in memory, health check, user, data in `homelab_phoenix_data`, no update by Watchtower. Searched `docs/specs/` for "phoenix", "tracing": nothing. No spec owns it yet. Findable
- G16 spec gap: who can reach the trace store and what it does with data: loopback only, login, 30 days of retention, no telemetry or internet request, a bound on stored data. Searched `docs/specs/` for "loopback", "retention", "published": nothing about such a service. No spec owns it yet (same owner as G15). Findable
- G17 spec update: `setup.sh volumes` creates `homelab_phoenix_data`, generates the three values, prints none, keeps existing ones and keeps `.env` readable by its owner only. `docs/specs/overview.spec.md` covers setup only for the bot (SYS-B8, B10). Findable
- G18 existing behaviour: `scripts/lib/services.sh` adds an empty `.env` line for each Compose secret name also when only the gateway is enabled; `docs/specs/overview.spec.md` states it for the bot only (SYS-B10). Findable
- G19 spec gap: the setup guide explains Phoenix: start, first sign-in, opening a trace, deleting all, access with Tailscale Serve and removing that entry. Searched `docs/specs/` for "serve", "guide": only the bot's and the speaker's guides. Owner: the trace store's spec of G15. Findable
- G20 decision needed: the record that Phoenix replaces Langfuse, with what is left unbounded in memory and how Phoenix gets its keys. The task states the choice and its reason; searched `docs/adr/` for "phoenix": nothing. Findable
- G21 existing behaviour: a spoken turn does not wait for its trace before the answer is given. The gateway sends it in a thread after the answer and apart from the turns, so the next one does not wait (`src/homespeaker/gateway/turn.py`, `src/homespeaker/gateway/service.py`), and `voice-check` sends it after it has printed the answer and times (`src/homespeaker/voice/check.py`). Searched `docs/specs/` for "trac", "wait", "delay": TURN-B21 says only that the turn is traced once; AGT-B24 covers `ask` and TGB-B29 the bot. Owner: `docs/specs/voice-turn.spec.md`. Findable
- G22 existing behaviour: the time an evaluation reports for a case leaves out the sending of its trace (`src/homespeaker/agent_evaluation.py`), so a slow trace store does not change it. Searched `docs/specs/agent-evaluation.spec.md` for "time", "second": AEV-AC9 names the change in median time, nothing says what the time leaves out. Owner: `docs/specs/agent-evaluation.spec.md`. Findable

## Owner decisions

- U1: `homespeaker eval` has no Compose service; how does the evaluation get `PHOENIX_API_KEY`?
  - Options: a) it stays a command run in the repository and reads the key from `.env`, with no new service, and the Compose secret rule applies to the gateway and the bot; b) add a Compose service for the evaluation that gets the key as a secret
  - Default: a
  - If wrong: a service for the evaluation, with its profile, limits and volumes, has to be added later
- U2: should the setup and manage scripts start Phoenix on a switch such as `ENABLE_TRACING=true`?
  - Options: a) no switch, the guide gives the Compose command with profile `tracing`; b) a switch `ENABLE_TRACING`, `false` by default, that makes the scripts start it
  - Default: a
  - If wrong: the owner starts Phoenix by hand until a switch is added
- U3: how much stored trace data may Phoenix hold before it stops storing, if it can do so with SQLite?
  - Options: a) 2 GiB; b) 5 GiB; c) 1 GiB
  - Default: a
  - If wrong: new traces are refused earlier than wanted, or the data takes more of the Pi's disk; one setting changes it

## Route

- Deliver: code
- Route: discovery
