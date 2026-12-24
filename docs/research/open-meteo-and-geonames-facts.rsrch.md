# What do Open-Meteo and GeoNames give, and under which licence?

## Problem statement

The weather forecast and its place search (gap G2 of `weather-tool`) rest on what two outside services return: the hour a value belongs to, how days are bounded across a clock change, what counts as rain, and the licences the repository has to name. The feels-like temperature (gap G6 of `voice-manners`) rests on the same service. Sources were read on 23 December 2026, and the forecast documentation again, for F10, on 24 December 2026.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Open-Meteo forecast API | docs | https://open-meteo.com/en/docs |
| Open-Meteo geocoding API | docs | https://open-meteo.com/en/docs/geocoding-api |
| Open-Meteo terms | docs | https://open-meteo.com/en/terms |
| Open-Meteo licence | docs | https://open-meteo.com/en/licence |
| GeoNames about page | docs | https://www.geonames.org/about.html |
| GeoNames data readme | docs | https://download.geonames.org/export/dump/readme.txt |
| A try against the service, before anything was built | other | `docs/tasks/weather-tool.task.md` |
| A request that asked for the feels-like temperature | other | `docs/tasks/voice-manners.task.md` |

## Key findings

### F1 Rain values are about the hour that ends at their time `confirmed`

`precipitation` and `precipitation_probability` of a time are about the preceding hour, and so is a weather code that stands for precipitation: "a rain code at 14:00 reflects precipitation accumulated from 13:00 to 14:00". The code table gives "Instant for clouds and fog, preceding hour for precipitation". Temperature and wind speed are the values at the moment (docs, and the try).

### F2 The chance of precipitation counts snow `supported`

`precipitation` is "rain, showers, snow", and `precipitation_probability` is the "Probability of precipitation with more than 0.1 mm of the preceding hour" (forecast docs).

### F3 The source's own local times and days ignore a clock change `confirmed`

The UTC offset of the requested zone at the time of the request is used for ISO 8601 times and day borders throughout the answer, and "Daylight saving time (DST) changes within the requested range are ignored". With `timeformat=unixtime` times are seconds since 1970 in UTC (docs, and the try).

### F4 The default answer holds 7 days, today included `supported`

`forecast_days` is 7 by default and at most 16, and the current weather comes with the `current` parameter, from 15-minute model data (forecast docs).

### F5 Wind speed is in km/h by default `supported`

`wind_speed_unit` is `kmh` unless another unit is asked (forecast docs).

### F6 Conditions are a WMO code; a day's code is its most severe `supported`

`weather_code` runs from 0 (clear sky) through fog (45, 48), drizzle, rain, snow and showers to thunderstorms (95 to 99), each with words listed in the docs. The daily `weather_code` is "The most severe weather condition on a given day".

### F7 The place search takes a name, not a misspelling `supported`

"Empty and single-character searches return no results", two characters must match a name exactly, and longer text matches the beginning of names. The name may carry a country or region after a comma. A result holds `name`, `latitude`, `longitude`, `country` and `admin1`, the first administrative level (geocoding docs). The try saw `results` left out when nothing is found.

### F8 Free use has limits, and coordinates are logged `confirmed`

Non-commercial use, "Personal home automation purposes" among it, is under 10,000 calls a day, 5,000 an hour and 600 a minute. Server logs, which "may contain sensitive information such as geographical coordinates", are deleted after 90 days (terms page, and the try).

### F9 Both data sets are CC BY 4.0 `confirmed`

"API data are offered under Attribution 4.0 International (CC BY 4.0)", and Open-Meteo asks for "a link next to any location Open-Meteo data are displayed" (licence page). GeoNames data "is licensed under a Creative Commons Attribution 4.0 License" (about page and data readme).

### F10 The feels-like temperature is `apparent_temperature`, a value of the moment `confirmed`

`apparent_temperature` can be asked for both as a current and as an hourly variable. It is in the temperature unit, degrees Celsius unless another is asked, and its valid time is "Instant", as for the temperature, not the preceding hour. The docs call it the "perceived feels-like temperature combining wind chill factor, relative humidity and solar radiation" (forecast docs). One request for Berlin showed it under both `current` and `hourly` (the try).

## Conclusions

1. An hour's chance of rain, rain amount and precipitation conditions are those stamped at its end (F1).
2. "Chance of rain" from this source is the chance of rain or snow; the conditions in words tell them apart (F2, F6).
3. Days and local times have to be derived from UTC times by the program; the source's daily values are wrong around a clock change (F3).
4. A week of the 7 days after today needs more days than the source gives by default (F4).
5. Taking the most severe code for a span of hours follows the source's own daily convention (F6).
6. The repository names Open-Meteo and GeoNames with CC BY 4.0, and links Open-Meteo (F9).
7. An hour's feels-like temperature is the one stamped at its start, as its temperature is (F1, F10).

## Open questions

- Whether every forecast model gives a chance of rain for all days ahead is not stated in the pages read.
- Whether `apparent_temperature` can be null or left out is not stated in the pages read.
