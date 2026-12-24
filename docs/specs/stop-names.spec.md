# Stop names

## Purpose

A person names a tram stop by typing it or by saying it, so the name may be written without diacritics, shortened, misspelled or written as speech recognition heard it. This spec says which stop a name selects and which stop names are offered when it selects none. A stop, its name, the `homespeaker trams next` command and the departure board are those of `tram-departures.spec.md`. The match share of two texts is their Ratcliff/Obershelp similarity, from 0 to 1: twice their matching characters, found as the longest common run and then likewise on each side of it, divided by the characters of both. A stop name contains a text when the text stands in it, compared as TRAM-B2 says, from the start of a word; a word starts at the start of the name and after every character that is no letter and no digit.

## Depends on

- `tram-departures.spec.md`: the stops, their names, the departure board and the `homespeaker trams next` command

## Does not own

- The departures of a stop and what the command prints for them: `tram-departures.spec.md`
- Which stop the agent's tram tool takes by itself in place of a name, and what it answers for a name that selects none: `tram-departures-tool.spec.md`

## Behaviours

### TRAM-B2 Case and Polish diacritics do not matter in a stop name

WHEN a stop name is asked for THE departure board SHALL match it against the timetable's stop names without regard to letter case or Polish diacritics.

- GIVEN a stop named `Łagiewniki` WHEN `lagiewniki` is asked for THEN the stop is `Łagiewniki`
- GIVEN a stop named `Mały Płaszów` WHEN `MALY PLASZOW` is asked for THEN the stop is `Mały Płaszów`

### TRAM-B3 A whole name wins, else the only name holding the text

WHEN a stop name is asked for THE departure board SHALL select the stop (TRAM-B1) whose whole name it is or, when it is no stop's whole name, the only stop whose name contains it.

- GIVEN stops `Bronowice` and `Bronowice Małe` WHEN `bronowice` is asked for THEN only `Bronowice` is selected
- GIVEN `Czerwone Maki P+R` is the only stop name that contains `maki` WHEN `maki` is asked for THEN that stop is selected
- GIVEN a stop `Stara Olszyna` and no name that contains `szyna` WHEN `szyna` is asked for THEN no stop is selected, as it stands there only inside a word, and names are compared by likeness (TRAM-B41)

### TRAM-B4 A name that selects no stop is refused with stop names

WHEN an asked name is no stop's whole name and is contained in no stop name or in several THE `homespeaker trams next` command SHALL exit with code 2 and print up to 5 of the names that contain it, the highest match share with it first, or, when none contains it, up to 3 similar names (TRAM-B41), the most alike first, or say that no stop has a similar name.

- GIVEN more than 5 stop names that contain `plac`, and one that has these letters only inside a word, WHEN `plac` is asked for THEN the command exits 2 and prints the 5 of the former closest to it, not the first 5 of the alphabet, and never the latter
- GIVEN a stop `Łagiewniki` and no stop name that contains `lagiewnicki` WHEN `lagiewnicki` is asked for THEN the command exits 2 and `Łagiewniki` is among the names printed
- GIVEN the stops `Wierzbowa` and `Brzezina` WHEN `kalinowa` is asked for THEN the command exits 2, says that no stop has a similar name and prints no stop name

### TRAM-B40 Likeness by spelling compares a whole name and its parts

WHEN no stop name contains an asked name THE departure board SHALL take as a stop name's likeness by spelling to it the highest match share of the asked name with the whole stop name or with a run of as many of its words as the asked name has, compared with and without spaces, reading `w` as `v` and ignoring case and Polish diacritics (TRAM-B2).

- GIVEN a stop `Wierzbowa` WHEN `vierzbova` is asked for THEN its likeness by spelling is 1
- GIVEN a stop `Stara Olszyna` WHEN `olszina` is asked for THEN its likeness by spelling is that of the word `Olszyna`, 6/7
- GIVEN a stop `Brzezina` WHEN `bre zina` is asked for THEN its likeness by spelling is that of the two without spaces, 14/15

### STOP-B1 Likeness by sound weighs the consonants

WHEN no stop name contains an asked name THE departure board SHALL take as a stop name's likeness by sound to it the highest, over the whole stop name and each run of as many of its words as the asked name has, of 0.6 times the match share of the two, written as they sound (STOP-B2, STOP-B3) and without spaces, plus 0.4 times that of their consonants, the letters other than `a`, `e`, `i`, `o` and `u`.

- GIVEN a stop `Stara Olszyna` WHEN `olshina` is asked for THEN its likeness by sound is 1, as the word `Olszyna` and `olshina` are both written `olsina`
- GIVEN a stop `Wawel` WHEN `vovil` is asked for THEN its likeness by sound is 0.76: 0.6 times a match share of 0.6, plus 0.4 times the match share of `vvl` and `vvl`, which is 1

### STOP-B2 Letters that sound alike are written alike

WHEN the departure board compares names by sound THE departure board SHALL write each without case, Polish diacritics (TRAM-B2) and any character but letters, digits and spaces, and then replace in this order: `sch`→`s`, `szcz`→`s`, `sz`→`s`, `cz`→`c`, `ch`→`h`, `sh`→`s`, `rz`→`z`, `zh`→`z`, `dz`→`z`, `ck`→`k`, `ph`→`f`, `th`→`t`, `qu`→`kw`, `x`→`ks`, `w`→`v`, `j`→`y`, `tz`→`c`, `ts`→`c`, `ie`→`e`, `ee`→`i`, `oo`→`u`, `ou`→`u`, `y`→`i`, `q`→`k`.

- GIVEN the stop `Mały Płaszów` WHEN it is compared by sound THEN it is written `mali plasov`
- GIVEN the stop `Czerwone Maki P+R` WHEN it is compared by sound THEN it is written `cervone maki pr`
- GIVEN the stop `Rondo Mogilskie` WHEN it is compared by sound THEN it is written `rondo mogilske`

### STOP-B3 A hard c is written k, and a repeated letter once

WHEN the replacements of STOP-B2 are made in a name THE departure board SHALL then write `k` for each `c` that stands before `a`, `o`, `u`, `k`, `l`, `r` or `t` or at the end of the whole name, and after that write once each letter that stands twice or more in a row.

- GIVEN the name `Plac` WHEN it is compared by sound THEN it is written `plak`
- GIVEN the name `czarna` WHEN it is compared by sound THEN it is written `karna`, the `c` that `cz` left being before `a`
- GIVEN the name `willa` WHEN it is compared by sound THEN it is written `vila`

### TRAM-B41 A similar name has a likeness of 0.55 or more

WHEN no stop name contains an asked name THE departure board SHALL count a stop name as similar to it (TRAM-B4) exactly when its likeness to it, the higher of its likeness by spelling (TRAM-B40) and by sound (STOP-B1), is 0.55 or more.

- GIVEN a stop name at a likeness of 0.55 WHEN the name is asked for THEN that stop name is offered
- GIVEN every stop name below 0.55, by spelling and by sound WHEN the name is asked for THEN the command says that no stop has a similar name
- GIVEN a stop `Wawel` WHEN `vovil` is asked for THEN its likeness is 0.76, that by sound, while by spelling it is 0.6

## Acceptance criteria

- TRAM-AC2 (TRAM-B2): A name typed in lower case without Polish diacritics selects a stop whose name has capitals and diacritics
- TRAM-AC3 (TRAM-B3): A whole stop name selects that stop alone, though a longer stop name contains it
- TRAM-AC4 (TRAM-B3): A text that only one stop name contains selects that stop
- TRAM-AC5 (TRAM-B4): A text that is part of two stop names and the whole of none makes the command exit 2 and print both names
- TRAM-AC6 (TRAM-B4, TRAM-B41): A misspelled name that no stop name contains, similar to the stop meant and more alike to it than to any other, makes the command exit 2 and print at most 3 stop names, that stop's first
- TRAM-AC39 (TRAM-B4): Of more than 5 stop names that contain the text, the 5 closest to it are printed
- TRAM-AC46 (TRAM-B4): A name that no stop name contains or is similar to makes the command exit 2 and say that no stop has a similar name, with no stop name
- TRAM-AC52 (TRAM-B40): A name that no stop name contains, and that reads as a stop's name once spaces are left out and `w` is read as `v`, makes the command offer that stop
- TRAM-AC53 (TRAM-B40): A one-word name that no stop name contains, with a match share of 0.55 or more with one word of a stop name and less than 0.55 with the whole name, makes the command offer that stop when no more than 3 names are similar
- TRAM-AC54 (TRAM-B41, TRAM-B4): With no stop name that contains the asked name, a stop name below 0.55 to it by spelling and by sound is never offered, and one at 0.55 or more by either is offered when no more than 3 reach 0.55
- STOP-AC1 (STOP-B1, TRAM-B41): A name that no stop name contains, below 0.55 to a stop name by spelling and at 0.55 or more by sound, makes the command offer that stop when no more than 3 names are similar
- STOP-AC2 (STOP-B1): The likeness by sound of `vovil` to `Wawel` is 0.76, and that of `olshina` to `Stara Olszyna` is 1
- STOP-AC3 (STOP-B2): `Mały Płaszów` and `mali plasov` have a likeness by sound of 1, and so have `Czerwone Maki P+R` and `cervone maki pr`
- STOP-AC4 (STOP-B3): Each of `Plac` and `plak`, `czarna` and `karna`, and `willa` and `vila` has a likeness by sound of 1
- STOP-AC5 (TRAM-B3): A text that is no stop's whole name selects the only stop name in which it stands at the start of a word, and one that stands only inside words selects no stop and is compared by likeness
- STOP-AC6 (TRAM-B4): Of the stop names that have an asked text in them, only those that have it at the start of a word are offered for a text that several hold
