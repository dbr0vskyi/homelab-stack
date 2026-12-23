# Trace store

## Purpose

The trace store is the service of the stack, `phoenix`, that keeps the traces of the agent's turns on the Pi, where the owner reads what each question did and what it cost. It is Arize Phoenix.

## Depends on

- `settings.spec.md`: `PHOENIX_URL` and `PHOENIX_API_KEY`
- `overview.spec.md`: the volume and the random values that setup prepares
- `text-agent.spec.md`: the entries that a trace holds
- Outside: Arize Phoenix, whose image the service runs
- Outside: Docker with Compose v2
- Outside: Watchtower, which updates the stack's containers
- Outside: Tailscale Serve, which gives the owner's devices access

## Does not own

- What a trace holds, when it is sent and to which project: `text-agent.spec.md`
- The list of the services the stack defines, and the volume and `.env` values that setup makes: `overview.spec.md`
- The settings and their defaults: `settings.spec.md`

## Behaviours

### TRC-B1 The trace store starts under its own profile only

WHEN the stack is started without the Compose profile `tracing` THE stack SHALL not start the `phoenix` service.

- GIVEN no profile WHEN `scripts/setup.sh services` or `docker compose up -d` runs THEN no `phoenix` container runs
- GIVEN the profile `tracing` WHEN Compose starts the stack THEN `phoenix` runs

### TRC-B2 The version of Phoenix is fixed

WHEN the Compose file is read THE `phoenix` service SHALL name an image tag that holds a version of three numbers.

- GIVEN the Compose file WHEN the image of `phoenix` is read THEN its tag holds a version such as `version-1.2.3` and is not `latest`

### TRC-B3 The service declares a memory limit

WHEN the Compose file is read THE `phoenix` service SHALL declare a memory limit of 1 GB.

- GIVEN the Compose file WHEN the `phoenix` service is read THEN its memory limit is 1 GB

### TRC-B4 The service declares a processor limit

WHEN the Compose file is read THE `phoenix` service SHALL declare a limit on the processor time it may use.

- GIVEN the Compose file WHEN the `phoenix` service is read THEN it sets a processor limit

### TRC-B5 Entries that wait are bounded in number

WHEN 2,000 entries of traces (AGT-B51) that the trace store has accepted wait to be written to its database THE trace store SHALL refuse further traces until fewer wait.

- GIVEN 2,000 entries that wait WHEN a program sends a trace THEN it is refused and not kept
- GIVEN 1,999 entries that wait WHEN a program sends a trace THEN it is accepted

### TRC-B6 Phoenix's optional helpers are off

WHEN the `phoenix` service runs THE service SHALL offer no MCP server, no code sandbox and no in-page assistant.

- GIVEN a running service WHEN an MCP client connects to it THEN no MCP server answers
- GIVEN its pages with a trace open WHEN the owner looks for an assistant THEN none is offered

### TRC-B7 The health check follows Phoenix's answer

WHEN Docker checks the health of the `phoenix` service THE service SHALL report healthy only while Phoenix answers its health address, `/healthz`.

- GIVEN a Phoenix that serves WHEN the health is checked THEN the service is healthy
- GIVEN a Phoenix that hangs WHEN the health is checked THEN the service is unhealthy

### TRC-B8 The trace store does not run as root

WHEN the `phoenix` service runs THE service SHALL run Phoenix as a user other than root.

- GIVEN the running service WHEN the user of its process is read THEN it is not user 0

### TRC-B9 Traces stay across restarts

WHEN the `phoenix` service is restarted or recreated THE service SHALL keep the traces it held, in the external volume `homelab_phoenix_data` (SYS-B11).

- GIVEN a kept trace WHEN the service is recreated THEN the trace can be read
- GIVEN a kept trace WHEN `docker compose down -v` has run and the service starts again THEN the trace can be read

### TRC-B10 Watchtower leaves the trace store alone

WHEN Watchtower looks for newer images THE stack SHALL have it skip the `phoenix` service.

- GIVEN a newer image of Phoenix WHEN Watchtower runs THEN the running `phoenix` container is not replaced

### TRC-B11 The trace store is published on the host's loopback only

WHEN the `phoenix` service runs THE stack SHALL publish of it port 6006 alone, on the host's loopback address `127.0.0.1`.

- GIVEN the running stack WHEN the ports that `phoenix` publishes are listed THEN there is one, `127.0.0.1:6006`, and none for gRPC

### TRC-B12 The services of the stack reach the trace store

WHEN `.env` gives no `PHOENIX_URL` (CFG-B2) THE stack SHALL give each of the `gateway`, `telegram` and `brain` services an address at which it reaches the `phoenix` service.

- GIVEN no `PHOENIX_URL` in `.env` and a running `phoenix` WHEN the bot answers a question THEN the trace store holds its trace
- GIVEN the same WHEN the gateway answers a spoken question THEN the trace store holds its trace

### TRC-B13 The trace store asks for a login or a key

WHEN someone asks the trace store for traces, or sends it one, without a login or a key THE trace store SHALL refuse the request.

- GIVEN a running service WHEN a trace is sent with no key THEN it is refused and not kept
- GIVEN a running service WHEN its pages are opened by someone who has not signed in THEN they ask for a sign-in and show no trace

### TRC-B14 The programs' key is accepted as it is

WHEN a trace arrives with the value of `PHOENIX_API_KEY` as its bearer key THE trace store SHALL accept it, with no key made in its pages.

- GIVEN a new trace store with the values that setup wrote (SYS-B12) WHEN a trace is sent with `PHOENIX_API_KEY` THEN it is kept
- GIVEN the same WHEN a trace is sent with another value THEN it is refused

### TRC-B15 The first sign-in takes the generated password

WHEN someone signs in to a new trace store as `admin@localhost` THE trace store SHALL take as the password the value of `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` and no other.

- GIVEN a new trace store WHEN that value is given THEN the sign-in is accepted
- GIVEN a new trace store WHEN the password `admin` is given THEN the sign-in is refused

### TRC-B16 Old traces are deleted

WHEN the trace store makes its weekly deletion of old traces THE trace store SHALL delete the traces that are more than 30 days old.

- GIVEN a trace of 31 days and one of 29 days WHEN the weekly deletion, on Sunday at 00:00 UTC, has run THEN the first is gone and the second is kept
- GIVEN a trace that is an hour short of 30 days old at a weekly deletion WHEN the next one runs a week later THEN it is deleted only then, at nearly 37 days old

### TRC-B17 A full trace store takes no new traces

WHEN the trace store finds, at its check once a minute, that the data in its database takes more than 2 GiB THE trace store SHALL refuse new traces until a check finds 2 GiB or less.

- GIVEN 2.1 GiB of data WHEN a trace is sent after the check THEN it is refused and the traces that are kept stay
- GIVEN a store that refuses WHEN the owner deletes traces until 1.9 GiB remain THEN from the next check it keeps new traces

### TRC-B18 The trace store calls nothing on the internet

WHEN the `phoenix` service runs THE service SHALL make no request to the internet of its own, for telemetry or for anything else.

- GIVEN a running service that holds traces WHEN its connections out are watched THEN it opens none to the internet
- GIVEN its pages open in a browser WHEN the browser's requests are watched THEN none goes to a tracking service

### TRC-B19 The trace store gets its secrets as files

WHEN the `phoenix` service starts THE stack SHALL give it `PHOENIX_SECRET`, `PHOENIX_API_KEY` and `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` as Compose secrets, none of them in the environment that `docker inspect` shows.

- GIVEN a running service WHEN `docker inspect` is read THEN it holds none of the three values
- GIVEN a running service WHEN the secret files in its container are listed THEN there is one for each of the three

### TRC-B23 An empty secret stops the trace store

WHEN one of the three secrets of the `phoenix` service (TRC-B19) is empty THE trace store SHALL not start.

- GIVEN an empty `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` WHEN the service starts THEN no Phoenix runs and the service's log names that secret
- GIVEN the three values that setup wrote (SYS-B12) WHEN the service starts THEN Phoenix serves

### TRC-B20 The setup guide explains the trace store

WHEN the setup guide is read THE repository SHALL give in it the steps to start the trace store, to sign in for the first time with the place of the first password, to open a trace and to delete all traces.

- GIVEN `docs/setup-guide.md` WHEN its part on traces is read THEN it gives the Compose command with the profile `tracing`, says that the first password is the value of `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` in `.env`, and how to open a trace and to delete all traces

### TRC-B22 The setup guide says that the first password is replaced

WHEN the setup guide is read THE repository SHALL say in it that the first sign-in asks for a new password, which then takes the place of the first one.

- GIVEN `docs/setup-guide.md` WHEN its part on signing in is read THEN it says that a new password is asked for and that the value in `.env` then does not apply

### TRC-B21 The setup guide explains access from the owner's devices

WHEN the setup guide is read THE repository SHALL give in it, with a placeholder for the host name, how the owner opens the trace store from their own devices with one added Tailscale Serve entry on an HTTPS port of its own, never Funnel, and how to remove only that entry.

- GIVEN that part of the guide WHEN its commands are run on a Pi that serves another application THEN the other entry stays as it is, also after the removal
- GIVEN that part of the guide WHEN it is read THEN it holds no Tailscale Funnel command

### TRC-B24 The setup guide says how long a trace stays

WHEN the setup guide is read THE repository SHALL say in it that the trace store deletes old traces once a week, so that a trace can stay up to 37 days.

- GIVEN `docs/setup-guide.md` WHEN its part on traces is read THEN it says that traces more than 30 days old are deleted weekly and that one can stay up to 37 days

### TRC-B25 The setup guide says what a reset leaves

WHEN the setup guide is read THE repository SHALL say in it what `scripts/manage.sh reset` leaves of the trace store.

- GIVEN that part of the guide WHEN it is read THEN it says that a reset stops no running `phoenix` and keeps the volume with its traces
- GIVEN the same WHEN it is read THEN it says that the kept store keeps its password, so the new first password does not open it, and that deleting all traces gives a store that takes the new one
- GIVEN the same WHEN it is read THEN it says that the store takes the new `PHOENIX_API_KEY` only once `phoenix` is recreated, and gives the command

## Acceptance criteria

- TRC-AC1 (TRC-B1): The `phoenix` service of `docker-compose.yml` has the profile `tracing` alone, no other service has it, and no script of the repository starts `phoenix`
- TRC-AC2 (TRC-B2): The image tag of `phoenix` holds a version of three numbers
- TRC-AC3 (TRC-B3, TRC-B4): The `phoenix` service declares a memory limit of 1 GB and a processor limit
- TRC-AC4 (TRC-B5): The `phoenix` service sets `PHOENIX_MAX_SPANS_QUEUE_SIZE` to 2000
- TRC-AC5 (TRC-B6): The `phoenix` service sets `PHOENIX_ENABLE_MCP_SERVER` to `false`, `PHOENIX_ALLOWED_SANDBOX_PROVIDERS` to `NONE` and `PHOENIX_DISABLE_AGENT_ASSISTANT` to `true`
- TRC-AC6 (TRC-B7): The health check of `phoenix` runs `/usr/bin/python3` on a program that asks `/healthz` on port 6006 and fails when that request fails
- TRC-AC7 (TRC-B8): The image tag of `phoenix` is a non-root one, ending in `-nonroot`, and the service sets no `user` that is root
- TRC-AC8 (TRC-B9): The external volume `homelab_phoenix_data` is mounted in `phoenix` at the folder that `PHOENIX_WORKING_DIR` names, the service's data folder
- TRC-AC9 (TRC-B10): The `phoenix` service carries the label `com.centurylinklabs.watchtower.enable` with the value `false`
- TRC-AC10 (TRC-B11): The `phoenix` service publishes exactly port 6006 on `127.0.0.1`
- TRC-AC11 (TRC-B12): With no `PHOENIX_URL` in `.env`, the address that `gateway` uses is the host's loopback port 6006 and the one that `telegram` and `brain` get reaches `phoenix` on the stack's network
- TRC-AC12 (TRC-B13): The `phoenix` service sets `PHOENIX_ENABLE_AUTH` to `true`
- TRC-AC13 (TRC-B14): The start command of `phoenix` hands Phoenix the value of the `PHOENIX_API_KEY` secret file as `PHOENIX_ADMIN_SECRET`, and that of the `PHOENIX_SECRET` file as `PHOENIX_SECRET`
- TRC-AC14 (TRC-B15): The start command of `phoenix` hands Phoenix the value of the `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` secret file under that name
- TRC-AC22 (TRC-B23): With any one of the three secret files empty, the start command of `phoenix` starts no Phoenix, and its message names that secret
- TRC-AC15 (TRC-B16): The `phoenix` service sets `PHOENIX_DEFAULT_RETENTION_POLICY_DAYS` to `30`
- TRC-AC16 (TRC-B17): The `phoenix` service sets `PHOENIX_DATABASE_ALLOCATED_STORAGE_CAPACITY_GIBIBYTES` to `2` and `PHOENIX_DATABASE_USAGE_INSERTION_BLOCKING_THRESHOLD_PERCENTAGE` to `100`
- TRC-AC17 (TRC-B18): The `phoenix` service sets `PHOENIX_TELEMETRY_ENABLED` and `PHOENIX_ALLOW_EXTERNAL_RESOURCES` to `false`
- TRC-AC18 (TRC-B19): The `phoenix` service of `docker-compose.yml` names the three secrets and holds none of them in its environment
- TRC-AC19 (TRC-B20): The setup guide gives the start command, the first sign-in with where the first password is, how to open a trace and how to delete all traces
- TRC-AC21 (TRC-B22): The setup guide says that the first sign-in asks for a new password, and that the value in `.env` then does not apply
- TRC-AC20 (TRC-B21): The setup guide gives one `tailscale serve` command on an HTTPS port of its own, the command that removes that entry only and a placeholder for the host name, and no Funnel command
- TRC-AC23 (TRC-B24): The setup guide says that old traces are deleted once a week and that a trace can stay up to 37 days
- TRC-AC24 (TRC-B25): The setup guide says that `manage.sh reset` stops no running `phoenix` and keeps the volume with its traces
- TRC-AC25 (TRC-B25): The setup guide says that after a reset the kept store keeps its password, which the new first password does not replace, and that deleting all traces gives a store that takes the new one
- TRC-AC26 (TRC-B25): The setup guide says that after a reset the store takes the new `PHOENIX_API_KEY` only once `phoenix` is recreated, and gives the command that recreates it
