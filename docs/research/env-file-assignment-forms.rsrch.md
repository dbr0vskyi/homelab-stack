# Which lines of a `.env` file set a name, for Docker Compose and for the settings?

## Problem statement

Storing a value in `.env` so that it is the one that counts, with no older value left under the same name, needs to know which lines set a name. The file has two readers: Docker Compose, which hands `SPEAKER_HOME_POSITION` to the services (`docker-compose.yml`), and the settings of `homespeaker`, which read `.env` with python-dotenv 1.2.4 through pydantic-settings 2.16.4 (`uv.lock`). It blocks gap G4 and question U3 of `exact-home-position`. Sources were read on 23 December 2026.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Docker Compose, the `.env` file syntax | docs | https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/ |
| pydantic-settings, case sensitivity | docs | https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/ |
| Compose's `.env` parser, main branch | code | https://raw.githubusercontent.com/compose-spec/compose-go/main/dotenv/parser.go |
| python-dotenv 1.2.4, parser | code | https://raw.githubusercontent.com/theskumar/python-dotenv/v1.2.4/src/dotenv/parser.py |
| python-dotenv 1.2.4, the values of a file | code | https://raw.githubusercontent.com/theskumar/python-dotenv/v1.2.4/src/dotenv/main.py |
| pydantic-settings 2.16.4, names of a `.env` file | code | https://raw.githubusercontent.com/pydantic/pydantic-settings/v2.16.4/pydantic_settings/sources/utils.py |
| The settings of the repository | code | `src/homespeaker/settings.py` |

## Key findings

### F1 Both take white space and `export` before a name and white space around `=` `confirmed`

python-dotenv skips white space before a statement, takes an optional `(?:export[^\S\r\n]+)?` and allows white space on both sides of `=`. Compose's parser skips leading white space, strips a leading `export` followed by white space and trims the name before the separator.

### F2 Only Compose takes `:` as the separator `inferred`

Compose: "Delimiter separating key and value can be either `=` or `:`" (docs; the parser agrees). python-dotenv's name is `([^=\#\s]+)`, so in `NAME: value` the name it reads ends with the colon and the rest of the line is a parse error.

### F3 A quoted value can run over several lines in both `confirmed`

python-dotenv matches single- and double-quoted values across line ends. Compose's parser does the same (its docs name the single-quoted case). The assignment is all of those lines, and a line inside them sets nothing.

### F4 A name alone is taken too `supported`

python-dotenv gives a name with no `=` the value `None`, which replaces an earlier value of the same name in the file. Compose takes such a name's value from the environment and sets nothing when the environment has none. The settings count `None` as not given (`inferred` from the sources).

### F5 Of two assignments of a name, the later one wins `confirmed`

Compose's parser writes each assignment into one map entry, and python-dotenv does the same when it collects the values. The Compose documentation does not say which wins inside one file.

### F6 The settings take a name in any letter case `confirmed`

"By default, environment variable names are case-insensitive" (pydantic-settings docs). Its code lower-cases every name of a `.env` file, and the repository's settings leave `case_sensitive` at its default (`src/homespeaker/settings.py`). Compose keeps a name as written (`inferred` from its parser), so another spelling is another name to it.

### F7 Between two spellings of a name, the settings do not go by the last line `inferred`

python-dotenv keeps each name where it first stands, and pydantic-settings lower-cases the names in that order. Of two spellings, the one whose first line comes later in the file therefore wins, wherever the last line of each is.

### F8 A comment line sets nothing `confirmed`

"Lines beginning with `#` are processed as comments and ignored" (Compose docs). python-dotenv reads a line that starts with `#` as no name.

### F9 An empty value is not given for the settings `supported`

The settings set `env_ignore_empty`, so `NAME=` is as if the line were absent, while Compose sets the name to nothing.

### F10 python-dotenv takes a name in single quotes `supported`

Its parser has a form for `'NAME'=value`. Compose's handling of a quoted name was not read.

## Conclusions

1. An assignment sets `SPEAKER_HOME_POSITION` for at least one reader when, after white space and an optional `export`, it gives the name, quoted in single quotes or not and in any letter case for the settings, followed by `=`, by `:` or by nothing (F1, F2, F4, F6, F10).
2. An assignment whose value is quoted ends where the quote closes, which may be lines later (F3).
3. A new value counts for both readers, with no older one left, only when no other such assignment remains (F5, F6, F7).
4. A comment line and a line inside another name's quoted value are no assignments (F3, F8).

## Open questions

- The version of Docker Compose on the Pi was not checked; its parser was read on the main branch.
