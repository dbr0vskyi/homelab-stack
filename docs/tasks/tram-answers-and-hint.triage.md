# Triage: tram-answers-and-hint

## Task

`docs/tasks/tram-answers-and-hint.task.md`: ask for a stalled live feed again sooner, have the agent's tram tool answer for the clearly closest stop, make its message for an unknown stop final, and change the hint of speech-to-text.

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

## Intent

- Goal: a spoken tram question is answered sooner, a misheard stop name still gets departures that say which stop they are for, a place without a tram stop gets a clear "no such stop", and noise makes speech-to-text put the household's stop in place of another name far less often.
- In scope: the delay before the live feed is requested again; the tool's answer for a clearly closest stop; the tool's message for a name with no similar stop; the form of the speech-to-text hint; their tests and documents, among them a decision record for the hint. The documents quote the task's measurements and say that they come from a try made before the change was built.
- Out of scope: any change to what `homespeaker trams next` does with a name; the limits of 3 requests and 3 seconds; how suggestions are picked and how many; choosing among several stop names that contain the text; stops that no tram serves now (such as Bronowice); the agent's instructions; `src/homespeaker/gateway/` and new packages beside `src/homespeaker/trams/`; `evals/golden.yaml`; calls to the real model during the run.
- Assumptions:
  - A1: "likeness" is the measure the tram stop search uses today to find similar names (`src/homespeaker/trams/stops.py`), unchanged, and a "stop" is all platforms of one name. If wrong: the thresholds 0.8 and 0.1 select other stops than the measured ones and the matching rule is rewritten.
  - A2: the 0.4 seconds count from the start of the latest request, as the present 1 second does. If wrong: the timing behaviour of the live feed is rewritten.
  - A3: a name given twice still appears once in the hint, at its first place. If wrong: the hint behaviour and its test change.
  - A4: the two texts of the task may be reworded as long as they say what criteria 2 and 4 name. If wrong: the spec has to fix the exact wording.

## Existing documents

- `docs/specs/tram-departures.spec.md`: stop name matching (TRAM-B1 to B4), the function's unknown-stop error (TRAM-B25), the 3 second limit (TRAM-B18), requesting the live feed again after 1 second (TRAM-B33, TRAM-AC40, TRAM-AC41); "similar" is not defined
- `docs/specs/text-agent.spec.md`: the tram tool (AGT-B28 to B33), its unknown-name answer (AGT-B31, AGT-AC30), its log line (AGT-B39, AGT-AC38)
- `docs/specs/voice-turn.spec.md`: place names are hints (TURN-B16, TURN-AC16); says nothing of the hint's form or the order of names
- `docs/specs/settings.spec.md`: `SPEAKER_PLACE_NAMES`
- `docs/specs/agent-evaluation.spec.md`: an evaluated tool answers as `ask` would, from fixed data (AEV-B4); only the owner changes the golden cases (AEV-B16)
- `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md`: chose the model, with "example questions" as the hint; does not say where the first name stands
- `docs/adr/whisper-runs-as-a-program-of-its-own.adr.md`: how the settings and names reach Whisper

## Uncertainties

- U1 limits: what counts towards the "at least 4 letters" of a name: letters only, or every character such as digits, spaces and signs? Shapes which short names the tool may answer for by the closest stop. Route: owner
- U2 names: under which fields does the tool's result carry the name asked for, the stop used and the instruction, beside the message that no tram leaves? Detail of the result, which only the model reads. Route: plan

## Gaps

- G1 spec update: when a live feed request that brought nothing is followed by another (0.4 seconds in place of 1). Owner `docs/specs/tram-departures.spec.md` (TRAM-B33, TRAM-AC40). Read the spec and `src/homespeaker/trams/web.py`. Findable
- G2 existing behaviour: the short pause between a failed request and the next one when no other request is waiting (`src/homespeaker/trams/web.py`, `fetch_usable`). Owner `docs/specs/tram-departures.spec.md`. Searched `docs/specs/` for "pause", "0.3": only the pause of timetable downloads (TRAM-B36). Findable
- G3 existing behaviour: how the likeness of a stop name to an asked name is measured and from which likeness a name is similar (`src/homespeaker/trams/stops.py`: the threshold, `w` read as `v`, comparison without spaces and with parts of a name). Owner `docs/specs/tram-departures.spec.md`, where TRAM-B4 says "similar" without saying more. Searched `docs/specs/` for "likeness", "similar", "closest": no definition. Findable
- G4 spec update: answering with the departures of the clearly closest stop, with the name asked for, the stop used and the instruction, and keeping the choice of names when no stop is clearly closest, several names contain the text or the name is too short. Owner `docs/specs/text-agent.spec.md`: AGT-B31 and AGT-AC30 give only stop names for every name that selects no stop. Searched `docs/specs/` for "closest": only the order of suggested names. Findable
- G5 spec update: what the tool says when no stop has the name or a similar one (only trams' current stops are held, try no other name). Owner `docs/specs/text-agent.spec.md`: AGT-B31 states only that no stop has it. Findable
- G6 spec update: the form of the speech-to-text hint. Owner `docs/specs/voice-turn.spec.md`: TURN-B16 says only that each name is a hint. Searched `docs/specs/` for "hint", "When is the next tram": no form stated. Findable
- G7 existing behaviour: the order of the place names in the hint (those of `SPEAKER_PLACE_NAMES` first, a repeated name once) and no hint without names (`src/homespeaker/voice/speech_to_text.py`). Owner `docs/specs/voice-turn.spec.md`. Searched `docs/specs/` for "first", "order" beside "hint": nothing. Findable
- G8 decision needed: a decision record for where the place names stand in the hint and the risk that remains. The task gives the choice and its measurements. Searched `docs/adr/` for "hint": only the model record, which names "example questions" and no position. Findable
- G9 spec update: a stop selected by its whole name or by a part only one stop name contains, unchanged. Covered by TRAM-B3 and TRAM-AC4
- G10 spec update: what `homespeaker trams next` does with a name that selects no stop, unchanged. Covered by TRAM-B4 and TRAM-AC6
- G11 spec update: the log line about the live feed names no stop, line or question. Covered by AGT-B39 and AGT-AC38

## Owner decisions

- U1: A name must have at least 4 letters to be answered by the closest stop. What is counted?
  - Options: a) letters only, so digits, spaces and signs do not count; b) every character except spaces
  - Default: a
  - If wrong: a short name with digits or signs gets a choice of stop names where it could have got departures, and the rule and its test change

## Route

- Deliver: code
- Route: discovery
