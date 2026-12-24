# Voice gateway

## Purpose

The voice gateway, `homespeaker gateway`, is the long-running program that holds the connection to the home speaker, so that spoken turns reach it, and speaks the texts given to `homespeaker say`. It runs as a service of the stack. The device is the home speaker, and a spoken turn and the speech models are those of `voice-turn.spec.md`. The messages that the gateway and the device exchange follow the contract in `docs/adr/voice-connection-with-follow-up-turns.adr.md`.

## Depends on

- `voice-turn.spec.md`: what happens during a spoken turn
- `follow-up-turn.spec.md`: when the gateway asks the device to listen again
- `speaker-voice.spec.md`: when the device drops a follow-up turn
- `settings.spec.md`: the device's address and key, the Claude key, the secret settings, the follow-up settings and the hiding of a secret's value
- `brain-client.spec.md`: the socket that the brain answers on
- `brain-service.spec.md`: the profile under which the brain runs
- `question-journal.spec.md`: the journal entry of a turn
- `question-cases.spec.md`: a stop waits for no check
- Outside: the device, which speaks ESPHome's native API
- Outside: Docker with Compose v2
- Outside: the hosts that serve the speech models

## Does not own

- Listening, answering, speaking and what is kept of a turn: `voice-turn.spec.md`
- The list of the services the stack defines: `overview.spec.md`
- Handing a question to the brain: `voice-hand-over.spec.md`
- The settings, their defaults and the hiding of a secret's value: `settings.spec.md`

## Behaviours

### GATE-B1 Starting needs the device's address and key and the Claude key

WHEN `homespeaker gateway` starts with `SPEAKER_HOST`, `SPEAKER_API_KEY` or `ANTHROPIC_API_KEY` not set (CFG-B2) THE command SHALL exit with code 2 and print the name of each of them that is not set.

- GIVEN no `SPEAKER_API_KEY` WHEN `homespeaker gateway` runs THEN it exits 2, names `SPEAKER_API_KEY` and makes no connection
- GIVEN all three set WHEN `homespeaker gateway` runs THEN it keeps running

### GATE-B2 The gateway connects out to the device

WHEN `homespeaker gateway` runs THE gateway SHALL connect to the device at `SPEAKER_HOST` over ESPHome's native API, encrypted with `SPEAKER_API_KEY`.

- GIVEN a device that accepts the key WHEN the gateway starts THEN the device has one encrypted connection from the gateway, on which its turns reach the gateway

### GATE-B3 The gateway accepts no connection

WHEN `homespeaker gateway` runs THE gateway SHALL accept no connection from the network.

- GIVEN a running gateway WHEN the TCP ports that it listens on are listed THEN there is none

### GATE-B4 The gateway keeps trying to connect

WHEN the connection to the device is lost, or a try to connect fails, THE gateway SHALL start the next try at most 30 seconds later.

- GIVEN a device that is switched off for 5 minutes WHEN it is switched on THEN the gateway is connected by a try that starts at most 30 seconds after the one before
- GIVEN a device that is off when the gateway starts WHEN it is switched on later THEN the gateway connects without being restarted

### GATE-B5 Each loss is logged once

WHEN the gateway loses its connection to the device, or its first try to connect fails, THE gateway SHALL write one log line about it, however many tries fail before it is connected.

- GIVEN the default log level and a device that stays off through ten tries WHEN the tries fail THEN one line in all tells of the loss
- GIVEN a connection that is lost, restored and lost a second time WHEN the log is read THEN it holds one line for each loss

### GATE-B6 A rejected key is logged once

WHEN the device rejects `SPEAKER_API_KEY` at a try to connect THE gateway SHALL write one log line that says the key was rejected, in place of the line of GATE-B5 when that try is the first, however many further tries the device rejects before the gateway is connected.

- GIVEN a wrong key WHEN the gateway starts and makes five tries THEN one line in all tells of the failed tries: it says the key was rejected and does not hold the key (CFG-B5)
- GIVEN a lost connection that the gateway has logged WHEN the device then rejects the key at several tries THEN one further line says the key was rejected

### GATE-B7 After a rejected key the gateway waits 30 seconds

WHEN the device has rejected `SPEAKER_API_KEY` THE gateway SHALL wait 30 seconds before its next try.

- GIVEN a wrong key WHEN the gateway keeps trying THEN its tries start 30 seconds apart

### GATE-B8 A lost connection ends the turn under way

WHEN the connection to the device is lost during a spoken turn THE gateway SHALL end that turn and not resume it after it has connected.

- GIVEN an answer that is playing WHEN the connection drops and comes back THEN the rest of that answer is not sent (TURN-B15)
- GIVEN a turn that is waiting for the agent WHEN the connection drops THEN its answer is never spoken

### GATE-B9 Each speech model is loaded once

WHEN `homespeaker gateway` runs THE gateway SHALL hold one copy of each speech model, however many turns it serves.

- GIVEN a gateway that has served 20 turns WHEN its loads of each model are counted THEN each model was loaded once

### GATE-B10 say speaks a text on the device

WHEN `homespeaker say` is run with a text while no spoken turn is under way THE command SHALL have the device speak that text.

- GIVEN a connected device WHEN `homespeaker say "Dinner is ready"` runs THEN the device speaks it and no model is called
- GIVEN no gateway running and `SPEAKER_HOST` and `SPEAKER_API_KEY` set WHEN `say` runs THEN the command connects to the device itself and the device speaks the text
- GIVEN an answer that is over and a follow-up turn not yet started WHEN `say` runs THEN the device speaks the text and starts no follow-up turn for that answer (SPK-B30)

### GATE-B11 say goes through a running gateway

WHEN `homespeaker say` is run while a gateway runs on the same computer THE command SHALL give the text to that gateway, through a Unix socket, and open no connection to the device.

- GIVEN a running gateway WHEN `say` runs THEN the device sees no second connection and speaks the text

### GATE-B12 say does not interrupt a turn

WHEN `homespeaker say` is run while a spoken turn is under way THE gateway SHALL leave that turn running, so that the text is not spoken.

- GIVEN an answer that is playing WHEN `say` runs THEN the answer plays to its end and the text is not spoken

### GATE-B13 A say or follow-up turn that nobody asked for ends unanswered

WHEN the device starts a turn with the phrase `say` that no `say` command asked for, or a follow-up turn that the gateway did not ask for (FUP-B1), THE gateway SHALL end it without an answer and without a model call.

- GIVEN a running gateway WHEN the device starts a turn with the phrase `say` on its own THEN the turn ends, nothing is transcribed and nothing is spoken
- GIVEN a gateway that has asked for no follow-up turn WHEN the device starts a turn with the phrase `follow-up` THEN the turn ends, nothing is transcribed and nothing is spoken
- GIVEN a follow-up turn asked for and then another turn that the device started WHEN a turn with the phrase `follow-up` starts before any new call THEN it ends the same way

### GATE-B14 The gateway service has a profile of its own

WHEN Compose starts the stack without the gateway's own profile, whatever other profiles are enabled, THE stack SHALL not start the `gateway` service.

- GIVEN only the `monitoring` profile enabled WHEN the stack starts THEN no gateway runs
- GIVEN the gateway's profile enabled WHEN the stack starts THEN the gateway runs

### GATE-B15 The gateway service declares a memory limit

WHEN the Compose file is read THE `gateway` service SHALL declare a memory limit.

- GIVEN the Compose file WHEN the `gateway` service is read THEN it sets a memory limit

### GATE-B16 The gateway service publishes no port

WHEN the Compose file is read THE `gateway` service SHALL publish no port.

- GIVEN the Compose file WHEN the `gateway` service is read THEN it has no published port

### GATE-B17 The gateway service does not run as root

WHEN the `gateway` service runs THE service SHALL run the gateway as a user other than root.

- GIVEN the running service WHEN the user of its process is read THEN it is not user 0

### GATE-B18 The health check follows the process and its models

WHEN Docker checks the health of the `gateway` service THE service SHALL report healthy only while the gateway process answers the check with its speech models loaded.

- GIVEN loaded models and a device that cannot be reached WHEN the health is checked THEN the service is healthy
- GIVEN a gateway that is still loading its models WHEN the health is checked THEN the service is not healthy
- GIVEN a gateway process that hangs WHEN the health is checked THEN the service is unhealthy

### GATE-B19 Models are kept in a named volume

WHEN the `gateway` service is restarted or recreated after it has fetched its speech models THE service SHALL read them from a named volume and download none.

- GIVEN a service that has fetched its models WHEN it is recreated with no way to reach the model hosts THEN it starts and reports healthy

### GATE-B20 The gateway service gets its secret settings as secret files

WHEN the `gateway` service starts THE service SHALL give the gateway exactly `ANTHROPIC_API_KEY`, `SPEAKER_API_KEY`, `PHOENIX_API_KEY` and `SPEAKER_HOME_POSITION`, as Compose secrets and none of them as an environment variable.

- GIVEN a running service with its keys and `SPEAKER_HOME_POSITION` set WHEN its environment and `docker inspect` are read THEN neither holds a key or the position
- GIVEN `.env` with an empty `PHOENIX_API_KEY` WHEN the service starts THEN the gateway counts it as not set
- GIVEN `.env` with a `SPEAKER_HOME_POSITION` WHEN the service starts THEN the gateway counts it as set

### GATE-B21 The gateway comes first on busy cores

WHEN the gateway service starts on a host whose Docker uses systemd's control groups THE stack SHALL run it in the top-level slice `speaker.slice`, whose processor weight in the repository is ten times that of the other slices.

- GIVEN programs of a logged-in user that keep every core busy WHEN the gateway turns speech into text THEN it gets more processor time than they do
- GIVEN an idle gateway WHEN other programs run THEN they get the processor as if it were not there

### GATE-B22 The control socket tells whether the device is connected

WHEN a program on the same computer asks the gateway for its status, through the Unix socket of GATE-B11, THE gateway SHALL answer whether its connection to the device is up at that moment.

- GIVEN a connected device and a spoken turn under way WHEN the status is asked THEN the answer is `connected`, before that turn ends
- GIVEN a device that is switched off WHEN the status is asked THEN the answer is `not connected`

### GATE-B23 The setup script names every secret of the gateway in .env

WHEN `./scripts/setup.sh`, on its own or with `volumes` or `services`, runs with `ENABLE_GATEWAY` `true` and a `.env` that has no line for a secret of the `gateway` service THE script SHALL add that line to `.env`, with no value, and change no other line.

- GIVEN `ENABLE_GATEWAY=true` in `.env`, no line for `SPEAKER_API_KEY` and a last line with no line end WHEN `./scripts/setup.sh volumes` runs THEN `SPEAKER_API_KEY=` is added on a line of its own
- GIVEN `ENABLE_GATEWAY=false` in the same `.env` WHEN `./scripts/setup.sh volumes` runs THEN `.env` is as it was
- GIVEN `ENABLE_GATEWAY=true` and the line `SPEAKER_HOME_POSITION=52.52,13.41` WHEN `./scripts/setup.sh services` runs THEN that line is as it was

### GATE-B24 The gateway reaches the brain's socket

WHEN the `gateway` and `brain` services run on one host THE `gateway` service SHALL reach the socket of BASK-B1 through a folder of the host that both services mount.

- GIVEN both services running WHEN a program in the `gateway` service asks the brain THEN the brain receives the message

### GATE-B25 The gateway runs without the brain

WHEN the stack starts with the gateway's profile enabled and not the brain's (BSVC-B1) THE stack SHALL start the `gateway` service.

- GIVEN only the gateway's profile enabled WHEN the stack starts THEN the gateway runs and reports healthy
- GIVEN the Compose file WHEN the `gateway` service is read THEN it declares no dependency on the `brain` service

### GATE-B27 A missing control is warned about

WHEN the gateway connects to a device that has no `barge_in` event or no `speak` action THE gateway SHALL log a warning that names the missing one.

- GIVEN a device without the event WHEN the gateway connects THEN one warning names `barge_in`
- GIVEN a device without the action WHEN the gateway connects THEN one warning names `speak`

### GATE-B28 A device that lacks a control is still served

WHEN the device that the gateway is connected to has no `barge_in` event, no `speak` action or no `listen` action THE gateway SHALL answer the device's questions as it otherwise does.

- GIVEN a device without `listen` WHEN a question is answered THEN the answer is spoken, no follow-up turn is asked for and no error is logged
- GIVEN a device without `barge_in` WHEN a question is asked THEN it is answered

### GATE-B29 say needs the speak action

WHEN `homespeaker say` is run while the device has no `speak` action THE command SHALL speak nothing, print one line that says so and exit with code 1.

- GIVEN a running gateway and a device without the action WHEN `say` runs THEN the line says that the speaker has no `speak` action and the command exits 1
- GIVEN no gateway running and the same device WHEN `say` runs THEN it ends the same way

### GATE-B26 The gateway service gets its settings as environment variables

WHEN the `gateway` service starts THE service SHALL give the gateway, as environment variables with the values that Compose has for them, `SPEAKER_HOST`, `SPEAKER_LANGUAGE`, `SPEAKER_PLACE_NAMES`, `SPEAKER_LLM_MODEL`, `SPEAKER_LOG_LEVEL`, `SPEAKER_TIMEZONE`, `SPEAKER_CASE_DAYS`, `PHOENIX_URL`, `SPEAKER_FOLLOW_UP_SECONDS`, `SPEAKER_FOLLOW_UP_PAUSE_MS` and `SPEAKER_FOLLOW_UP_TURNS`.

- GIVEN `SPEAKER_FOLLOW_UP_SECONDS=0` in `.env` WHEN the service starts THEN the gateway's value is 0
- GIVEN `.env` without the follow-up settings WHEN the service starts THEN the gateway uses their defaults (CFG-B15)

### GATE-B30 A stop ends the turn under way

WHEN `homespeaker gateway` gets SIGTERM or SIGINT during a turn THE gateway SHALL end that turn on the device before it closes its connection.

- GIVEN an answer that is playing WHEN the gateway gets SIGTERM THEN the device is told that the turn has ended (TURN-B9) and receives no more of the answer

### GATE-B31 A stop waits for what the turns still do

WHEN `homespeaker gateway` gets SIGTERM or SIGINT THE gateway SHALL exit only once the agent's run, the journal entry (JRN-B2) and the trace (TURN-B21) of each turn that it has ended are done.

- GIVEN a turn that is waiting for the model WHEN the gateway gets SIGTERM THEN it exits after the model has answered, and the journal holds the turn's entry
- GIVEN a check of a question under way WHEN the gateway gets SIGTERM THEN it exits without the verdict (CASE-B16)

### GATE-B32 A stop ends the command with code 0

WHEN `homespeaker gateway` gets SIGTERM or SIGINT THE command SHALL exit with code 0.

- GIVEN a connected gateway with no turn under way WHEN it gets SIGTERM THEN its connection to the device closes and it exits 0
- GIVEN a gateway that is still loading its speech models WHEN it gets SIGINT THEN it exits 0 and has made no connection to the device

## Acceptance criteria

- GATE-AC1 (GATE-B1): `homespeaker gateway` without `SPEAKER_HOST`, `SPEAKER_API_KEY` or `ANTHROPIC_API_KEY` exits 2, names what is missing and connects to nothing
- GATE-AC2 (GATE-B2): A device that accepts only the key receives one encrypted connection from the gateway
- GATE-AC3 (GATE-B3): A running gateway listens on no TCP port
- GATE-AC4 (GATE-B4): After a loss and after a failed try, the next try starts at most 30 seconds later, and a device that comes back is connected
- GATE-AC5 (GATE-B5): A device that stays away through many tries leaves one log line about the loss
- GATE-AC6 (GATE-B6): With a key that is wrong from the start, one log line in all tells of the failed tries, it says that the key was rejected, and no line holds the key
- GATE-AC7 (GATE-B7): With a wrong key, the tries are 30 seconds apart
- GATE-AC8 (GATE-B8): A turn that is under way when the connection drops is not resumed after the gateway has connected
- GATE-AC9 (GATE-B9): After several turns, each speech model has been loaded once
- GATE-AC10 (GATE-B10): `homespeaker say` with a text, with and without a running gateway, makes the device speak that text and calls no model
- GATE-AC11 (GATE-B11): With a gateway running, `homespeaker say` opens no connection to the device
- GATE-AC12 (GATE-B12): `say` during a turn leaves the turn's answer playing and its own text unspoken
- GATE-AC13 (GATE-B13): A `say` turn and a follow-up turn that nobody asked for are ended with no transcription and no model call
- GATE-AC14 (GATE-B14): The gateway service of `docker-compose.yml` belongs to a profile that no other service has
- GATE-AC15 (GATE-B15): The gateway service of `docker-compose.yml` sets a memory limit
- GATE-AC16 (GATE-B16): The gateway service of `docker-compose.yml` publishes no port
- GATE-AC17 (GATE-B17): The gateway image runs as a user other than root
- GATE-AC18 (GATE-B18): The health check of the gateway service passes with loaded models and no device, and fails while models load and when the process hangs
- GATE-AC19 (GATE-B19): The gateway's models are in a named volume, and a recreated service starts with no access to the model hosts
- GATE-AC20 (GATE-B20): The gateway service of `docker-compose.yml` names the four secrets of GATE-B20 as secrets and none in its environment, and no other service names `SPEAKER_API_KEY`
- GATE-AC21 (GATE-B21): The gateway service of `docker-compose.yml` runs in `speaker.slice`, no other service does, and `config/systemd/speaker.slice` sets a `CPUWeight` of 1000
- GATE-AC22 (GATE-B22): The status answered on the control socket is `connected` while the device is connected, also during a turn, and `not connected` after the connection is lost
- GATE-AC23 (GATE-B23): With the gateway enabled, `setup.sh volumes` and `setup.sh services` add to `.env` an empty line for each secret of the gateway service that it does not name and change no other line, and with the gateway not enabled they leave `.env` as it is
- GATE-AC24 (GATE-B24): The `gateway` and `brain` services of `docker-compose.yml` mount the same host folder at the place where the client looks for the brain's socket
- GATE-AC25 (GATE-B25): The `gateway` service of `docker-compose.yml` declares no dependency on the `brain` service and starts without it
- GATE-AC27 (GATE-B27): Connecting to a device without `barge_in`, and to one without `speak`, logs a warning that names the missing one
- GATE-AC28 (GATE-B28): A question asked on a device without `barge_in`, `speak` or `listen` is answered, and without `listen` no follow-up turn is asked for and no error is logged
- GATE-AC29 (GATE-B29): `homespeaker say` against a device without `speak`, with and without a running gateway, speaks nothing, prints one line and exits 1
- GATE-AC26 (GATE-B26): The gateway service of `docker-compose.yml` names each setting of GATE-B26 in its environment
- GATE-AC30 (GATE-B30): With SIGTERM or SIGINT during a turn, the device is told that the turn has ended and is sent no more of its answer
- GATE-AC31 (GATE-B31): After SIGTERM or SIGINT during a turn that asked the agent, the journal holds the turn's entry and its trace has been sent when the command has exited
- GATE-AC32 (GATE-B32): SIGTERM or SIGINT makes `homespeaker gateway` close its connection and exit with code 0, also while its models load
