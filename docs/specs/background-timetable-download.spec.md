# Background timetable download

## Purpose

The voice gateway downloads the day's tram timetable before anybody asks for departures, when it starts and soon after midnight, so that a tram question finds it ready. A background download is a download of the timetable of `tram-timetable.spec.md` that the gateway starts on its own, without departures being asked for. Dates and clock times here are those of Europe/Warsaw.

## Depends on

- `tram-timetable.spec.md`: the cached timetable, its download, the pause after a failed one and the replacing of a copy
- `voice-gateway.spec.md`: the running gateway, its connection to the speaker and its health
- `follow-up-turn.spec.md`: when the gateway asks the speaker to listen again
- `settings.spec.md`: the data folder that `SPEAKER_DATA_DIR` names (CFG-B2)
- Outside: the system clock

## Does not own

- The download itself, its time limits, the earlier copy that answers after a failed one, the pause and the replacing of a copy in one piece: `tram-timetable.spec.md`
- That departures asked for after a download of the same date request no timetable: `tram-timetable.spec.md`
- What the gateway does with its turns when it is stopped: `voice-gateway.spec.md`
- When the gateway asks the speaker to listen again: `follow-up-turn.spec.md`

## Behaviours

### AHEAD-B1 The gateway fetches the timetable when it starts

WHEN `homespeaker gateway` starts and no timetable downloaded on the current Europe/Warsaw date is cached THE gateway SHALL start a background download of the timetable into the folder that `SPEAKER_DATA_DIR` names (CFG-B2).

- GIVEN an empty data folder and no question asked WHEN the gateway starts THEN the timetable is requested and kept in that folder
- GIVEN a copy from yesterday and a speaker that is switched off WHEN the gateway starts THEN the timetable is requested

### AHEAD-B2 The gateway fetches the new date's timetable after midnight

WHEN the clock of Europe/Warsaw reaches 00:05 of a date while `homespeaker gateway` runs and no timetable downloaded on that date is cached THE gateway SHALL start a background download of the timetable.

- GIVEN a copy from yesterday WHEN the clock reaches 00:05 THEN the timetable is requested
- GIVEN a gateway that runs through a date on which the clocks of Europe/Warsaw change WHEN the clock there next reads 00:05 THEN the timetable is requested then, not an hour earlier or later
- GIVEN a gateway whose speaker is switched off WHEN the clock reaches 00:05 THEN the timetable is requested

### AHEAD-B3 A timetable of today is not fetched in the background

WHEN a timetable downloaded on the current Europe/Warsaw date is cached, whatever program downloaded it, THE gateway SHALL start no background download.

- GIVEN a copy that another program downloaded today WHEN the gateway starts THEN no request for the timetable is made
- GIVEN departures asked for at 00:01 that downloaded the new date's timetable WHEN the clock reaches 00:05 THEN no request is made
- GIVEN a failed background download and then departures asked for that download today's timetable WHEN the time of the next background download comes THEN no request is made

### AHEAD-B4 The first failure of a date is followed after the pause

WHEN a background download is the first to fail on a Europe/Warsaw date since the gateway started THE gateway SHALL start the next one on that date as long after the failure as the pause of TRAM-B36 lasts.

- GIVEN a background download at the start that fails WHEN 10 minutes have passed THEN the timetable is requested, and not before
- GIVEN departures asked for earlier today whose download failed WHEN the gateway's first background download fails THEN its next one follows 10 minutes later, not an hour later
- GIVEN background downloads that failed yesterday WHEN the 00:05 one of today fails THEN the next one follows 10 minutes later

### AHEAD-B5 Further failures of a date are followed an hour later

WHEN a background download fails on a Europe/Warsaw date on which an earlier one has failed since the gateway started THE gateway SHALL start the next one on that date an hour after the failure.

- GIVEN two background downloads of today that failed WHEN an hour has passed since the second THEN the timetable is requested, and not before
- GIVEN hourly background downloads that fail until 23:30 WHEN midnight has passed THEN the next request is the one at 00:05

### AHEAD-B6 A held-back background download waits for the pause

WHEN a background download is due while downloads are held back as TRAM-B36 says THE gateway SHALL start it once the pause is over.

- GIVEN departures asked for 3 minutes ago whose download failed WHEN the gateway starts THEN the timetable is requested 7 minutes later, and not before
- GIVEN departures asked for at 23:58 whose download failed WHEN the clock reaches 00:05 THEN the timetable is requested at 00:08

### AHEAD-B7 No background download starts while somebody is served

WHEN a background download is due while a turn that the speaker started, a `say` turn included, is under way, or less than 10 seconds after the gateway asked the speaker to listen again (FUP-B1) with no turn started and no connection lost since, THE gateway SHALL start it only once neither is the case.

- GIVEN a turn under way at 00:05 that ends with no request to listen WHEN it has ended THEN the timetable is requested, and not before
- GIVEN a download that is due and a speaker that was asked to listen WHEN its follow-up turn starts and ends with no further request to listen THEN the timetable is requested after that turn
- GIVEN a download that is due and a speaker that was asked to listen and starts no turn, as a muted one does WHEN 10 seconds have passed since the request THEN the timetable is requested

### AHEAD-B8 A background download holds nothing up

WHEN a background download is under way THE gateway SHALL not wait for it to end before it connects to the speaker or answers a turn that asks nothing about trams.

- GIVEN a server that sends nothing WHEN the gateway starts THEN it connects to the speaker and reports healthy (GATE-B18) before the download ends
- GIVEN a download under way WHEN a turn that asks the time starts THEN it is answered before the download ends, and the download goes on
- GIVEN a download under way WHEN departures are asked for in a turn THEN they are answered as at any other time (TRAM-B27, TRAM-B42)

### AHEAD-B9 A failure leaves the gateway running

WHEN a background download fails, for whatever reason, THE gateway SHALL stay running, connected to the speaker and healthy (GATE-B18).

- GIVEN a connected gateway WHEN a background download brings a file that cannot be read as a timetable THEN the gateway stays connected and answers the next question
- GIVEN a background download that fails for a reason that the program did not foresee WHEN it has failed THEN the gateway runs on and its health check passes

### AHEAD-B10 A failure is not spoken

WHEN a background download fails THE gateway SHALL speak nothing about it.

- GIVEN a connected speaker and no turn under way WHEN a background download fails THEN the speaker is sent no audio and starts no turn

### AHEAD-B11 A failure is warned about once

WHEN a background download fails THE gateway SHALL write one log line at WARNING that names the kind of its error.

- GIVEN a copy from yesterday and a download that brings a file cut short WHEN it has failed THEN one line at WARNING names the kind of the error
- GIVEN an empty data folder and a server that sends nothing WHEN 30 seconds have passed THEN one line at WARNING names the kind of the error
- GIVEN a background download held back by a failed one WHEN it is due THEN no line at WARNING is written for it

### AHEAD-B12 A ready timetable is logged

WHEN a background download has put a timetable into the data folder THE gateway SHALL write one log line at INFO that says a timetable is ready.

- GIVEN an empty data folder WHEN a background download finishes THEN one line at INFO says that a timetable is ready
- GIVEN a background download that fails WHEN it has failed THEN no line says that a timetable is ready

### AHEAD-B13 A stop does not wait for a background download

WHEN `homespeaker gateway` gets SIGTERM or SIGINT while a background download is under way THE gateway SHALL exit without waiting for it.

- GIVEN a server that sends nothing WHEN the gateway gets SIGTERM during the download THEN it exits with code 0 while the server still sends nothing
- GIVEN a download that has arrived and is still being made into a timetable WHEN the gateway gets SIGINT THEN it exits before that has ended

### AHEAD-B14 A stopped background download leaves no half timetable

WHEN `homespeaker gateway` gets SIGTERM or SIGINT while a background download is under way THE gateway SHALL leave the cached timetable whole, or none where there was none.

- GIVEN a copy from yesterday and a download under way WHEN the gateway is stopped THEN departures asked for later are answered from a whole timetable, yesterday's or the new one
- GIVEN an empty data folder and a download that has not arrived WHEN the gateway is stopped THEN no timetable is cached, and departures asked for later download it (TRAM-B27)

## Acceptance criteria

- AHEAD-AC1 (AHEAD-B1): A gateway that starts with no timetable of the current Warsaw date cached requests it, with no question asked and with the speaker switched off, and keeps it in the `SPEAKER_DATA_DIR` folder
- AHEAD-AC2 (AHEAD-B3): A gateway that starts with a timetable of the current Warsaw date cached makes no request for the timetable
- AHEAD-AC3 (AHEAD-B2): A running gateway requests the new date's timetable at 00:05 of Europe/Warsaw, on an ordinary night and over each of the two dates on which the clocks change
- AHEAD-AC4 (AHEAD-B4): After the first failed background download of a date, the next request is made when the pause of TRAM-B36 is over and not before, also after a failed download for departures asked for earlier that date
- AHEAD-AC5 (AHEAD-B5): From the second failed background download of a date on, each next request is made an hour after the failure and not before
- AHEAD-AC6 (AHEAD-B3): Once another program has downloaded the date's timetable, the gateway makes no further request for it, after a failed download of its own too
- AHEAD-AC7 (AHEAD-B6): A background download that is due while downloads are held back starts when the pause is over and not before
- AHEAD-AC8 (AHEAD-B7): No background download starts during a turn or in the 10 seconds after a request to listen with no turn started since, and one that was due starts once neither is the case
- AHEAD-AC9 (AHEAD-B8): With a download that does not end, the gateway connects to the speaker and answers a turn that asks nothing about trams
- AHEAD-AC10 (AHEAD-B9): After a background download fails, by an error of the download or by one that the program did not foresee, the gateway runs on, stays connected and passes its health check
- AHEAD-AC11 (AHEAD-B10): A failed background download sends the speaker no audio
- AHEAD-AC12 (AHEAD-B11): Each failed background download writes one line at WARNING that names the kind of its error, also with an earlier copy cached
- AHEAD-AC13 (AHEAD-B12): A finished background download writes one line at INFO that says a timetable is ready
- AHEAD-AC14 (AHEAD-B13): SIGTERM or SIGINT during a background download ends the command before the download ends
- AHEAD-AC15 (AHEAD-B14): After a stop during a background download, every read of the cached timetable gets a whole one, or none is cached
