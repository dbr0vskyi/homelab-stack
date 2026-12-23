# Weather forecast

## Purpose

The weather forecast gets the weather of the home or of a named place from Open-Meteo, hour by hour, and finds a named place through Open-Meteo's place search, whose names come from GeoNames. The home is the position that `SPEAKER_HOME_POSITION` holds, and a place is the home or what the search finds for a name. A question is about the same place as an earlier one when both are about the home, or both give the same name, letter case aside. Rain is any precipitation that Open-Meteo counts, snow and showers included. An hour runs from one full hour of UTC to the next.

## Depends on

- `settings.spec.md`: the home's position and the time zone
- Outside: Open-Meteo's forecast API, `https://api.open-meteo.com/v1/forecast`
- Outside: Open-Meteo's place search, `https://geocoding-api.open-meteo.com/v1/search`
- Outside: the system clock

## Does not own

- The `SPEAKER_HOME_POSITION` setting, what counts as a position and how its value is hidden: `settings.spec.md`
- What the weather tool takes and gives back, and the words it uses when it cannot answer: `weather-forecast-tool.spec.md`
- That the gateway service gets the home's position as a secret file: `voice-gateway.spec.md`
- The fixed weather of an evaluation: `agent-evaluation.spec.md`

## Behaviours

### FCST-B1 A position is sent unrounded

WHEN the forecast asks Open-Meteo for the weather of a place THE forecast SHALL send, without rounding, the latitude and longitude that `SPEAKER_HOME_POSITION` holds, for the home, or that the place search gave, for a named place.

- GIVEN `SPEAKER_HOME_POSITION=52.5163,13.3777` WHEN the weather of the home is asked for THEN the request holds `52.5163` and `13.3777`
- GIVEN `SPEAKER_HOME_POSITION=+52.516300,13.3777` WHEN the weather of the home is asked for THEN the request holds the number 52.5163, with or without the `+` and the last two zeros
- GIVEN a named place that the search finds at `52.52437,13.41053` WHEN its weather is asked for THEN the request holds `52.52437` and `13.41053`

### FCST-B2 Nothing written says where the home is

WHEN `homespeaker` logs, reports an error, traces, answers a tool call, asks a model, journals a question or writes a file THE program SHALL put in it neither a coordinate that it takes from `SPEAKER_HOME_POSITION` nor a coordinate or elevation that a service returns for the home, exact or rounded to any number of decimals.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` and a forecast API that refuses the request with a reason that repeats the position WHEN the weather of the home is asked for THEN no log line, error, tool result, model request, trace, journal entry or file holds the position, exact or rounded
- GIVEN a forecast API that cannot be reached, and an error that names the address of the request, WHEN the weather of the home is asked for THEN none of these holds that address or the position
- GIVEN a forecast API whose answer names the coordinates and the elevation of the point it used WHEN the weather of the home is asked for THEN the weather is given and none of these holds any of those numbers

### FCST-B3 Times and dates are those of the set time zone

WHEN the forecast gives an hour or a date THE forecast SHALL give it as the clock of the `SPEAKER_TIMEZONE` zone (CFG-B2) shows it at that moment, for a place in any zone and on both sides of a clock change.

- GIVEN `SPEAKER_TIMEZONE=Europe/Warsaw` and a week in which the clocks go back WHEN the week is given THEN the weather of 12:00 UTC stands at 14:00 on a date before the change and at 13:00 on a date after it
- GIVEN the same week WHEN the date of the change is given THEN it holds the weather of all its 25 hours
- GIVEN a named place in another time zone WHEN its weather is given THEN its hours and dates are those of `SPEAKER_TIMEZONE`

### FCST-B4 Rain counts for the hour in which it falls

WHEN Open-Meteo gives, as an hourly value with a time, a chance of rain, an amount of rain or a condition other than clear sky, cloud or fog THE forecast SHALL count it for the hour that ends at that time.

- GIVEN a chance of rain of 90 percent and the condition moderate rain given with 15:00, and a dry sky with 14:00 and 16:00, WHEN the weather is given THEN that rain is reported from 14:00 to 15:00
- GIVEN a temperature, a feels-like temperature and a wind speed given with 15:00 WHEN the weather is given THEN they are those of 15:00

### FCST-B16 The feels-like temperature is asked for

WHEN the forecast asks Open-Meteo for the weather of a place THE forecast SHALL ask for the feels-like temperature, which Open-Meteo calls `apparent_temperature`, of the present moment and of each hour.

- GIVEN a question about a place whose weather is not kept (FCST-B8) WHEN the forecast API is asked THEN the request names `apparent_temperature` among the current values and among the hourly ones

### FCST-B17 A missing feels-like temperature costs no weather

WHEN Open-Meteo leaves a feels-like temperature (FCST-B16) out, or sends null for it, for the present moment or for an hour THE forecast SHALL give the weather without that feels-like temperature and with all of its other values.

- GIVEN null as the feels-like temperature of one hour WHEN the weather is given THEN that hour has none and the other hours keep theirs
- GIVEN an answer with no feels-like temperatures at all WHEN the weather is asked for THEN it is given without them
- GIVEN a feels-like temperature that is a text and not a number WHEN the weather is asked for THEN it is not available (FCST-B7)
- GIVEN a list of feels-like temperatures that is shorter or longer than the list of hours WHEN the weather is asked for THEN it is not available (FCST-B7)

### FCST-B5 The first place found is taken

WHEN the place search finds several places for a name THE forecast SHALL take the first of them.

- GIVEN a search that finds two places named `Paris`, the capital of France first, WHEN the weather of `Paris` is asked for THEN it is the weather of the capital

### FCST-B6 A question ends within 3 seconds

WHEN the forecast is asked for the weather of a place THE forecast SHALL end within 3 seconds, the search for the place included, with the weather, with no place found or with the weather not available.

- GIVEN a place search that answers after 2 seconds and a forecast API that sends nothing WHEN 3 seconds have passed since the question THEN the weather is not available
- GIVEN a place search and a forecast API that together answer in 2 seconds WHEN the weather of a named place is asked for THEN it is given

### FCST-B7 A service that fails leaves the weather not available

WHEN the place search or the forecast API does not answer in time (FCST-B6), answers with an error or sends what cannot be read THE forecast SHALL report that the weather is not available.

- GIVEN a place search that answers with an error WHEN a named place is asked for THEN the weather is not available, and it is not said that no place was found
- GIVEN a forecast API that answers with a body that is no forecast WHEN the home's weather is asked for THEN the weather is not available

### FCST-B8 A usable answer is kept for 10 minutes

WHEN the weather of a place is asked for less than 10 minutes after the forecast got that place's weather, or learnt that no place has the name, THE forecast SHALL answer from that and send no request.

- GIVEN a named place asked for 9 minutes ago WHEN it is asked for again, written in other capitals, THEN no request is made, to the search or to the forecast API
- GIVEN the home's weather received 10 minutes ago WHEN it is asked for THEN it is requested
- GIVEN a name for which no place was found a minute ago WHEN it is asked for THEN no request is made and no place is found

### FCST-B9 A failure is not kept

WHEN a request about a place has failed (FCST-B7) THE forecast SHALL send that request at the next question about the same place, however soon it comes.

- GIVEN a forecast API that failed a minute ago and answers now WHEN the same place is asked for THEN its weather is requested and given

### FCST-B10 What is kept stays in memory

WHEN the forecast keeps an answer THE forecast SHALL keep it in the memory of the running program only and write it to no file.

- GIVEN a weather question answered by `homespeaker ask` WHEN a second run of `homespeaker ask` asks about the same place a minute later THEN the weather is requested
- GIVEN a gateway that has answered a weather question WHEN the data folder is read THEN no file in it holds the answer

### FCST-B11 The README names the sources

WHEN the repository's `README.md` is read THE repository SHALL name Open-Meteo in it, with a link, as the source of the weather and GeoNames as the source of the place names, each with its licence, CC BY 4.0.

- GIVEN `README.md` WHEN it is read THEN it names and links Open-Meteo and names GeoNames, each with CC BY 4.0

### FCST-B12 The example environment file leaves the position empty

WHEN `.env.example` is read THE repository SHALL hold in it a line for `SPEAKER_HOME_POSITION` with an empty value.

- GIVEN `.env.example` WHEN it is read THEN it has a line `SPEAKER_HOME_POSITION=` with nothing after the `=`

### FCST-B13 The setup guide and the README cover the home's position

WHEN `docs/setup-guide.md` and `README.md` are read THE repository SHALL say in each what `SPEAKER_HOME_POSITION` is for.

- GIVEN the setup guide WHEN its settings are read THEN it says that this is the position whose weather is given when no place is named, written as latitude and longitude with a comma between them

### FCST-B14 A sent number has no exponent

WHEN the forecast sends a latitude or a longitude to Open-Meteo THE forecast SHALL write it in plain decimal notation, without an exponent.

- GIVEN a named place that the search finds at a longitude of 0.00001 WHEN its weather is asked for THEN the request holds `0.00001` and not `1e-05`

### FCST-B15 The setup guide says what Open-Meteo gets

WHEN `docs/setup-guide.md` is read THE repository SHALL say in it that Open-Meteo gets the home's exact position with each request for the weather at home and may keep coordinates in its server logs for up to 90 days.

- GIVEN the setup guide WHEN its part on the home's position is read THEN it says that the position goes to Open-Meteo unrounded, and that Open-Meteo's server logs may hold coordinates and are deleted after 90 days

## Acceptance criteria

- FCST-AC1 (FCST-B1): A request for the weather at home holds the latitude and longitude of `SPEAKER_HOME_POSITION` without rounding, and a request for a named place holds the coordinates that the place search gave
- FCST-AC2 (FCST-B2): After a refused request, an unreachable service and an unreadable answer, at DEBUG level, no log line, error text, tool result, model request, trace, journal entry or file that the program writes holds the home's position, exact or rounded, or a coordinate or elevation that the service returned for it
- FCST-AC3 (FCST-B2): After a successful answer, at DEBUG level, no log line, error text, tool result, model request, trace, journal entry or file that the program writes holds the home's position, exact or rounded, or a coordinate or elevation that a service returned for it
- FCST-AC4 (FCST-B3): Hours and dates are those of `SPEAKER_TIMEZONE`, also in a week in which the clocks change and for a place in another zone
- FCST-AC5 (FCST-B4): A chance of rain, an amount and a condition of rain given with a time are reported for the hour that ends at that time
- FCST-AC6 (FCST-B5): For a name that the search matches with several places, the first is taken
- FCST-AC7 (FCST-B6): A question whose search or forecast does not answer ends within 3 seconds in all
- FCST-AC8 (FCST-B7): A search or forecast that does not answer, answers with an error or sends something unreadable gives the weather as not available, not as no place found
- FCST-AC9 (FCST-B8): A second question about the same place within 10 minutes makes no request, and one after 10 minutes does
- FCST-AC10 (FCST-B9): After a failed request, the next question about the same place makes a request
- FCST-AC11 (FCST-B10): A new run of `homespeaker` requests the weather again, and no file holds an answer
- FCST-AC12 (FCST-B11): `README.md` names Open-Meteo, with a link, and GeoNames as sources, each with CC BY 4.0
- FCST-AC13 (FCST-B12): `.env.example` holds `SPEAKER_HOME_POSITION` with an empty value
- FCST-AC14 (FCST-B13): The setup guide and the README each say what `SPEAKER_HOME_POSITION` is for
- FCST-AC15 (FCST-B14): A latitude or longitude nearer to 0 than 0.0001 is sent in plain decimal notation, without an exponent
- FCST-AC16 (FCST-B15): `docs/setup-guide.md` says that Open-Meteo gets the home's exact position with each request for the weather at home and may keep coordinates in its server logs for up to 90 days
- FCST-AC17 (FCST-B16): A forecast request names `apparent_temperature` among the current values and among the hourly values it asks for
- FCST-AC18 (FCST-B17): With a feels-like temperature left out or sent as null, for the present moment or for an hour, the weather is given without that value and with all of its other values
