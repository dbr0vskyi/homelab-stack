# Quicker tram answers, also for a misheard stop

Three things were seen when questions were asked of the speaker: some tram answers wait over a second for the live feed, some turns call the model three times instead of twice, and "Bronowice" is never found. This task removes the first two waits and makes the third answer clear. It also changes the hint that speech-to-text gets, because an unclear stop name can turn into the first name of that hint.

## What was measured before the task

**The live feed.** 23 fetches of one evening on the Raspberry Pi were all used: the median took 0.14 seconds and 19 took under 0.6 seconds. Three took 1.14 to 1.21 seconds, which fits a first request that stalled and a second one, sent after the 1 second of TRAM-B33, that was answered at once. One took 0.87 seconds. So about 1 in 8 stalled. 75 single requests from another machine, 12 seconds apart, all brought a whole feed: half of them within 0.12 seconds, three after more than 0.4 seconds and the slowest after 0.53 seconds. Asking again after 0.4 seconds therefore costs about 4 extra requests in 100 when nothing stalls, and saves about 0.6 seconds each time that one does. The limits of 3 requests and 3 seconds in all stay as they are.

**The third model call.** It comes from stop names. Speech-to-text writes "Vavel" or "Teeter Bagatula", the tool answers with a list of names, and the model asks the tool again with the right one. With the real model, 26 of 30 turns with such a name took a third call, and none of 60 turns with an exact name did.

The likeness that `stops.py` measures already tells which names are clear. Of 40 misheard spellings of 14 stops, 32 have the right stop at a likeness of at least 0.8 and at least 0.1 ahead of the next stop, and none has a wrong one there. Of 26 names of places that no stop name of today's timetable contains, two get there: "Głowackiego" reaches "Teatr Słowackiego" and "Uniwersytet Pedagogiczny" reaches "Uniwersytet Ekonomiczny". Both are stops that no tram serves at present. So the answer must say which stop it is for.

The same rule on all 166 stop names of the timetable, each spelled wrongly at random 30 times: with 1 wrong letter it found the right stop in 96 of 100 tries and asked in nearly all the others, with 3 wrong letters it found the right one in 63 and asked in 37. It gave a wrong stop in 1 or 2 of 1,000, nearly always for names of two letters ("PH", "PT") or for what was left of a short name. So a name of fewer than 4 letters is never matched this way. Real names that are much alike, such as "Łagiewniki ZUS" and "Łagiewniki SKA", "Brama nr 4" and "Brama nr 5" or "Rondo Mogilskie" and "Rondo Młyńskie", are within 0.1 of each other for many spellings, and then the tool asks.

A try with the real model, 10 runs of each question: the tool gave the departures of the clearly closest stop at once, with the name asked for, the name of the stop used, and this note: "No stop has the name asked for. These are the departures of the stop with the closest name. Name that stop in the answer. If it is clearly another place, say instead that no tram stop has the name asked for." No turn took a third call. The median time for "Vavel" fell from 3.2 to 2.5 seconds and for "Teeter Bagatula" from 3.1 to 2.1. The answers that were read named the stop used, and for the two places without a stop they said that there is no such stop or that another one is the closest.

**"Bronowice".** Speech-to-text writes it correctly: 59 of 60 recordings in 6 voices. The stop search is right too: the timetable of December 2026 has no stop of that name and no line that goes there, and no similar name. But the tool's message lets the model guess: in 3 of 10 turns it asked the tool again for "Bronowice Małe", and it asked the user to check the name. In the try the message was: "No tram stop in the current timetable has this name or a similar one. The timetable holds only stops that trams serve now, so do not try another name." No turn took a third call.

**The hint of speech-to-text.** The hint is "When is the next tram from A? Tram 8 leaves B, C.", where A is the first name of `SPEAKER_PLACE_NAMES`, usually the stop of the household. In strong noise an unclear name can become A, and the answer then sounds believable and is wrong. Nine hints were compared on synthetic speech of 6 voices in three levels of noise (20, 6 and 2 dB below the speech), with two different names as A. In three rounds that shared some questions, 216 recordings named A and 900 did not:

| Hint | A heard right | A heard instead of another name | Other questions right |
| --- | --- | --- | --- |
| "When is the next tram from A? Tram 8 leaves B, C." (today) | 197 of 216 | 21 | 700 of 900 |
| "When is the next tram? Tram 8 leaves A, B, C." | 208 of 216 | 2 | 680 of 900 |

The second hint makes the believable mistake rare, for about 2 more misses in 100 other questions; a missed name leads to a question back or to the closest stop. None of the seven other hints was better: with A last in the list, over half of the recordings that named A were misheard, and with a public name in the example question a hinted name was heard instead of another one 18 times in one round. The decision and its remaining risk, that A is still heard in place of another name now and then, belong in a decision record: it is easy to change back, and it was measured on synthetic voices only.

## What to build

The two texts for the tool above are the starting point for the tool's results. The run itself cannot call the real model: the operator measures the finished change, so the documents quote the numbers above and say that they come from a try before the change was built.

The command `homespeaker trams next` keeps its behaviour for a name that selects no stop: it prints the closest names and lists no departures, because a person at a keyboard can type the name again. Only the agent's tool answers for the closest stop.

A name that several stop names contain, such as "Teatr", stays a question back to the user, also when one of them is the closest.

Other work changes `src/homespeaker/gateway/` and adds packages beside `src/homespeaker/trams/` at the same time, so the change stays within the tram departures, the agent's tool, the hint in `src/homespeaker/voice/speech_to_text.py`, their tests and their documents. `evals/golden.yaml` is the owner's and stays exactly as it is.

Tests never touch the network, a sound device or a real model.

## Acceptance criteria

1. When a request for the live feed has brought no usable feed after 0.4 seconds, the feed is requested again, up to 3 requests in all, and the first usable answer within 3 seconds is used, also when it is that of an earlier request. A failed request is followed by the next one as today.
2. When the model asks the tool for a name of at least 4 letters that no stop name contains, and one stop is clearly the closest to it (a likeness of at least 0.8, and at least 0.1 more than any other stop's), the tool's result holds that stop's departures, as for its exact name and for the line asked for. It also holds the name asked for, the name of the stop used, and the instruction to name that stop in the answer, or to say that no tram stop has the name asked for when it is clearly another place.
3. When no stop is clearly the closest, or several stop names contain the name asked for, the tool gives the stop names to choose from as today, and no departures. This is shown with misspellings that lie between two real stop names, with names of places that are no stop, and with a name of fewer than 4 letters.
4. When no stop has the name or a similar one, the tool's result says that no tram stop in the current timetable has it, that the timetable holds only stops that trams serve now, and that no other name should be tried.
5. A stop asked for by its whole name, or by a part that only one stop name contains, gives the same result as today.
6. `homespeaker trams next` prints the same as today for every name.
7. The line in the log that says whether the live feed was used still names no stop, line or question, also when the closest stop was used.
8. The hint that speech-to-text gets is "When is the next tram? Tram 8 leaves A, B, C." with every place name in its order, those of `SPEAKER_PLACE_NAMES` first. With one name the list holds that name, and without names there is no hint, as today.
9. `evals/golden.yaml` is unchanged.
