# What does Phoenix 23.2.0 bound, keep, price and read from files, as the stack would run it?

## Problem statement

The stack would run Arize Phoenix 23.2.0 as one container, with its data in SQLite, on a Raspberry Pi that does not enforce memory limits. It is not known which of the limits on storage, memory and age Phoenix holds by itself, whether it can read its keys from files, how its image runs, what it can price and from which names in a trace, and what a reset of the stack leaves of it. The specs of the trace store and of the text agent and two decision records rest on the answers (gaps G2, G15, G19 and G20 of the task `phoenix-tracing`). Why the cost that a trace holds can differ from the cost that Phoenix shows (gap G4 of the task `trace-details`) rests on F12, F20, F21 and F22.

## Sources consulted

All source files of Phoenix are at the tag `arize-phoenix-v23.2.0` under `https://raw.githubusercontent.com/Arize-ai/phoenix/arize-phoenix-v23.2.0/src/phoenix/`. Nothing was run.

| Source | Type | Where |
|---|---|---|
| Phoenix settings | code | `config.py` |
| Disk usage monitor | code | `server/daemons/db_disk_usage_monitor.py` |
| Trace endpoint and its checks | code | `server/api/routers/v1/traces.py`, `server/api/routers/v1/utils.py`, `server/authorization.py` |
| Retention | code | `server/retention.py`, `db/facilitator.py` |
| Queues and SQLite caches | code | `db/bulk_inserter.py`, `db/engines.py` |
| Routes and bearer keys | code | `server/app.py`, `server/bearer_auth.py` |
| Packaged price list | code | `server/cost_tracking/manifests/v1.json` |
| Phoenix's Dockerfile | code | https://raw.githubusercontent.com/Arize-ai/phoenix/arize-phoenix-v23.2.0/Dockerfile |
| Distroless Python image | docs | https://github.com/GoogleContainerTools/distroless/blob/main/python3/README.md |
| Distroless home folder | code | https://github.com/GoogleContainerTools/distroless/blob/main/common/BUILD.bazel |
| Docker volumes | docs | https://docs.docker.com/engine/storage/volumes/ |
| How an empty volume takes an owner | other | https://dash0.com/faq/how-to-manage-permissions-for-docker-shared-volumes |
| The same, as this repository relies on it | code | `config/gateway/Dockerfile` |
| Docker published ports | docs | https://docs.docker.com/engine/network/port-publishing/ |
| Watchtower container selection | docs | https://containrrr.dev/watchtower/container-selection/ |
| Tailscale Serve | docs | https://tailscale.com/kb/1242/tailscale-serve |
| Cost lookup of a span | code | `server/cost_tracking/helpers.py`, `server/cost_tracking/cost_model_lookup.py` |
| Pricing of the token types | code | `server/cost_tracking/cost_details_calculator.py` |
| The repository's held prices | code | `src/homespeaker/agent_evaluation.py` |
| OpenInference's attribute names | code | https://raw.githubusercontent.com/Arize-ai/openinference/main/python/openinference-semantic-conventions/src/openinference/semconv/trace/__init__.py |
| Compose profiles | docs | https://docs.docker.com/compose/how-tos/profiles/ |
| Compose's maintainer on `down` and profiles | maintainer | https://github.com/docker/compose/issues/11884 and https://github.com/docker/compose/issues/11793 |
| The stack's reset | code | `scripts/manage.sh` |

## Key findings

### F1 Phoenix can refuse new traces above a size, also on SQLite `confirmed`

`PHOENIX_DATABASE_ALLOCATED_STORAGE_CAPACITY_GIBIBYTES` and `PHOENIX_DATABASE_USAGE_INSERTION_BLOCKING_THRESHOLD_PERCENTAGE` work only together and are unset by default (`config.py`). The monitor takes as used `(page_count - freelist_count) * page_size`, checks it every 60 seconds and blocks while the used percentage is above the threshold; a later check unblocks by itself (`db_disk_usage_monitor.py`). A blocked server answers `POST /v1/traces` with 507 (`authorization.py`). The flag does not stop spans that were accepted before.

### F2 The size limit deletes nothing `confirmed`

The settings' text says that deletions are not blocked (`config.py`), and the retention sweeper does not read the flag (`retention.py`). Room comes back only when traces expire or the owner deletes them.

### F3 The retention policy that the setting creates runs once a week `confirmed`

`PHOENIX_DEFAULT_RETENTION_POLICY_DAYS` (default 0, which keeps everything) gives the default policy its age, and the policy's cron expression is `0 0 * * 0` (`facilitator.py`). The sweeper wakes each hour and applies a policy only in the hour of the policy's cron run (`retention.py`). So a trace older than the set age stays until the next Sunday's run, and a run that finds Phoenix stopped is not made up.

### F4 The default policy is made once `supported`

`facilitator.py` creates the default policy only when none exists and does not change an existing one. A later change of the setting does not change a database that has a policy.

### F5 The one setting that bounds memory for incoming spans is the span queue `confirmed`

`PHOENIX_MAX_SPANS_QUEUE_SIZE` defaults to 20,000 spans; its text calls it a heuristic and estimates about 1 GiB at that size, so about 50 KiB a span (`config.py`). It counts spans and not bytes (`bulk_inserter.py`), a request is refused with 503 while the queue is full (`utils.py`), and one accepted request can go past the bound. 0 switches the check off.

### F6 Other memory has no setting `supported`

The trace endpoint reads the whole request body into memory, also after decompressing it, and caps neither (`traces.py`). SQLite's page cache is fixed in the code at 32,000 KiB for the writer and 2,000 KiB for each of up to 16 readers (`engines.py`). The queue of other database operations is fixed at 1,000 (`bulk_inserter.py`). No setting of `config.py` bounds the whole process. The memory of the web pages' queries, of the weekly deletion and of Phoenix's in-memory caches was not measured or read.

### F7 Phoenix reads its secrets from environment variables only `supported`

`PHOENIX_SECRET`, `PHOENIX_ADMIN_SECRET` and `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` are read with a helper around `os.getenv`, with no `_FILE` form and no file lookup (`config.py`). The first two need at least 32 characters with a digit and a lower case letter, and the admin secret must differ from the other. A password that is not given or is empty means `admin`.

### F8 The image has Python and no shell, and runs as a user that is not root `confirmed`

The last stage is built on `gcr.io/distroless/python3-debian13:nonroot`, its command is `-m phoenix.server.main serve`, and it declares no health check (Phoenix's `Dockerfile`). The distroless image's entry point is Python, and it holds no shell (its `README.md`). It makes `/home/nonroot`, owned by the nonroot user (`common/BUILD.bazel`).

### F9 An empty volume takes the files and the owner of the image's folder `supported`

Docker copies the content of the image's folder into an empty volume mounted there unless `volume-nocopy` is set (Docker's documentation, which does not speak of the owner). The owner is copied too, as Dash0's note says and as the gateway's image relies on (`config/gateway/Dockerfile`, lines 19 to 23). A folder that the image does not have would be made for root.

### F10 The health address needs no login `supported`

`/healthz` is declared without an authentication dependency (`app.py`).

### F11 The admin secret is a key with admin rights `confirmed`

A request with `Authorization: Bearer` and the value of `PHOENIX_ADMIN_SECRET` is accepted with admin rights, with no key made in the web pages (`bearer_auth.py`; the task states that it tried this).

### F12 The default model is in the packaged price list `supported`

The list holds `claude-haiku-5-5` with 0.10 and 0.50 US dollars per million input and output tokens, and five times that above 100,000 prompt tokens (`v1.json`). Phoenix fetches newer prices from the internet unless `PHOENIX_ALLOW_EXTERNAL_RESOURCES` is `false` (`config.py`). Whether another model is in the list was not checked.

### F13 One setting keeps Phoenix from fetching from the internet `supported`

`PHOENIX_ALLOW_EXTERNAL_RESOURCES=false` stops fetches on Phoenix's own initiative and its telemetry trackers; `PHOENIX_TELEMETRY_ENABLED=false` and `PHOENIX_DISABLE_AGENT_ASSISTANT=true` are settings of their own (`config.py`).

### F14 Watchtower leaves a labelled container alone `supported`

A container with the label `com.centurylinklabs.watchtower.enable` set to `false` is not updated (Watchtower's documentation).

### F15 A port published on loopback is not private on old Docker `supported`

Docker Engine releases before 28.0.0 let hosts on the same local network segment reach a port published on `127.0.0.1` (Docker's documentation).

### F16 Tailscale Serve adds and removes one entry at a time `supported`

`tailscale serve --bg --https=<port> <target>` adds an entry that stays after a restart, the same command with `off` in place of the target removes that entry, and `tailscale serve reset` removes all of them (Tailscale's documentation).

### F17 The first password must be changed at the first sign-in `supported`

The first admin, `admin@localhost`, is made with the password of the setting and marked to have it reset (`db/facilitator.py`). A later start applies the setting's value only while the account is so marked and still has the password `admin`. So a kept store keeps the password it has, the first generated one included, whatever value the setting then holds.

### F18 Phoenix works out a cost from OpenInference's names `confirmed`

For a model call's span, marked `LLM` under `openinference.span.kind`, Phoenix takes the model's name from the response's model name, `llm.model_name` or the request's model name, in that order, the provider from `llm.provider`, and the tokens from `llm.token_count.prompt`, `llm.token_count.completion` and `llm.token_count.total` (`cost_tracking/helpers.py`; the names are those of OpenInference's conventions, which the task also states). A price is matched by the model's name, and the provider only orders the matches (`cost_model_lookup.py`).

### F19 A plain `docker compose down` leaves a service with a profile running `confirmed`

`docker compose down` without `--profile` stops and removes only the services with no profile, and `--remove-orphans` does not add the others, as they are defined in the Compose file (Docker's documentation; Compose's maintainer). `scripts/manage.sh reset` runs `docker compose down -v --remove-orphans` with no profile and then removes the volume `homelab_postgres_data` and `.env` (lines 121 to 140). So a running `phoenix` stays up and keeps its volume, and, by inference, the secrets it was created with.

### F20 Phoenix prices cached tokens as parts of the prompt, with one price for a cache write `supported`

The cost calculator takes each key under `llm.token_count.prompt_details` as a token type and prices what is left of the prompt tokens as `input`; a type that has no price of its own is priced as `input`. No key or price tells a cache write of 5 minutes from one of 1 hour (`server/cost_tracking/cost_details_calculator.py`). The price list names the types `cache_read` and `cache_write` (`v1.json`). The lookup of a span reads no `llm.cost` attribute (`server/cost_tracking/helpers.py`). The task states the same of both cache names and of a sent cost.

### F21 The brain's default model takes the price of an older model's entry `supported`

A name is matched against an entry's `name_pattern` with a search, which may match anywhere in the name (`server/cost_tracking/cost_model_lookup.py`). No entry naming `claude-sonnet-5-6` was found in `v1.json`, which was read in parts, and the pattern `claude-sonnet-5` matches that name. Its entry prices a cache read at 0.20 US dollars per million tokens, where the repository holds 0.10 for `claude-sonnet-5-6` (`src/homespeaker/agent_evaluation.py`); input, output and cache write are the same. The entry of `claude-haiku-5-5` (F12) has the repository's prices for both cache names up to 100,000 prompt tokens.

### F22 A web search has no price in Phoenix `inferred`

A cost is worked out from token types only (F18, F20), and a search is not a count of tokens. The task states that Phoenix knows no price for a search.

## Conclusions

1. Phoenix can stop storing above a size on SQLite. It notices the size once a minute, so it can pass it by what arrives in that time, and it deletes nothing to make room (F1, F2).
2. With its setting of 30 days, a trace is deleted at the first weekly run after it is 30 days old (F3, F4).
3. Of what Phoenix holds in memory, the queue of spans is bounded by a setting; request bodies are not bounded at all; the rest is fixed in the code or unknown (F5, F6).
4. Its keys can follow the rule of secret files only through a step, run by the image's Python, that reads the files and starts the server with the values in its environment (F7, F8). This is reasoned, not tried.
5. A health check must be a Python program, and the data folder must be one that the image gives to the nonroot user (F8, F9, F10).
6. The default model is priced with no price configured in Phoenix (F12), from the names of F18.
7. A reset of the stack leaves the trace store running, with its data and its password, while `.env` is removed: new secrets reach the store only when its container is recreated, and the new first password does not open the kept one (F17, F19).
8. A cost worked out from the repository's prices can differ from the costs Phoenix shows for the same calls: a web search has no price in Phoenix (F22), a cache write has one price there whatever its lifetime (F20), and Phoenix's list has prices of its own, which differ for the brain's default model (F21) and for the text agent's above 100,000 prompt tokens (F12).

## Open questions

- Whether the image, run on the Pi, writes the external volume, answers a health check run by its Python and starts through a start-up step (F7 to F10): nothing was run.
- How much memory the web pages' queries, the weekly deletion and the caches take (F6).
