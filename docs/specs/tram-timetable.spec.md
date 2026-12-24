# Tram timetable

## Purpose

The tram timetable is the copy of ZTP Kraków's public tram timetable that the departure board answers from. It is downloaded once a day, an earlier copy answers when a download fails, a failed download pauses further ones, and a copy is replaced in one piece.

## Depends on

- `settings.spec.md`: the data folder that `SPEAKER_DATA_DIR` names (CFG-B2)
- `tram-departures.spec.md`: the busiest stops
- Outside: ZTP Kraków's tram timetable, `https://gtfs.ztp.krakow.pl/GTFS_KRK_T.zip`, in the GTFS Schedule format
- Outside: the system clock

## Does not own

- The `SPEAKER_DATA_DIR` setting, how it is read and its default: `settings.spec.md`
- Which departures the timetable gives, and what the command and the Python function answer when a download is held back or no timetable is available: `tram-departures.spec.md`

## Behaviours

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

### TRAM-B42 A replaced timetable is never read half written

WHEN one run of `homespeaker` replaces the cached timetable while another reads it or downloads it into the same `SPEAKER_DATA_DIR` folder (CFG-B2) THE departure board SHALL give each read a complete timetable, the earlier one or the new one.

- GIVEN a copy from yesterday and two runs that ask for departures at the same moment WHEN both download THEN both answer from a complete timetable
- GIVEN a query that reads yesterday's copy WHEN another run finishes its download THEN the query reads a complete timetable

### TRAM-B52 The busiest stops come from the cached copy

WHEN the busiest stops of `tram-departures.spec.md` (TRAM-B50) are asked for THE departure board SHALL take them from the cached timetable, however old, without requesting the timetable.

- GIVEN a copy downloaded a week ago WHEN they are asked for THEN they are given from it and no request for the timetable is made
- GIVEN no cached timetable WHEN they are asked for THEN no stop is given and no request for the timetable is made

### TRAM-B53 A download that was killed is cleared away

WHEN the timetable is downloaded into a `SPEAKER_DATA_DIR` folder (CFG-B2) that holds the unfinished files of a download which began more than an hour ago THE departure board SHALL delete those files.

- GIVEN a run of `homespeaker` that was killed during its download yesterday WHEN the timetable is downloaded today THEN only today's timetable is left of the two downloads
- GIVEN another run whose download began a minute ago WHEN the timetable is downloaded THEN the files of that other download stay

## Acceptance criteria

- TRAM-AC33 (TRAM-B27): A query with no download from today, and no failed download in the last 10 minutes, requests the timetable and keeps it in the `SPEAKER_DATA_DIR` folder
- TRAM-AC34 (TRAM-B28): A second query on the same Warsaw date makes no request for the timetable
- TRAM-AC35 (TRAM-B29): When the download fails or brings a file that is not a readable timetable, the cached one answers as one that may be out of date
- TRAM-AC42 (TRAM-B34): A download that has not arrived in full 30 seconds after its request is given up as failed, with a cached copy and without one
- TRAM-AC43 (TRAM-B35): With a copy cached, a download that sends nothing for 5 seconds is given up as failed, and one that sends a part every 4 seconds goes on
- TRAM-AC44 (TRAM-B36): For 10 minutes after a failed download no run of `homespeaker` requests the timetable, and the first query after them does
- TRAM-AC55 (TRAM-B42): While two runs download the timetable into one data folder, every read of it sees a complete timetable
- TRAM-AC68 (TRAM-B52): Asking for the busiest stops makes no request for the timetable, and they come from the cached copy of an earlier day; with none cached, none are given
- TRAM-AC69 (TRAM-B53): A download deletes what a killed download of more than an hour ago left in the data folder, and nothing of one that began less than an hour ago or of another program's files
