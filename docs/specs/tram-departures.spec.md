# Tram departures

## Purpose

The departure board tells when the next trams leave a Kraków stop, from ZTP Kraków's public tram timetable and live feed, with live times where the city publishes them and a notice where they cannot be had. A person asks it with the `homespeaker trams next` command, and a program with a typed Python function. A usable feed is a live feed that has arrived in full, can be read and carries a timestamp of its own; its age is judged after it is taken (TRAM-B18). The match share of two texts is their Ratcliff/Obershelp similarity, from 0 to 1: twice their matching characters, found as the longest common run and then likewise on each side of it, divided by the characters of both.

## Depends on

- `settings.spec.md`: the data folder that `SPEAKER_DATA_DIR` names (CFG-B2)
- Outside: ZTP Kraków's tram timetable, `https://gtfs.ztp.krakow.pl/GTFS_KRK_T.zip`, in the GTFS Schedule format
- Outside: ZTP Kraków's tram live feed, `https://gtfs.ztp.krakow.pl/TripUpdates_T.pb`, in the GTFS-Realtime format
- Outside: the system clock

## Does not own

- The `SPEAKER_DATA_DIR` setting, how it is read and its default: `settings.spec.md`
- What the agent's tram tool answers when a name selects no stop: `tram-departures-tool.spec.md`

## Behaviours

### TRAM-B1 A stop is every platform of its name

WHEN departures are listed for a stop THE departure board SHALL draw them from every platform that carries the stop's name.

- GIVEN two platforms named `Rondo Mogilskie`, one served by line 4 and the other by line 10 WHEN the stop is asked for THEN departures of both lines are listed

### TRAM-B2 Case and Polish diacritics do not matter in a stop name

WHEN a stop name is asked for THE departure board SHALL match it against the timetable's stop names without regard to letter case or Polish diacritics.

- GIVEN a stop named `Łagiewniki` WHEN `lagiewniki` is asked for THEN the stop is `Łagiewniki`
- GIVEN a stop named `Mały Płaszów` WHEN `MALY PLASZOW` is asked for THEN the stop is `Mały Płaszów`

### TRAM-B3 A whole name wins, else the only name holding the text

WHEN a stop name is asked for THE departure board SHALL select the stop whose whole name it is or, when it is no stop's whole name, the only stop whose name contains it.

- GIVEN stops `Bronowice` and `Bronowice Małe` WHEN `bronowice` is asked for THEN only `Bronowice` is selected
- GIVEN `Czerwone Maki P+R` is the only stop name that contains `maki` WHEN `maki` is asked for THEN that stop is selected

### TRAM-B4 A name that selects no stop is refused with stop names

WHEN an asked name is no stop's whole name and is contained in no stop name or in several THE `homespeaker trams next` command SHALL exit with code 2 and print the up to 5 stop names closest to it, taken from those that contain it when any does, else from those similar to it, or say that no stop has a similar name.

- GIVEN stops `Dworzec Główny Tunel` and `Dworzec Główny Zachód` and none named `Dworzec Główny` WHEN `dworzec glowny` is asked for THEN the command exits 2 and prints both names
- GIVEN a stop `Łagiewniki` and no stop name that contains `lagiewnicki` WHEN `lagiewnicki` is asked for THEN the command exits 2 and `Łagiewniki` is among the names printed
- GIVEN stops `Mistrzejowice` and `Turowicza` and no stop name that contains or is similar to `bronowice` WHEN `bronowice` is asked for THEN the command exits 2, says that no stop has a similar name and prints no stop name
- GIVEN more than 5 stop names that contain `plac` WHEN `plac` is asked for THEN the 5 closest to it are printed, not the first 5 of the alphabet

### TRAM-B40 Likeness compares a whole name and its parts

WHEN no stop name contains an asked name THE departure board SHALL take as a stop name's likeness to it the highest match share of the asked name with the whole stop name or with a run of as many of its words as the asked name has, compared with and without spaces, reading `w` as `v` and ignoring case and Polish diacritics (TRAM-B2).

- GIVEN a stop `Wierzbowa` WHEN `vierzbova` is asked for THEN its likeness is 1
- GIVEN a stop `Stara Olszyna` WHEN `olszina` is asked for THEN its likeness is that of the word `Olszyna`, 6/7
- GIVEN a stop `Brzezina` WHEN `bre zina` is asked for THEN its likeness is that of the two without spaces, 14/15

### TRAM-B41 A similar name has a likeness of 0.7 or more

WHEN no stop name contains an asked name THE departure board SHALL count a stop name as similar to the asked name (TRAM-B4) exactly when its likeness (TRAM-B40) is 0.7 or more.

- GIVEN a stop name at a likeness of 0.7 WHEN the name is asked for THEN that stop name is offered
- GIVEN every stop name at a likeness below 0.7 WHEN the name is asked for THEN the command says that no stop has a similar name

### TRAM-B5 Departures come from the next 60 minutes

WHEN departures are listed for a stop THE departure board SHALL take them from the next 60 minutes, whatever service date they belong to.

- GIVEN departures 59 and 61 minutes from now WHEN the stop is asked for THEN only the first is listed
- GIVEN a departure that left 1 minute ago WHEN the stop is asked for THEN it is not listed
- GIVEN it is 23:40 and a trip of the next date's service leaves at 00:10 WHEN the stop is asked for THEN it is listed

### TRAM-B6 The soonest departure comes first

WHEN more than one departure is listed THE departure board SHALL order them by the time they leave, the soonest first.

- GIVEN departures 12 and 3 minutes from now WHEN the stop is asked for THEN the one in 3 minutes comes first

### TRAM-B7 A line can be picked

WHEN a line is given with the stop, as `--line` on the command line, THE departure board SHALL list only the departures of that line.

- GIVEN a stop served by lines 1 and 6 WHEN `homespeaker trams next bronowice --line 6` runs THEN only departures of line 6 are printed
- GIVEN a line with no departure at the stop WHEN that line is given THEN the command prints that there is no departure and exits 0

### TRAM-B8 Only services active on the date run

WHEN departures are listed THE departure board SHALL take a trip for a service date only when `calendar.txt` and `calendar_dates.txt` together make the trip's service active on that date.

- GIVEN a service with 0 for every weekday that `calendar_dates.txt` adds for today WHEN the stop is asked for THEN its trips are listed
- GIVEN a service that `calendar.txt` runs today and `calendar_dates.txt` removes for today WHEN the stop is asked for THEN its trips are not listed

### TRAM-B9 A timetable time counts from its service date

WHEN the timetable gives a departure time THE departure board SHALL count it from noon minus 12 hours of the trip's service date in Europe/Warsaw time, whatever `SPEAKER_TIMEZONE` holds.

- GIVEN a trip of Monday's service timetabled at 25:10:00 WHEN the stop is asked for on Tuesday at 00:50 THEN it is listed as 20 minutes from now
- GIVEN a date on which the clocks in Warsaw change WHEN a departure of that date's service timetabled at 05:00:00 is listed THEN it leaves at 05:00 on the clock
- GIVEN `SPEAKER_TIMEZONE=Asia/Tokyo` WHEN a departure timetabled at 10:00:00 is listed THEN its time is 10:00 in Warsaw

### TRAM-B10 A trip is listed once at a stop

WHEN a trip leaves a stop more than once THE departure board SHALL list it no more than once, at its last departure from that stop.

- GIVEN a trip that leaves one platform of the stop at 10:02 and another at 10:04 WHEN the stop is asked for at 10:00 THEN it is listed once, at 10:04

### TRAM-B11 A trip that ends at the stop is not listed

WHEN a trip's last call is at the stop asked for THE departure board SHALL not list that trip.

- GIVEN a trip whose last two calls are at two platforms of the stop WHEN the stop is asked for THEN the trip is not listed
- GIVEN a trip that starts at the stop and ends there WHEN the stop is asked for THEN the trip is not listed
- GIVEN a trip that calls at the stop and goes on WHEN the stop is asked for THEN the trip is listed

### TRAM-B12 Only trips of the timetable are listed

WHEN the live feed holds a trip that is not in the timetable THE departure board SHALL not list it.

- GIVEN a live time at the stop for a trip that is not in the timetable WHEN the stop is asked for THEN the trip is not listed

### TRAM-B13 A live update sets the time of a departure

WHEN the live feed gives a time or a delay for a trip's departure from the stop THE departure board SHALL treat it as a live departure at the time the update gives.

- GIVEN a departure timetabled 2 minutes ago with a live time 3 minutes from now WHEN the stop is asked for THEN it is listed as live, in 3 minutes
- GIVEN a departure timetabled in 55 minutes with a live time 65 minutes from now WHEN the stop is asked for THEN it is not listed

### TRAM-B14 A delay carries to later stops

WHEN a trip's live update says nothing about the stop but gives a time or a delay for an earlier stop, with no "no data" mark since, THE departure board SHALL treat the departure as live, as late or early as at the nearest such stop.

- GIVEN a trip 4 minutes late two stops before, with nothing later in the feed WHEN the stop is asked for THEN it is listed as live, 4 minutes after its timetable time
- GIVEN the same, and the stop between marked as skipped WHEN the stop is asked for THEN it is listed the same way

### TRAM-B15 A departure without live data is scheduled

WHEN no live time or delay applies to a departure that still runs THE departure board SHALL list it at its timetable time, marked scheduled.

- GIVEN a live feed with no update for the trip WHEN the stop is asked for THEN the departure is listed at its timetable time, marked scheduled
- GIVEN updates only for stops after the one asked for WHEN the stop is asked for THEN the departure is marked scheduled
- GIVEN a "no data" mark between the last stop with a live time and the stop WHEN the stop is asked for THEN the departure is marked scheduled

### TRAM-B16 A skipped platform gives no departure

WHEN the live feed says a trip will not stop at the platform a departure leaves from THE departure board SHALL not list that departure.

- GIVEN an update that marks the stop's platform as skipped by a trip due in 5 minutes WHEN the stop is asked for THEN the trip is not listed

### TRAM-B17 A cancelled trip is not listed

WHEN the live feed marks a trip as cancelled or deleted THE departure board SHALL not list any departure of it.

- GIVEN a live feed that cancels a trip due in 5 minutes WHEN the stop is asked for THEN the trip is not listed
- GIVEN the same feed stamped 6 minutes ago WHEN the stop is asked for THEN the trip is listed as scheduled

### TRAM-B18 Slow, unreadable or old live data is unavailable

WHEN the live feed is not fetched within 3 seconds, cannot be read or is older than 5 minutes by its own timestamp THE departure board SHALL treat the live data as unavailable.

- GIVEN a live feed that has not arrived after 3 seconds WHEN the stop is asked for THEN every departure is listed at its timetable time, marked scheduled
- GIVEN a live feed stamped 6 minutes ago WHEN the stop is asked for THEN the live data counts as unavailable
- GIVEN a live feed stamped 4 minutes ago WHEN the stop is asked for THEN its times are used

### TRAM-B19 The command prints one line per departure

WHEN `homespeaker trams next` finds departures THE command SHALL print one line per departure with its line number, its headsign, the minutes from now until it leaves and whether its time is live or scheduled.

- GIVEN a live departure of line 6 in 4 minutes WHEN the command runs THEN one line holds 6, the headsign, 4 and that the time is live

### TRAM-B20 The command says when there is no departure

WHEN no departure asked for leaves in the next 60 minutes THE `homespeaker trams next` command SHALL print one line that says so in place of the departure lines.

- GIVEN a stop whose next departure is 2 hours away WHEN the command runs THEN it prints one line that says no departure leaves in the next 60 minutes

### TRAM-B21 The command prints the notices

WHEN `homespeaker trams next` answers for a stop while the live data is unavailable or the timetable may be out of date THE command SHALL print a notice for each of the two that holds, on a line of its own, beside the departures or the line that there are none.

- GIVEN unavailable live data, a timetable that may be out of date and no departure WHEN the command runs THEN it prints the no-departure line, a line on the live data and a line on the timetable
- GIVEN available live data and a timetable downloaded today WHEN the command runs THEN it prints neither notice

### TRAM-B22 An answered stop exits 0

WHEN `homespeaker trams next` answers for a stop, with or without departures and notices, THE command SHALL exit with code 0.

- GIVEN no departure in the next 60 minutes WHEN the command runs THEN it exits 0
- GIVEN a timetable that may be out of date WHEN the command runs THEN it exits 0

### TRAM-B23 The function returns departure records

WHEN a program calls the Python function for a stop, with or without a line, THE function SHALL return the departures the command would list, each a record of line, headsign, stop name, departure time, minutes from now and live or scheduled.

- GIVEN a stop with two departures in the next 60 minutes WHEN the function is called for it THEN it returns two records, the soonest first
- GIVEN a departure with a live update WHEN the function is called THEN its record holds the updated time as a Europe/Warsaw time and says live

### TRAM-B24 The function carries the notices

WHEN the Python function returns for a stop THE function SHALL say in its result whether the live data was unavailable and whether the timetable may be out of date.

- GIVEN unavailable live data WHEN the function is called THEN the result says so beside the scheduled departures
- GIVEN available live data and a timetable downloaded today WHEN the function is called THEN the result says neither

### TRAM-B25 The function raises for an unknown stop

WHEN the Python function is called with a name that selects no stop THE function SHALL raise an error for an unknown stop that holds the stop names the command would print.

- GIVEN a name contained in two stop names and equal to none WHEN the function is called with it THEN the error holds both names

### TRAM-B26 The function raises when there is no timetable

WHEN the Python function is called while no timetable is cached and none can be downloaded THE function SHALL raise an error that a caller can tell apart from the unknown-stop error.

- GIVEN an empty data folder and a failing download WHEN the function is called THEN it raises the no-timetable error

### TRAM-B27 The first query of a day downloads the timetable

WHEN departures are asked for, no timetable downloaded on the current Europe/Warsaw date is cached and no download is held back (TRAM-B36) THE departure board SHALL download the timetable into the folder that `SPEAKER_DATA_DIR` names (CFG-B2).

- GIVEN an empty data folder WHEN departures are asked for THEN the timetable is requested and kept in that folder
- GIVEN a timetable downloaded yesterday WHEN departures are asked for today THEN the timetable is requested
- GIVEN a download that failed an hour ago, on the same date WHEN departures are asked for THEN the timetable is requested

### TRAM-B28 A timetable downloaded today is not requested again

WHEN departures are asked for and a timetable downloaded on the current Europe/Warsaw date is cached THE departure board SHALL answer from it without requesting the timetable.

- GIVEN a download made at 00:05 today WHEN departures are asked for at 23:55 THEN no request for the timetable is made

### TRAM-B29 A failed download falls back to the cached timetable

WHEN a timetable download fails, or brings a file that cannot be read as a timetable, and an earlier download is cached THE departure board SHALL answer from that copy as one that may be out of date.

- GIVEN a copy from yesterday and a download that fails WHEN departures are asked for THEN yesterday's copy answers and the timetable may be out of date
- GIVEN a copy from yesterday and a download that brings a file cut short WHEN departures are asked for THEN yesterday's copy answers and is kept
- GIVEN a copy from yesterday and a download whose calendar files list no service WHEN departures are asked for THEN yesterday's copy answers and is kept

### TRAM-B30 Without any timetable the command fails

WHEN a timetable download fails, or brings a file that cannot be read as a timetable, and none is cached THE `homespeaker trams next` command SHALL say that the timetable is not available and exit with code 1.

- GIVEN an empty data folder and a download that fails WHEN the command runs THEN it says the timetable is not available and exits 1

### TRAM-B34 A download has 30 seconds in all

WHEN a timetable download has not arrived in full 30 seconds after its request THE departure board SHALL treat that download as failed.

- GIVEN a download that has arrived in full after 29 seconds WHEN departures are asked for THEN the downloaded timetable answers
- GIVEN a copy from yesterday and a download that still sends after 30 seconds WHEN those seconds have passed THEN yesterday's copy answers as one that may be out of date
- GIVEN an empty data folder and a server that sends nothing WHEN 30 seconds have passed THEN `homespeaker trams next` says the timetable is not available

### TRAM-B35 A silent download ends after 5 seconds when a copy can answer

WHEN a timetable download receives nothing for 5 seconds while an earlier download is cached THE departure board SHALL treat that download as failed.

- GIVEN a copy from yesterday and a server that sends nothing WHEN 5 seconds have passed THEN yesterday's copy answers as one that may be out of date
- GIVEN a copy from yesterday and a download that sends a part every 4 seconds WHEN it arrives in full 20 seconds after its request THEN it replaces the copy
- GIVEN an empty data folder and a server that sends nothing for 6 seconds and then the whole file WHEN it arrives THEN it answers the query

### TRAM-B36 A failed download pauses further ones

WHEN departures are asked for less than 10 minutes after a download into the `SPEAKER_DATA_DIR` folder failed or brought a file that cannot be read as a timetable, in whichever run of `homespeaker`, THE departure board SHALL not request the timetable.

- GIVEN a download that failed 9 minutes ago in a program that called the Python function WHEN `homespeaker trams next` runs THEN no request for the timetable is made
- GIVEN a download that failed 10 minutes ago WHEN departures are asked for THEN the timetable is requested

### TRAM-B37 A held-back download answers as a failed one

WHEN a timetable download is held back as TRAM-B36 says THE departure board SHALL answer as it does after a failed download (TRAM-B26, TRAM-B29, TRAM-B30).

- GIVEN a copy from yesterday and a download that failed 5 minutes ago WHEN departures are asked for THEN yesterday's copy answers and the timetable may be out of date
- GIVEN an empty data folder and a download that failed 5 minutes ago WHEN `homespeaker trams next` runs THEN it says the timetable is not available and exits 1

### TRAM-B42 A replaced timetable is never read half written

WHEN one run of `homespeaker` replaces the cached timetable while another reads it or downloads it into the same `SPEAKER_DATA_DIR` folder (CFG-B2) THE departure board SHALL give each read a complete timetable, the earlier one or the new one.

- GIVEN a copy from yesterday and two runs that ask for departures at the same moment WHEN both download THEN both answer from a complete timetable
- GIVEN a query that reads yesterday's copy WHEN another run finishes its download THEN the query reads a complete timetable

### TRAM-B31 A query on a cached timetable ends within 500 milliseconds

WHEN `homespeaker trams next` runs after an earlier run has answered from today's timetable THE command SHALL finish in under 500 milliseconds on a developer's machine, not counting the time it waits for the live feed.

- GIVEN a run that has already answered from today's timetable WHEN the command runs again THEN it takes less than 500 milliseconds, the wait for the live feed left out

### TRAM-B32 The README names the source of the data

WHEN the repository's `README.md` is read THE repository SHALL name ZTP Kraków in it as the source of the tram data.

- GIVEN `README.md` WHEN it is read THEN it names ZTP Kraków as the source of the timetable and the live feed

### TRAM-B33 A live feed that stalls or arrives broken is requested again

WHEN no usable feed has arrived 0.4 seconds after the latest request for the live feed was sent THE departure board SHALL request the feed again, up to 3 requests in all.

- GIVEN a first request that stalls and a second that is answered WHEN departures are asked for THEN the second is sent 0.4 seconds after the first and they are live
- GIVEN a first request that brings a usable feed 0.3 seconds after it was sent WHEN departures are asked for THEN the feed is requested once
- GIVEN a usable feed stamped 6 minutes ago that the first request brings at once WHEN departures are asked for THEN the feed is requested once (TRAM-B18)

### TRAM-B38 The first usable feed is used

WHEN requests of TRAM-B33 bring a usable feed within the 3 seconds of TRAM-B18 THE departure board SHALL use the one that arrives first, whichever request brought it.

- GIVEN a first request that is answered after 2 seconds and two later ones that stall WHEN departures are asked for THEN the feed of the first is used
- GIVEN a first answer that is empty and a second that is whole WHEN departures are asked for THEN they are live

### TRAM-B39 A failed request is followed 0.3 seconds later

WHEN a request for the live feed ends without a usable feed while no other request for it is unanswered THE departure board SHALL send the next request, while TRAM-B33 allows one, 0.3 seconds after that failure, or when TRAM-B33 has it due if that comes first.

- GIVEN a first request that is refused at once WHEN departures are asked for THEN the second is sent 0.3 seconds after the refusal
- GIVEN a first request that is refused 0.2 seconds after it was sent WHEN departures are asked for THEN the second is sent 0.4 seconds after the first
- GIVEN a first request still unanswered and a second that is refused at once WHEN departures are asked for THEN the third is sent 0.4 seconds after the second

## Acceptance criteria

- TRAM-AC1 (TRAM-B1): A stop's departures include those of every platform with its name
- TRAM-AC2 (TRAM-B2): A name typed in lower case without Polish diacritics selects a stop whose name has capitals and diacritics
- TRAM-AC3 (TRAM-B3): A whole stop name selects that stop alone, though a longer stop name contains it
- TRAM-AC4 (TRAM-B3): A text that only one stop name contains selects that stop
- TRAM-AC5 (TRAM-B4): A text that is part of two stop names and the whole of none makes the command exit 2 and print both names
- TRAM-AC6 (TRAM-B4): A misspelled name that no stop name contains makes the command exit 2 and print at most 5 stop names, the misspelled stop's name among them
- TRAM-AC7 (TRAM-B5): A departure 59 minutes away is listed, and one 61 minutes away and one a minute gone are not
- TRAM-AC8 (TRAM-B5): Shortly before midnight, a departure of the next date's service within 60 minutes is listed
- TRAM-AC9 (TRAM-B6): Departures are listed in order of the time they leave, the soonest first
- TRAM-AC10 (TRAM-B7): `homespeaker trams next` with `--line` prints departures of that line only
- TRAM-AC11 (TRAM-B8): A trip is listed only for a date on which `calendar.txt` and `calendar_dates.txt` together make its service active
- TRAM-AC12 (TRAM-B9): A departure timetabled at 25:10:00 is listed at 01:10 of the date after its service date
- TRAM-AC13 (TRAM-B9): On a date the clocks change, a departure timetabled at 05:00:00 is listed at 05:00
- TRAM-AC14 (TRAM-B9): With `SPEAKER_TIMEZONE` set to another zone, departure times are still the Warsaw ones
- TRAM-AC15 (TRAM-B10): A trip that leaves two platforms of the stop is listed once, at the later time
- TRAM-AC16 (TRAM-B11): A trip whose last call is at the stop is not listed, also when it starts there
- TRAM-AC17 (TRAM-B12): A trip that only the live feed holds is not listed
- TRAM-AC18 (TRAM-B13): A departure with a live update is listed as live, and the 60 minutes are counted to its updated time
- TRAM-AC19 (TRAM-B14): A delay given at an earlier stop moves the departure by the same amount and marks it live
- TRAM-AC20 (TRAM-B15): A departure that no live update reaches is listed at its timetable time as scheduled
- TRAM-AC21 (TRAM-B16): A trip that skips the platform it would leave from is not listed
- TRAM-AC22 (TRAM-B17): A cancelled trip and a deleted one are not listed
- TRAM-AC23 (TRAM-B18): With a live feed that takes longer than 3 seconds, departures are listed as scheduled and the live data counts as unavailable
- TRAM-AC24 (TRAM-B18): A live feed stamped 6 minutes ago, or one that cannot be read, counts as unavailable
- TRAM-AC25 (TRAM-B19): Each departure line holds the line number, the headsign, the minutes from now and live or scheduled
- TRAM-AC26 (TRAM-B20): With no departure in the next 60 minutes the command prints one line that says so
- TRAM-AC27 (TRAM-B21): Each notice that applies is printed on its own line, beside departures and beside the no-departure line
- TRAM-AC28 (TRAM-B22): The command exits 0 for a selected stop, with departures, without them and with notices
- TRAM-AC29 (TRAM-B23): The function's records hold those six values for the departures the command lists for the same stop and line
- TRAM-AC30 (TRAM-B24): The function's result tells whether the live data was unavailable and whether the timetable may be out of date
- TRAM-AC31 (TRAM-B25): For a name that selects no stop the function raises an error holding the stop names the command would print
- TRAM-AC32 (TRAM-B26): With no cached timetable and a failing download the function raises its no-timetable error
- TRAM-AC33 (TRAM-B27): A query with no download from today, and no failed download in the last 10 minutes, requests the timetable and keeps it in the `SPEAKER_DATA_DIR` folder
- TRAM-AC34 (TRAM-B28): A second query on the same Warsaw date makes no request for the timetable
- TRAM-AC35 (TRAM-B29): When the download fails or brings a file that is not a readable timetable, the cached one answers as one that may be out of date
- TRAM-AC36 (TRAM-B30): With no cached timetable and a failed download the command says the timetable is not available and exits 1
- TRAM-AC37 (TRAM-B31): A run on a timetable already used today ends within 500 milliseconds, the wait for the live feed left out
- TRAM-AC38 (TRAM-B32): `README.md` names ZTP Kraków as the source of the data
- TRAM-AC39 (TRAM-B4): Of more than 5 stop names that contain the text, the 5 closest to it are printed
- TRAM-AC40 (TRAM-B33, TRAM-B38): When the first request for the live feed stalls or brings an empty body, a second one makes the departures live
- TRAM-AC41 (TRAM-B38): A live feed that takes 2 seconds to arrive is used
- TRAM-AC42 (TRAM-B34): A download that has not arrived in full 30 seconds after its request is given up as failed, with a cached copy and without one
- TRAM-AC43 (TRAM-B35): With a copy cached, a download that sends nothing for 5 seconds is given up as failed, and one that sends a part every 4 seconds goes on
- TRAM-AC44 (TRAM-B36): For 10 minutes after a failed download no run of `homespeaker` requests the timetable, and the first query after them does
- TRAM-AC45 (TRAM-B37): In those 10 minutes a query answers from an earlier copy as one that may be out of date, or says the timetable is not available when none is cached
- TRAM-AC46 (TRAM-B4): A name that no stop name contains or is similar to makes the command exit 2 and say that no stop has a similar name, with no stop name
- TRAM-AC47 (TRAM-B33): With a first request for the live feed that stalls, a second is sent 0.4 seconds after it
- TRAM-AC48 (TRAM-B33): With a first request that brings a usable feed within 0.4 seconds, the feed is requested once
- TRAM-AC49 (TRAM-B33): With requests that all stall or fail, the live feed is requested 3 times and no more
- TRAM-AC50 (TRAM-B39): After a request fails with no other unanswered, the next is sent 0.3 seconds later, or 0.4 seconds after the latest request when that is sooner
- TRAM-AC51 (TRAM-B39): A request that fails while an earlier one is unanswered leaves the next one due 0.4 seconds after the latest request
- TRAM-AC52 (TRAM-B40): A name that no stop name contains, and that reads as a stop's name once spaces are left out and `w` is read as `v`, makes the command offer that stop
- TRAM-AC53 (TRAM-B40): A one-word name that no stop name contains, with a match share of 0.7 or more with one word of a stop name and less than 0.7 with the whole name, makes the command offer that stop
- TRAM-AC54 (TRAM-B41, TRAM-B4): With no stop name that contains the asked name, a stop name at a likeness below 0.7 to it is never offered, and one at 0.7 or more is offered when no more than 5 reach 0.7
- TRAM-AC55 (TRAM-B42): While two runs download the timetable into one data folder, every read of it sees a complete timetable
