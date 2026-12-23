# The weather at home uses the exact position

The forecast rounds the home's position to one decimal, about 10 kilometres, before it asks Open-Meteo. The owner decided that the exact position is used, and that it is entered once on the server and stored only there, in `.env`. This replaces the rounding of FCST-B1.

## What to build

### The exact position is sent

The forecast sends Open-Meteo the latitude and longitude as `SPEAKER_HOME_POSITION` holds them. A named place is sent as the place search gave it, so that there is one way for both. The numbers are sent in plain decimal notation, never as `1e-05`.

Everything that keeps the position private stays: it is in no log line at any level, error text, tool result, model request, trace, journal or file, neither exact nor rounded to any number of decimals, also when a request fails. What can be derived from it stays out as well, such as the coordinates of the grid point and the elevation that the service returns.

### The texts say what is true now

Specs, the setup guide, the README, `.env.example`, comments and docstrings that promise rounding, or say what leaves the house, are brought in line. The setup guide says plainly that Open-Meteo gets the exact position with each request for the weather at home, and that its server logs may hold coordinates and are deleted after 90 days (`docs/research/open-meteo-and-geonames-facts.rsrch.md`, F8). Finished task notes, plans, reports and reviews stay as they are.

If a decision record says that the position is rounded, `.claude/rules/temperspec/decision.rule.md` says how a new one replaces it. If none does, this change needs none: the spec holds the behaviour.

### A command to enter it

`./scripts/setup.sh position` writes the position into `.env`:

- It asks for "latitude, longitude", and what is typed is not shown.
- It takes two decimal numbers with a comma between them, with or without spaces around the comma and around the whole, as a map application copies them: `52.5163, 13.3777`. Latitude is from -90 to 90, longitude from -180 to 180. It writes them without spaces.
- It refuses anything else, an empty answer too, with a message that says what is expected and repeats nothing of what was typed. `.env` is then unchanged and the exit status is not 0.
- It replaces only the line of `SPEAKER_HOME_POSITION`, or adds one when there is none. Every other byte of `.env` stays as it was. Compose takes the last line of a name, so after the command the new value has to be the one that counts, and no older position may stay in another line of that name.
- The file keeps its mode, and stays a link if it is one. No copy of the file or of the position stays behind, also when the command is interrupted or fails.
- The position appears on no screen and in no log, and in no argument of a program that it starts, because every user of the machine can read those. `set_env_line` in `scripts/lib/services.sh` gives the line to `sed` as an argument, so it is not fit for this as it is.
- It says that the position is stored, without the value, and that the services that give the weather have to be recreated to use it, with the command for that. It starts, stops and restarts nothing itself and needs no Docker.
- Without `.env` it says how to create one and exits with a status that is not 0.
- It works with the input from a terminal and from a pipe. Bash on macOS is 3.2, and the tests run there as well as on Linux.

The command is in the help of `setup.sh`, and the setup guide names it as the way to set the position. The function belongs in a module in `scripts/lib/`.

## Limits

- Every example, test and text uses the position of Berlin, such as `52.5163,13.3777`, and no other. Nothing hints at where the home is.
- `evals/golden.yaml` stays as it is. Tests never touch the network. No new dependency.
- `tests/test_trams_speed.py` measures time and can fail when the machine is busy. Neither it nor the tram code is changed.

## Acceptance criteria

1. A request for the weather at home holds the position exactly as `SPEAKER_HOME_POSITION` has it, and a request for a named place holds the coordinates that the place search gave.
2. After a successful answer, a refused request, an unreachable service and an unreadable answer, at DEBUG level, no log line, error text, tool result, model request, trace, journal or file that the program writes holds the home's position, exact or rounded, or a coordinate or elevation the service returned for it.
3. No spec, guide, README, example file, comment or docstring says that the position is rounded, and the setup guide says that Open-Meteo gets the exact position and may keep coordinates in its server logs for up to 90 days.
4. `./scripts/setup.sh position` stores a position given as `52.5163,13.3777` or as `52.5163, 13.3777`, and `homespeaker config` then counts it as set and valid.
5. For anything that is no such position the command exits with a status that is not 0, says what is expected without repeating the input, and leaves `.env` byte for byte as it was.
6. After the command, `.env` differs only in the lines of `SPEAKER_HOME_POSITION`, of which one is left, and has the mode it had before. No other file that holds the position is left behind.
7. The position is neither in what the command prints nor in the arguments of any program it starts, and the command neither calls Docker nor starts, stops or restarts a service.
