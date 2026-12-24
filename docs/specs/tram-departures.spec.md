# Tram departures

## Purpose

The departure board tells when the next trams leave a Kraków stop, from ZTP Kraków's public tram timetable and live feed, with live times where the city publishes them and a notice where they cannot be had. A person asks it with the `homespeaker trams next` command, and a program with a typed Python function; a program can also ask it for the busiest stops. A usable feed is a live feed that has arrived in full, can be read and carries a timestamp of its own; its age is judged after it is taken (TRAM-B18).

## Depends on

- `tram-timetable.spec.md`: the cached copy of the timetable that answers, and the downloads that fail or are held back
- Outside: ZTP Kraków's tram timetable, `https://gtfs.ztp.krakow.pl/GTFS_KRK_T.zip`, in the GTFS Schedule format
- Outside: ZTP Kraków's tram live feed, `https://gtfs.ztp.krakow.pl/TripUpdates_T.pb`, in the GTFS-Realtime format
- Outside: the system clock

## Does not own

- How the timetable is downloaded, kept and replaced, and when a copy may be out of date: `tram-timetable.spec.md`
- Which stop a name selects, how alike two names are and which stop names are offered for a name that selects none: `stop-names.spec.md`
- What the agent's tram tool answers when a name selects no stop: `tram-departures-tool.spec.md`
- How many directions the agent's tram tool gives and what its result says about them: `tram-departures-tool.spec.md`
- How many of the busiest stops a second hearing names in its hint: `second-hearing.spec.md`

## Behaviours

### TRAM-B1 A stop is every platform of its name

WHEN departures are listed for a stop THE departure board SHALL draw them from every platform that carries the stop's name.

- GIVEN two platforms named `Rondo Mogilskie`, one served by line 4 and the other by line 10 WHEN the stop is asked for THEN departures of both lines are listed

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

### TRAM-B43 A line number is compared without case and outer spaces

WHEN a line is given with a stop THE departure board SHALL take as that line every line number of the timetable that equals the given text without regard to letter case and to the spaces around either.

- GIVEN a line `L5` that leaves the stop WHEN ` l5 ` is given THEN the departures of line `L5` are listed
- GIVEN a line `7` that leaves the stop and no line `07` WHEN `07` is given THEN no departure of line `7` is listed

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

### TRAM-B44 A line that no trip brings to a stop never stops there

WHEN the Python function is called for a stop and a line (TRAM-B43) of which no trip calls at any platform of the stop on any date that the timetable covers, a trip's last call included, THE function SHALL say in its result, and in no other, that the line never stops at the stop, naming the stop as the timetable writes it.

- GIVEN a line that calls at a stop only at weekends WHEN the function is called for them on a Tuesday THEN it returns no departure and does not say that the line never stops there
- GIVEN a line whose every trip that calls at a stop ends there WHEN the function is called for them THEN it does not say that the line never stops there
- GIVEN a line number that no trip has WHEN the function is called for `lagiewniki` and that line THEN it says that the line never stops at `Łagiewniki`

### TRAM-B45 A line that never stops there brings the other lines' departures

WHEN the Python function says that a line never stops at a stop (TRAM-B44) THE function SHALL give in its result, separately from that line's own departures, which are none, those it returns for the stop with no line given (TRAM-B23).

- GIVEN departures of lines `1` and `2` from a stop, one of them live, WHEN the function is called for the stop and line `9`, which never stops there, THEN it gives both, the soonest first, each live or scheduled as without a line
- GIVEN a stop with no departure in the next 60 minutes WHEN the function is called for it and a line that never stops there THEN it gives no departure of any line and says that the line never stops there

### TRAM-B46 A result with no departure holds the stop's directions

WHEN the Python function's result holds no departure at all, the other lines' departures of TRAM-B45 counted, THE function SHALL give in it, and in no other result, the directions of the stop, as headsigns.

- GIVEN a stop with no departure in the next 60 minutes WHEN the function is called for it THEN the result holds its directions
- GIVEN a line that stops at a stop and has no departure in that time while another line leaves it in 5 minutes WHEN the function is called for the stop and the line THEN the result holds directions
- GIVEN a line that never stops at a stop while another line leaves it in 5 minutes WHEN the function is called for them THEN the result holds no directions

### TRAM-B47 Directions are those of the trips that leave the stop

WHEN the Python function gives the directions of a stop THE function SHALL take them only from the timetable's trips that call at the stop and end elsewhere (TRAM-B11), of the line asked for (TRAM-B43) when it stops there (TRAM-B44) and of every line otherwise, whatever the live feed holds.

- GIVEN a stop that lines `1` and `2` leave, and no departure of line `1` in the next 60 minutes WHEN the function is called for the stop and line `1` THEN no headsign that only line `2` has is given
- GIVEN a stop that lines `1` and `2` leave, neither in the next 60 minutes, and a line `9` that never stops there WHEN the function is called for the stop and line `9` THEN the directions hold headsigns of lines `1` and `2`
- GIVEN a line whose every trip at a stop ends there WHEN the function is called for them THEN it gives no directions

### TRAM-B48 Trips of today and tomorrow give the directions before others

WHEN the Python function gives the directions of a stop THE function SHALL draw them from those trips of TRAM-B47 that run (TRAM-B8) on the current Europe/Warsaw date or the next and, only when none does, from those that run on any date that the timetable covers.

- GIVEN trips to one headsign that run tomorrow but not today WHEN the directions are given THEN that headsign is among them
- GIVEN a headsign whose trips run only on Saturdays and another whose trips run every day WHEN the directions are given on a Tuesday THEN only the other is given
- GIVEN a line that runs only at weekends WHEN it is asked for on a Tuesday THEN the headsigns of its weekend trips are given

### TRAM-B49 Each direction once, the one of the most trips first

WHEN the Python function gives the directions of a stop THE function SHALL give each headsign once, ordered by how many of the trips they are drawn from (TRAM-B48) have it, the most first, a trip counted once however many dates it runs on, and equal numbers in alphabetical order without regard to letter case or Polish diacritics.

- GIVEN three trips to one headsign and one trip to another WHEN the directions are given THEN the headsign of the three comes first
- GIVEN one trip to `Bronowice` that runs today and tomorrow and two trips to `Kurdwanów` that run only tomorrow WHEN the directions are given THEN `Kurdwanów` comes first
- GIVEN `Łagiewniki` and `Mistrzejowice` with one trip each WHEN the directions are given THEN `Łagiewniki` comes first

### TRAM-B50 The busiest stops have the most calls

WHEN a program asks for the busiest stops THE departure board SHALL give the stop names of the cached timetable, ordered by the number of calls that trips make at the platforms of each name (TRAM-B1), whatever their dates, the most first and equal numbers in alphabetical order without regard to letter case or Polish diacritics.

- GIVEN `Rondo Mogilskie` with 3 calls at one platform and 4 at another, and `Wawel` with 5 at its one platform WHEN the busiest stops are asked for THEN `Rondo Mogilskie` comes first
- GIVEN calls of trips that run only on Sundays and calls that end a trip WHEN the busiest stops are asked for on a Tuesday THEN they count like any other
- GIVEN `Łagiewniki` and `Mistrzejowice` with as many calls each WHEN they are asked for THEN `Łagiewniki` comes first

### TRAM-B51 The function names the stop it answers for

WHEN the Python function returns for a stop THE function SHALL give in its result the stop's name as the timetable writes it, with departures or without.

- GIVEN a stop `Łagiewniki` with no departure in the next 60 minutes WHEN the function is called for `lagiewniki` THEN the result holds `Łagiewniki`
- GIVEN `Rondo Mogilskie` as the only stop name that contains `mogil` WHEN the function is called for `mogil` THEN the result holds `Rondo Mogilskie`

### TRAM-B30 Without any timetable the command fails

WHEN a timetable download fails, or brings a file that cannot be read as a timetable, and none is cached THE `homespeaker trams next` command SHALL say that the timetable is not available and exit with code 1.

- GIVEN an empty data folder and a download that fails WHEN the command runs THEN it says the timetable is not available and exits 1

### TRAM-B37 A held-back download answers as a failed one

WHEN a timetable download is held back as TRAM-B36 says THE departure board SHALL answer as it does after a failed download (TRAM-B26, TRAM-B29, TRAM-B30).

- GIVEN a copy from yesterday and a download that failed 5 minutes ago WHEN departures are asked for THEN yesterday's copy answers and the timetable may be out of date
- GIVEN an empty data folder and a download that failed 5 minutes ago WHEN `homespeaker trams next` runs THEN it says the timetable is not available and exits 1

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
- TRAM-AC36 (TRAM-B30): With no cached timetable and a failed download the command says the timetable is not available and exits 1
- TRAM-AC37 (TRAM-B31): A run on a timetable already used today ends within 500 milliseconds, the wait for the live feed left out
- TRAM-AC38 (TRAM-B32): `README.md` names ZTP Kraków as the source of the data
- TRAM-AC40 (TRAM-B33, TRAM-B38): When the first request for the live feed stalls or brings an empty body, a second one makes the departures live
- TRAM-AC41 (TRAM-B38): A live feed that takes 2 seconds to arrive is used
- TRAM-AC45 (TRAM-B37): In those 10 minutes a query answers from an earlier copy as one that may be out of date, or says the timetable is not available when none is cached
- TRAM-AC47 (TRAM-B33): With a first request for the live feed that stalls, a second is sent 0.4 seconds after it
- TRAM-AC48 (TRAM-B33): With a first request that brings a usable feed within 0.4 seconds, the feed is requested once
- TRAM-AC49 (TRAM-B33): With requests that all stall or fail, the live feed is requested 3 times and no more
- TRAM-AC50 (TRAM-B39): After a request fails with no other unanswered, the next is sent 0.3 seconds later, or 0.4 seconds after the latest request when that is sooner
- TRAM-AC51 (TRAM-B39): A request that fails while an earlier one is unanswered leaves the next one due 0.4 seconds after the latest request
- TRAM-AC56 (TRAM-B43): A line given in another letter case or with spaces around it lists that line's departures, and one that differs from a line number by a leading zero lists none of that line's
- TRAM-AC57 (TRAM-B44): The function says that a line never stops at the stop, with the stop's name from the timetable, for a number no trip has and for a line no trip of which calls there, and not for one that calls there only on other dates, only later than 60 minutes from now or only as a trip's last call
- TRAM-AC58 (TRAM-B45): For a line that never stops at the stop, the function's result holds, separately from that line's own departures, the same departures as a call for the stop with no line
- TRAM-AC59 (TRAM-B46): The function's result holds directions when it holds no departure, for a stop with no line, for a line that stops there while other lines leave and for a line that never stops there when none leaves, and no directions when it holds a departure of any line
- TRAM-AC60 (TRAM-B47): The directions are headsigns of trips that leave the stop, of the line asked for if it stops there and of every line otherwise, and hold none that only trips ending there have
- TRAM-AC61 (TRAM-B47): A live feed that cancels trips or marks the stop's platform as skipped changes no direction
- TRAM-AC62 (TRAM-B48): A headsign of trips that run tomorrow is given, one whose trips run only on other dates, yesterday's included, is not given while a trip of today or tomorrow leaves the stop, and with no such trip the headsigns of other dates are given
- TRAM-AC63 (TRAM-B47, TRAM-B48): A line whose every trip at the stop ends there, and a stop whose trips run on no date that the timetable covers, give no directions
- TRAM-AC64 (TRAM-B49): Each headsign is given once, the one of the most trips first, a trip that runs today and tomorrow counted once, and equally many in alphabetical order with `Ł` read as `l`
- TRAM-AC65 (TRAM-B20, TRAM-B46): With no departure asked for in the next 60 minutes, `homespeaker trams next` prints the one line of TRAM-B20 and no headsign, also for a stop that has directions
- TRAM-AC66 (TRAM-B50): The busiest stops are the timetable's stop names, ordered by the calls at all platforms of each name on every date, a trip's last call included, equal ones in alphabetical order with `Ł` read as `l`
- TRAM-AC67 (TRAM-B51): The function's result holds the stop's name as the timetable writes it, with departures and without, for a whole name, a part of one and a line that never stops there
