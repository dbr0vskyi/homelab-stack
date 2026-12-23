# Home position entry

## Purpose

`./scripts/setup.sh position` stores the home's position in `.env` on the server, typed without being shown, so that it is entered once there and kept in `.env`. An entry of `SPEAKER_HOME_POSITION` is an assignment of that name in `.env` in any form that Docker Compose or the settings of `homespeaker` take as one: white space or `export` before the name, the name in single quotes, white space around `=`, `:` in place of `=`, a quoted value over several lines or the name alone, and in any letter case. A comment is no entry, and neither is a line inside the quoted value of another name.

## Depends on

- `settings.spec.md`: what `homespeaker` counts as a position (CFG-B11)
- Outside: Bash, 3.2 or later
- Outside: the `.env` file format as Docker Compose and the reader of the settings take it

## Does not own

- What `homespeaker` accepts as a position in the setting, and how it hides it: `settings.spec.md`
- What is sent to the weather service, and what of the home is never written: `weather-forecast.spec.md`
- What setup writes to `.env` on its own: `overview.spec.md`

## Behaviours

### POS-B1 The command asks for latitude and longitude

WHEN `./scripts/setup.sh position` runs where there is a `.env` THE script SHALL ask for `latitude, longitude`.

- GIVEN a `.env` WHEN the command starts at a terminal THEN it asks for `latitude, longitude` before anything is typed

### POS-B2 One line of input is the answer

WHEN the command reads its answer THE script SHALL take the first line of its input, from a terminal or a pipe, with or without a line end.

- GIVEN a pipe that holds `52.5163,13.3777` with no line end WHEN the command runs THEN that position is stored
- GIVEN a pipe that holds `52.5163,13.3777` and a second line WHEN the command runs THEN the position of the first line is stored and the second changes nothing

### POS-B3 A position is stored without spaces

WHEN the answer is a latitude from -90 to 90 and a longitude from -180 to 180 with a comma between them, each written as digits with an optional sign and an optional point followed by digits, with or without spaces around each, THE script SHALL store the two as typed, with the comma and no space.

- GIVEN the answer `52.5163, 13.3777` WHEN the command has ended THEN `.env` holds `SPEAKER_HOME_POSITION=52.5163,13.3777` and `homespeaker config` counts the position as set (CFG-B11)
- GIVEN the answer `+52.5163,13.37770` with spaces before and after it WHEN the command has ended THEN `.env` holds `SPEAKER_HOME_POSITION=+52.5163,13.37770`

### POS-B4 Anything else is refused

WHEN the answer is no position as POS-B3 takes one, an empty one included, THE script SHALL exit with a status that is not 0 and say that it expects a latitude and a longitude with a comma between them.

- GIVEN the answer `52.5163 13.3777`, or `52.,13.3777`, or one with a tab beside a number WHEN the command reads it THEN its status is not 0 and it says what it expects
- GIVEN a latitude just above 90 or a longitude just below -180 WHEN the command reads it THEN it is refused, while 90 and -180 are taken
- GIVEN no input at all WHEN the command reads it THEN its status is not 0 and it says what it expects

### POS-B5 A refusal changes nothing

WHEN the script refuses an answer THE script SHALL leave `.env` byte for byte as it was.

- GIVEN `.env` with `SPEAKER_HOME_POSITION=52.52,13.41` WHEN an answer is refused THEN `.env` is byte for byte the same

### POS-B6 No position is shown

WHEN `./scripts/setup.sh position` runs THE script SHALL show neither the typed answer nor a position that `.env` holds, on the screen or in what it prints.

- GIVEN a terminal WHEN the position is typed THEN its characters do not appear
- GIVEN a refused answer WHEN the message is printed THEN it does not repeat the answer
- GIVEN `.env` that holds an older position WHEN a new one is stored THEN neither of the two is printed

### POS-B7 No argument of a program holds a position

WHEN the script starts a program THE script SHALL put into its arguments nothing that it takes from the typed answer or from a position in `.env`.

- GIVEN the arguments of every program that the command starts WHEN a position is stored over an older one THEN none holds a number of either

### POS-B8 One entry is left, the new one

WHEN the script stores a position THE script SHALL leave `.env` with exactly one entry of `SPEAKER_HOME_POSITION`, written as the name, `=` and the position.

- GIVEN `.env` with `SPEAKER_HOME_POSITION=52.52,13.41` and, further down, `export SPEAKER_HOME_POSITION = "52.52,13.41"` WHEN `52.5163,13.3777` is stored THEN one entry of the name is left, `SPEAKER_HOME_POSITION=52.5163,13.3777`
- GIVEN `.env` without an entry of the name, whose last line has no line end, WHEN a position is stored THEN the entry stands on a line of its own

### POS-B9 Nothing but the entries changes

WHEN the script stores a position THE script SHALL leave every byte of `.env` outside the entries of `SPEAKER_HOME_POSITION` as it was, save the line end that a last line without one gets when an entry is added after it.

- GIVEN the comment `# SPEAKER_HOME_POSITION=52.52,13.41` WHEN a position is stored THEN the comment is byte for byte as it was
- GIVEN another name whose quoted value runs over lines, one of them beginning `SPEAKER_HOME_POSITION=`, WHEN a position is stored THEN that value is as it was

### POS-B10 The file keeps its mode

WHEN the script stores a position THE script SHALL leave `.env` with the permissions it had.

- GIVEN `.env` that its owner, the group and others can read WHEN a position is stored THEN all three can still read it
- GIVEN `.env` that only its owner can read WHEN a position is stored THEN only its owner can read it

### POS-B11 A link stays a link

WHEN the script stores a position where `.env` is a symbolic link THE script SHALL change the file that the link points to and keep the link.

- GIVEN `.env` that is a link to a file in another folder WHEN a position is stored THEN `.env` is still that link and the file holds the position

### POS-B12 An ended run leaves `.env` whole

WHEN Ctrl-C, a termination signal, a closed terminal or a failed write ends the script THE script SHALL leave `.env` holding either all of its old content or all of its new content.

- GIVEN the command is interrupted while it waits for the answer WHEN it has ended THEN `.env` is byte for byte as it was
- GIVEN the command is ended while it writes WHEN it has ended THEN `.env` is the old file or the complete new one
- GIVEN the new content cannot be written, as on a full disk, WHEN the command has ended THEN `.env` is byte for byte as it was

### POS-B13 No copy stays behind

WHEN the script ends, by itself or through Ctrl-C, a termination signal or a closed terminal, THE script SHALL leave behind no file that it made, other than `.env` or the file that `.env` links to, that holds a position or a copy of `.env`.

- GIVEN a position is stored WHEN the command has ended THEN no file that it made, beside `.env` or in the temporary folder, holds the position
- GIVEN the command is interrupted after the answer WHEN it has ended THEN no file that it made is left

### POS-B14 It says that the position is stored

WHEN the script has stored a position THE script SHALL say that it is stored and that the services that give the weather use it once they are recreated, with a command for each of them that recreates it alone.

- GIVEN a stored position WHEN the command ends THEN its status is 0 and its message names `docker compose --profile <name> up -d --force-recreate <name>` for each of `gateway`, `telegram` and `brain`, without the position

### POS-B15 No Docker and no service

WHEN `./scripts/setup.sh position` runs THE script SHALL do its work without calling Docker or anything that starts, stops or restarts a service.

- GIVEN a machine without Docker WHEN a position is stored THEN the command succeeds
- GIVEN running services WHEN a position is stored THEN none of them is started, stopped or restarted

### POS-B16 Without `.env` the command says how to make one

WHEN the command runs where there is no `.env` THE script SHALL exit with a status that is not 0 and say how to create `.env`.

- GIVEN no `.env` WHEN the command runs THEN it names `./scripts/setup.sh env`, its status is not 0 and no `.env` is made

### POS-B17 The help lists the command

WHEN `./scripts/setup.sh help` runs THE script SHALL list `position` among its commands.

- GIVEN `./scripts/setup.sh help` WHEN what it prints is read THEN it names `position` and says that it stores the home's position in `.env`

### POS-B18 The setup guide names the command

WHEN `docs/setup-guide.md` is read THE repository SHALL name `./scripts/setup.sh position` in it as the way to set the home's position.

- GIVEN the setup guide WHEN it says how to set `SPEAKER_HOME_POSITION` THEN it names `./scripts/setup.sh position`

## Acceptance criteria

- POS-AC1 (POS-B1): Started where there is a `.env`, the command asks for `latitude, longitude`
- POS-AC2 (POS-B2): A position given on a terminal or a pipe, with or without a line end, is taken, and further lines change nothing
- POS-AC3 (POS-B3): `52.5163,13.3777` and `52.5163, 13.3777` are stored as `SPEAKER_HOME_POSITION=52.5163,13.3777`, and `homespeaker config` then counts the setting as set and valid
- POS-AC4 (POS-B4): For an empty answer and for any other that is no position, the status is not 0 and the message says what is expected
- POS-AC5 (POS-B5): After a refused answer `.env` is byte for byte as it was
- POS-AC6 (POS-B6): What is typed at a terminal is not shown, and what the command prints holds neither the typed position nor one that `.env` held
- POS-AC7 (POS-B7): No argument of a program that the command starts holds a number of a position
- POS-AC8 (POS-B8): After the command `.env` has exactly one entry of `SPEAKER_HOME_POSITION`, and it holds the new position
- POS-AC9 (POS-B9): After the command `.env` differs from before only in the entries of `SPEAKER_HOME_POSITION`
- POS-AC10 (POS-B10): `.env` has the mode it had before the command
- POS-AC11 (POS-B11): A `.env` that is a link is still a link after the command, and the file it points to holds the position
- POS-AC12 (POS-B12): After Ctrl-C, a termination signal, a closed terminal or a failed write, `.env` holds its whole old or its whole new content
- POS-AC13 (POS-B13): After the command, an interrupted one included, no file that it made, other than `.env` or the file that `.env` links to, holds a position or a copy of `.env`
- POS-AC14 (POS-B14): The command says that the position is stored, without the value, and names for each service that gives the weather the command that recreates that service alone
- POS-AC15 (POS-B15): The command succeeds where there is no Docker, and starts, stops and restarts no service
- POS-AC16 (POS-B16): Without `.env` the status is not 0, the message says how to create one and none is created
- POS-AC17 (POS-B17): `./scripts/setup.sh help` lists `position`
- POS-AC18 (POS-B18): `docs/setup-guide.md` names `./scripts/setup.sh position` as the way to set the home's position
