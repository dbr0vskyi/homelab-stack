# Weather forecast tool

## Purpose

The weather forecast tool is what the text agent offers the model for questions about the weather: it takes the time asked for and an optional place name, and gives that time's weather for the home or for that place, or says why it cannot. The time asked for is one of now, the rest of today, tonight, tomorrow and the week. Agent, turn, model call and tool have the meanings of `text-agent.spec.md`, and home, place, rain and hour those of `weather-forecast.spec.md`.

## Depends on

- `text-agent.spec.md`: the agent, its model calls and turns and how a tool is offered
- `weather-forecast.spec.md`: the weather and its feels-like temperatures, the places, what the place search finds, the time limit and when the weather is not available
- `settings.spec.md`: the home's position and the time zone

## Does not own

- How a tool is described, offered, run and traced, and what a failed tool call does to a turn: `text-agent.spec.md`
- What the model is told about questions on the weather and how it words the answer: `text-agent-instructions.spec.md`
- What is sent to the weather services, the time zone, the hour a value belongs to, the time limit and what is kept: `weather-forecast.spec.md`
- The fixed weather of an evaluation: `agent-evaluation.spec.md`

## Behaviours

### WTOOL-B1 The agent can tell the weather

WHEN the agent makes a model call THE agent SHALL offer the model the weather tool, which takes the time asked for and an optional place name (AGT-B9).

- GIVEN `SPEAKER_HOME_POSITION` not set WHEN a turn calls the model THEN the model is offered the weather tool

### WTOOL-B23 The description says what the feels-like values are

WHEN the agent offers the model the weather tool THE agent SHALL say in the tool's description (AGT-B8): `feels_like, or feels_lowest and feels_highest, says how warm it feels, and is given only when that differs from the temperature by 3 degrees or more.`

- GIVEN any question WHEN the turn calls the model THEN the description of the offered tool holds that sentence

### WTOOL-B2 Without a place the weather is the home's

WHEN the weather tool is asked without a place name while `SPEAKER_HOME_POSITION` holds a position (CFG-B11) THE tool SHALL answer with the weather of the home.

- GIVEN a home position WHEN the model asks for tomorrow and names no place THEN the result holds tomorrow's weather at that position

### WTOOL-B3 Without a home position the tool says so

WHEN the weather tool is asked without a place name while `SPEAKER_HOME_POSITION` is not set THE tool SHALL continue the turn with a result that says in words that the position of the home is not set, having sent no request for the weather or for a place.

- GIVEN no home position WHEN the model asks for now and names no place THEN the result says so, no request is sent and the turn ends with an answer

### WTOOL-B4 With a place the weather is that place's

WHEN the weather tool is asked for a place name that the search finds (FCST-B5) THE tool SHALL answer with the weather of the place found, whether or not `SPEAKER_HOME_POSITION` is set.

- GIVEN a home position WHEN the model asks for the weather of `Gdańsk` THEN the result holds the weather of Gdańsk
- GIVEN no home position WHEN the model asks for the weather of `Gdańsk` THEN the result holds the weather of Gdańsk

### WTOOL-B5 The result names the place found

WHEN the weather tool answers for a named place THE tool SHALL put in the result the name of the place found, with its region and its country, as far as the search gives them.

- GIVEN a search that finds `Gdansk` in the region `Pomerania` of the country `Poland` WHEN the tool answers for it THEN the result holds all three
- GIVEN a search that gives a place no region WHEN the tool answers for it THEN the result holds its name and country

### WTOOL-B6 A name that finds no place is said so

WHEN the search finds no place for the name the weather tool is asked for THE tool SHALL continue the turn with a result that says in words that no place of that name was found.

- GIVEN a name that no place has WHEN the model asks the tool for it THEN the result says that no place was found and holds no weather

### WTOOL-B7 Now is the present moment

WHEN the weather tool is asked for now THE tool SHALL give the temperature in degrees Celsius, the wind speed in km/h and the conditions in words of the present moment, and the chance of rain in percent of the running hour.

- GIVEN 14:20 and a chance of rain of 70 percent from 14:00 to 15:00 WHEN the model asks for now THEN the result holds that chance and no weather of a later hour

### WTOOL-B17 An hour belongs to the time in which it starts

WHEN an hour starts before a midnight, 06:00 or 18:00 of `SPEAKER_TIMEZONE` (CFG-B2) and ends after it THE tool SHALL count it as an hour from before that moment, and while it is the running hour also as one of the rest of today.

- GIVEN `SPEAKER_TIMEZONE=Asia/Kolkata`, where hours start at half past, WHEN the model asks for tonight at 12:00 THEN the result holds 18:30 to 06:30, with the hour that starts at 05:30 and without the one that starts at 17:30
- GIVEN `SPEAKER_TIMEZONE=Asia/Kolkata` and 00:10 WHEN the model asks for the rest of today THEN the result starts with the running hour, from 23:30 on the date before

### WTOOL-B8 The rest of today ends at midnight

WHEN the weather tool is asked for the rest of today THE tool SHALL give the weather from the time of the request to the midnight that ends the day.

- GIVEN 14:20 WHEN the model asks for the rest of today THEN the result holds the weather from the running hour to midnight, and none of an earlier hour or of tomorrow

### WTOOL-B9 Tonight runs from 18:00 to 06:00

WHEN the weather tool is asked for tonight THE tool SHALL give the weather up to the first 06:00 after the request, starting at the 18:00 before that 06:00, or at the time of the request when that 18:00 has passed.

- GIVEN 12:00 WHEN the model asks for tonight THEN the result holds 18:00 today to 06:00 tomorrow
- GIVEN 22:00 WHEN the model asks for tonight THEN the result holds now to 06:00 tomorrow
- GIVEN 01:00 WHEN the model asks for tonight THEN the result holds now to 06:00 of the same date

### WTOOL-B10 Tomorrow is the next date

WHEN the weather tool is asked for tomorrow THE tool SHALL give the weather of the date after today, from midnight to midnight.

- GIVEN 23:30 WHEN the model asks for tomorrow THEN the result holds the weather of the date that begins in 30 minutes

### WTOOL-B11 The week is the 7 dates after today

WHEN the weather tool is asked for the week THE tool SHALL give the weather of each of the 7 dates after today, each date on its own and named by its weekday.

- GIVEN a Tuesday WHEN the model asks for the week THEN the result holds Wednesday to the next Tuesday, that Tuesday included and today left out

### WTOOL-B12 The week says which day today is

WHEN the weather tool answers for the week THE tool SHALL say in the result which weekday today is.

- GIVEN a Tuesday WHEN the model asks for the week THEN the result says that today is Tuesday

### WTOOL-B13 Only the time asked for is given

WHEN the weather tool gives weather THE tool SHALL put in the result no weather of an hour or a date outside the time asked for, each hour belonging where WTOOL-B17 counts it.

- GIVEN a turn in which the model asks for tonight WHEN the result is read THEN it holds no weather of an hour that starts before 18:00 or at 06:00 or later

### WTOOL-B14 A stretch of hours is summed up

WHEN the weather tool answers for the rest of today, tonight, tomorrow or the week THE tool SHALL give, for each stretch of hours that the result reports as one, its lowest and highest temperature in degrees Celsius, highest chance of rain in percent, highest wind speed in km/h and, in words, the conditions of its highest weather code.

- GIVEN a stretch with temperatures of 2, 5 and 4 degrees, chances of rain of 10, 80 and 30 percent and the conditions overcast, slight rain and mainly clear WHEN it is reported as one THEN the result holds 2 and 5 degrees, 80 percent and slight rain
- GIVEN a stretch with wind speeds of 8, 22 and 10 km/h WHEN it is reported as one THEN the result holds 22 km/h

### WTOOL-B18 Temperatures are whole degrees

WHEN the weather tool gives a temperature, a feels-like temperature (FCST-B16) included, THE tool SHALL give it rounded to the nearest whole degree Celsius, a half going to the even one.

- GIVEN 4.4 degrees now WHEN the model asks for now THEN the result holds 4
- GIVEN hourly temperatures of 2.5 and 3.5 degrees in one stretch WHEN it is reported THEN its lowest is 2 and its highest 4

### WTOOL-B19 Now says how warm it feels when that differs

WHEN the weather tool answers for now THE tool SHALL give the feels-like temperature of the present moment as `feels_like` exactly when, both rounded (WTOOL-B18), it differs from the temperature by 3 degrees or more.

- GIVEN 24 degrees now that feel like 27 WHEN now is asked for THEN the result holds `feels_like` 27
- GIVEN 4 degrees now that feel like 2 WHEN now is asked for THEN the result holds no `feels_like`
- GIVEN 4.6 degrees now that feel like 2.4 WHEN now is asked for THEN the result holds 5 degrees and `feels_like` 2

### WTOOL-B20 A stretch says how cold it feels at its lowest

WHEN the weather tool sums up a stretch of hours (WTOOL-B14) THE tool SHALL give the lowest feels-like temperature of its hours as `feels_lowest` exactly when, both rounded (WTOOL-B18), it differs from the stretch's lowest temperature by 3 degrees or more.

- GIVEN a stretch whose lowest temperature is 2 and whose lowest feels-like temperature is -1, felt in an hour that is not its coldest, WHEN it is reported THEN it holds `feels_lowest` -1
- GIVEN a stretch whose lowest temperature is 2 and whose lowest feels-like temperature is 0 WHEN it is reported THEN it holds no `feels_lowest`

### WTOOL-B21 A stretch says how warm it feels at its highest

WHEN the weather tool sums up a stretch of hours (WTOOL-B14) THE tool SHALL give the highest feels-like temperature of its hours as `feels_highest` exactly when, both rounded (WTOOL-B18), it differs from the stretch's highest temperature by 3 degrees or more.

- GIVEN a stretch whose highest temperature is 5 and whose highest feels-like temperature is 2 WHEN it is reported THEN it holds `feels_highest` 2
- GIVEN a stretch whose highest temperature is 5 and whose highest feels-like temperature is 3 WHEN it is reported THEN it holds no `feels_highest`

### WTOOL-B22 A missing feels-like temperature drops only feels-like values

WHEN the present moment, or an hour of a stretch, has no feels-like temperature (FCST-B17) THE tool SHALL give the result for now, or that stretch, with each of its other values and no feels-like value.

- GIVEN no feels-like temperature for the present moment WHEN now is asked for THEN the result holds its temperature, wind, conditions and chance of rain, and no `feels_like`
- GIVEN one hour of a stretch without a feels-like temperature, while its other hours feel 5 degrees colder, WHEN it is reported THEN it holds neither `feels_lowest` nor `feels_highest`
- GIVEN two stretches whose hours feel 5 degrees colder, one of them with an hour that has no value, WHEN both are reported THEN the other one holds both feels-like values

### WTOOL-B15 Likely rain is named by its hours

WHEN an hour of the time asked for has a chance of rain of 50 percent or more THE tool SHALL name that hour in the result as one in which rain is likely.

- GIVEN a chance of 50 percent from 14:00 to 15:00 and of 49 percent from 15:00 to 16:00 WHEN the rest of today is asked for THEN the result names 14:00 to 15:00 as likely rain and not 15:00 to 16:00
- GIVEN a chance of 50 percent or more in every hour of tomorrow WHEN tomorrow is asked for THEN the result names 00:00 to 24:00
- GIVEN no hour with a chance of 50 percent or more WHEN the result is read THEN it names no hour of likely rain

### WTOOL-B16 Weather that cannot be had is said so

WHEN the forecast reports that the weather is not available (FCST-B7) THE tool SHALL continue the turn with a result that says in words that the weather is not available.

- GIVEN a forecast API that sends nothing WHEN the model asks the tool THEN within 3 seconds (FCST-B6) the result says that the weather is not available and the turn ends with an answer

## Acceptance criteria

- WTOOL-AC1 (WTOOL-B1): A model call offers the weather tool, which takes the time asked for and an optional place name, also with no home position set
- WTOOL-AC2 (WTOOL-B2, WTOOL-B4): Asked without a place name the tool gives the home's weather, and asked with one that of the place found
- WTOOL-AC3 (WTOOL-B3): With no home position and no place name, the result says that the position of the home is not set, no request is sent and the turn ends with an answer
- WTOOL-AC4 (WTOOL-B4): With no home position, a named place is answered
- WTOOL-AC5 (WTOOL-B5): The result for a named place holds its name with the region and country that the search gives
- WTOOL-AC6 (WTOOL-B6): For a name with no place, the result says that no place was found
- WTOOL-AC7 (WTOOL-B7): The result for now holds temperature, wind speed and conditions of the present moment and the chance of rain of the running hour, and no later hour
- WTOOL-AC8 (WTOOL-B8, WTOOL-B13): The result for the rest of today holds the hours from now to midnight only
- WTOOL-AC9 (WTOOL-B9, WTOOL-B13): Asked at 12:00, at 22:00 and at 01:00, the result for tonight holds only the hours of the night of WTOOL-B9
- WTOOL-AC10 (WTOOL-B10, WTOOL-B13): The result for tomorrow holds the next date only
- WTOOL-AC11 (WTOOL-B11, WTOOL-B13): The result for the week holds the 7 dates after today, each with its weekday, and no weather of today
- WTOOL-AC12 (WTOOL-B12): The result for the week says which weekday today is
- WTOOL-AC13 (WTOOL-B14): For each stretch of hours reported as one, the result holds the lowest and highest temperature, the highest chance of rain, the highest wind speed and the conditions of the highest weather code
- WTOOL-AC14 (WTOOL-B15): An hour with a chance of 50 percent is named as one of likely rain, and one with 49 percent is not
- WTOOL-AC15 (WTOOL-B16): With a weather service that fails or does not answer, the tool call ends within 3 seconds with a result that says that the weather is not available, and the turn ends with an answer
- WTOOL-AC16 (WTOOL-B17, WTOOL-B13): In a zone that is not a whole number of hours off UTC, an hour that runs across midnight, 06:00 or 18:00 is given for the time before that moment and not for the time after it, and the running hour is given for the rest of today also when it started on the date before
- WTOOL-AC17 (WTOOL-B18): Each temperature and feels-like temperature of a result is the nearest whole number of degrees, a half going to the even one
- WTOOL-AC18 (WTOOL-B19): Asked for now, the result holds `feels_like` when the rounded feels-like temperature differs from the rounded temperature by 3 degrees or more, above or below, and none when they differ by 2 or less
- WTOOL-AC19 (WTOOL-B20): A stretch holds `feels_lowest`, the lowest feels-like temperature of its hours, exactly when, both rounded, it differs from the stretch's lowest temperature by 3 degrees or more
- WTOOL-AC20 (WTOOL-B21): A stretch holds `feels_highest`, the highest feels-like temperature of its hours, exactly when, both rounded, it differs from the stretch's highest temperature by 3 degrees or more
- WTOOL-AC21 (WTOOL-B22): With no feels-like temperature for now, or for an hour of a stretch, the result holds no feels-like value for now or for that stretch, and every other value unchanged
- WTOOL-AC22 (WTOOL-B23): The description of the weather tool that a model call offers holds the sentence of WTOOL-B23
