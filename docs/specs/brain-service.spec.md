# Brain service

## Purpose

How the brain runs: as the `brain` service of the stack, started with `homespeaker brain`, and kept apart from every other program of the `homespeaker` package.

## Depends on

- `outbox.spec.md`: the data folder that the service shares with the bot
- `brain-client.spec.md`: the socket that the service answers on
- `brain-limits.spec.md`: how many text messages and background tasks are worked on at once
- `brain.spec.md`: how many voice questions are worked on at once, and the model the researcher asks for
- `brain-tasks.spec.md`: background tasks
- `question-cases.spec.md`: the noting of late results and the check
- `settings.spec.md`: `SPEAKER_CASE_DAYS`, `SPEAKER_LLM_MODEL`, the judge's model, the time zone and the default of the researcher's model
- `model-judge.spec.md`: the model that the judge's calls name
- `answer-judging.spec.md`: the days of its limits
- Outside: Docker with Compose v2

## Does not own

- The list of the services the stack defines: `overview.spec.md`
- How a program asks the service: `brain-client.spec.md`
- Where the settings and secrets are read from: `settings.spec.md`

## Behaviours

### BSVC-B1 The service has a profile of its own

WHEN Compose starts the stack without the profile `brain`, whatever other profiles are enabled, THE stack SHALL not start the `brain` service.

- GIVEN only the gateway's profile enabled WHEN the stack starts THEN no brain runs
- GIVEN the profile `brain` enabled WHEN the stack starts THEN the brain runs

### BSVC-B2 The memory limit rests on a measurement

WHEN the Compose file is read THE `brain` service SHALL declare a memory limit above the memory measured with the most runs at once at work, with that measurement written beside it.

- GIVEN the Compose file WHEN the `brain` service is read THEN it sets a limit, and a comment there gives the memory measured and how it was measured
- GIVEN three text messages and two background tasks, each researching, and two voice questions, each searching the web, at the same time WHEN the memory of the service is measured THEN its peak is below the limit
- GIVEN a Raspberry Pi whose kernel runs with `cgroup_disable=memory` WHEN the service runs THEN the limit is not enforced, and the numbers of runs at once (BLIM-B11, BRAIN-B23, BLIM-B27) are what bound its memory

### BSVC-B3 No port is open

WHEN the `brain` service runs THE service SHALL take messages over its Unix socket only, with no port listening or published.

- GIVEN the Compose file WHEN the `brain` service is read THEN it publishes no port and does not use the host's network

### BSVC-B4 The health check follows the socket

WHEN Docker checks the health of the `brain` service THE service SHALL report healthy only while it answers on the socket of BASK-B1.

- GIVEN a service that answers WHEN the health is checked THEN it is healthy
- GIVEN a service whose process does not answer on its socket WHEN the health is checked THEN it is not healthy

### BSVC-B5 The service does not run as root

WHEN the `brain` service runs THE service SHALL run the brain as a user other than root.

- GIVEN the running service WHEN the user of its process is read THEN it is not user 0

### BSVC-B6 The service gets only the keys it uses

WHEN the `brain` service starts THE service SHALL give the brain exactly `ANTHROPIC_API_KEY`, `PHOENIX_API_KEY` and `SPEAKER_HOME_POSITION`, as Compose secrets and none of them as an environment variable.

- GIVEN a running service WHEN its environment and `docker inspect` are read THEN neither holds a key
- GIVEN the Compose file WHEN the `brain` service is read THEN it names no token of the bot

### BSVC-B7 Memory and reminders are kept for the service's user

WHEN the brain keeps conversations, reminders and background tasks (`brain-tasks.spec.md`) THE brain SHALL keep them in the data folder that it shares with the bot (TGB-B18), in a folder that only its own user can read.

- GIVEN a service that is recreated WHEN a conversation's next message arrives THEN its memory and its reminders are there
- GIVEN the folder WHEN its permissions are read THEN no other user than the service's may read it

### BSVC-B8 The scripts start the service when it is enabled

WHEN `ENABLE_BRAIN` is `true`, in the environment or else in `.env`, THE scripts SHALL start the `brain` service with the other services, having made its volume, its socket folder and the lines of its secrets in `.env`.

- GIVEN `ENABLE_BRAIN=true` in `.env` and no line for a secret of the service WHEN the scripts start the stack THEN `brain` runs and `.env` has the line, empty
- GIVEN no `ENABLE_BRAIN` WHEN the scripts start the stack THEN no brain runs

### BSVC-B9 Only the service loads LangChain and Deep Agents

WHEN a `homespeaker` command other than `brain`, `eval` and `eval-check` starts, or a program loads the brain's client, THE program SHALL load neither LangChain nor Deep Agents.

- GIVEN `homespeaker ask`, `gateway`, `telegram` or `think` WHEN it starts THEN neither library is loaded
- GIVEN a program that loads the client WHEN it sends a message THEN neither library is loaded

### BSVC-B10 The models of `.env` reach the brain

WHEN the `brain` service starts THE service SHALL give the brain the values that `.env` holds for `SPEAKER_BRAIN_MODEL` and `SPEAKER_RESEARCHER_MODEL`.

- GIVEN `.env` with `SPEAKER_RESEARCHER_MODEL` naming a model WHEN the service starts THEN the brain's researcher asks for that model (BRAIN-B27)
- GIVEN `.env` without a line for it WHEN the service starts THEN the researcher asks for the default (CFG-B2)

### BSVC-B11 The service gets the settings for noting questions

WHEN the `brain` service starts THE service SHALL give the brain the values of `SPEAKER_CASE_DAYS` and `SPEAKER_LLM_MODEL` (CFG-B14, CFG-B2) that the stack's environment holds.

- GIVEN `SPEAKER_CASE_DAYS=0` in `.env` WHEN a late result of the brain is noted (CASE-B28) THEN no check is made and no case is kept
- GIVEN `SPEAKER_LLM_MODEL` in `.env` WHEN the brain checks an answer THEN the call names that model (CASE-B6)

### BSVC-B12 The service gets the settings for judging

WHEN the `brain` service starts THE service SHALL give the brain the values of `SPEAKER_JUDGE_MODEL` and `SPEAKER_TIMEZONE` (CFG-B2) that the stack's environment holds.

- GIVEN `SPEAKER_JUDGE_MODEL` in `.env` WHEN the brain judges an answer THEN each call names that model (JUDGE-B3)
- GIVEN `SPEAKER_TIMEZONE` in `.env` WHEN the brain counts a day's answers THEN its day is that of the zone (AJUD-B23)

## Acceptance criteria

- BSVC-AC1 (BSVC-B1): Without the profile `brain` the stack starts no brain
- BSVC-AC2 (BSVC-B2, BSVC-B3, BSVC-B5, BSVC-B6): The `brain` service of `docker-compose.yml` declares a memory limit with its measurement, publishes no port, runs as a user other than root and names its three keys and the home's position as secrets and none in its environment
- BSVC-AC3 (BSVC-B4): The health check passes while the service answers on its socket and fails when it does not
- BSVC-AC4 (BSVC-B7): Conversations and reminders survive a recreated service, and they and the background tasks kept lie in a folder that only its user can read
- BSVC-AC5 (BSVC-B8): With `ENABLE_BRAIN=true` the scripts make what the service needs and start it, and without it they do not
- BSVC-AC6 (BSVC-B9): Starting each `homespeaker` command but `brain`, `eval` and `eval-check`, and loading the client, loads neither LangChain nor Deep Agents
- BSVC-AC7 (BSVC-B2): With three text messages and two background tasks, each researching, and two voice questions, each searching the web, at work at once, the peak memory of the service's process is below the limit of `docker-compose.yml`
- BSVC-AC8 (BSVC-B10): The `brain` service of `docker-compose.yml` passes `SPEAKER_BRAIN_MODEL` and `SPEAKER_RESEARCHER_MODEL` from `.env` to the brain
- BSVC-AC9 (BSVC-B11): The `brain` service of `docker-compose.yml` passes `SPEAKER_CASE_DAYS` and `SPEAKER_LLM_MODEL` from the stack's environment
- BSVC-AC10 (BSVC-B12): The `brain` service of `docker-compose.yml` passes `SPEAKER_JUDGE_MODEL` and `SPEAKER_TIMEZONE` from the stack's environment
