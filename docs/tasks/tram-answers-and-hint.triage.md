# Triage: tram-answers-and-hint

## Task

`docs/tasks/tram-answers-and-hint.task.md`: ask for a stalled live feed again sooner, have the agent's tram tool answer for the clearly closest stop, make its message for an unknown stop final, and change the hint of speech-to-text.

The run has built the change, and its specs, decision record and tests are on this branch. It is back at triage because criterion 3 is only partly shown:

- `tests/test_trams_tool.py` (lines 354-372) has no case with a name of a place that is no stop but is like some stop names. Its only "not close enough" case is the made-up string `abcdefgxyz`.
- `Hogwarts` (line 266) has no similar stop, so it gets the message of criterion 4, not names to choose from. It does not show criterion 3.

The behaviour is stated (TTOOL-B1, AGT-B31, TTOOL-AC2) and the code has it (`src/homespeaker/trams/tool.py`, lines 103-115). What is missing is a test of the part of TTOOL-AC2 about a place name. No spec needs a change.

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

- Goal: a spoken tram question is answered sooner, a misheard stop name still gets departures that say which stop they are for, a place without a tram stop is not answered as if it were one, and noise makes speech-to-text put the household's stop in place of another name far less often.
- In scope: the delay before the live feed is requested again; the tool's answer for a clearly closest stop; the tool's message for a name with no similar stop; the form of the speech-to-text hint; their tests and documents. What is left is showing criterion 3 with a name of a place that is no stop.
- Out of scope: any change to what `homespeaker trams next` does with a name; the limits of 3 requests and 3 seconds; how suggestions are picked and how many; other thresholds than 4 letters, 0.8 and 0.1; stops that no tram serves now; the agent's instructions; `src/homespeaker/gateway/` and new packages beside `src/homespeaker/trams/`; `evals/golden.yaml`; calls to the real model during the run.
- Assumptions:
  - A1: "likeness" is the measure of the tram stop search (TRAM-B40), and a "stop" is all platforms of one name. If wrong: the thresholds select other stops than the measured ones and the matching rule is rewritten.
  - A2: only letters count towards the "at least 4 letters" (TTOOL-B1). The run took this default with no answer from the owner. If wrong: a short name with digits or signs gets a choice of stop names where it could have got departures, and TTOOL-B1 and its test change.
  - A3: criterion 3 is shown by the repository's tests, with fake feeds and no real model. If wrong: the operator has to show it on the finished change.
  - A4: a name of a place that is no stop shows criterion 3 only when some stop name is similar to it and none is clearly closest (TTOOL-AC2). A name with no similar stop belongs to criterion 4. If wrong: the existing `Hogwarts` test would already show it.

## Existing documents

- `docs/specs/tram-departures.spec.md`: stop name matching (TRAM-B1 to B4), likeness and similar names (TRAM-B40, B41), requesting the live feed again (TRAM-B33, B38, B39)
- `docs/specs/tram-departures-tool.spec.md`: the agent's tram tool, with the closest stop (TTOOL-B1, B2), the unknown name (TTOOL-B3), stop names to choose from (AGT-B31) and the log line (AGT-B39); TTOOL-AC2 already asks for the place-name case
- `docs/specs/voice-turn.spec.md`: place names as hints (TURN-B16), the hint's form, order and empty case (TURN-B34 to B37)
- `docs/specs/agent-evaluation.spec.md`: an evaluated tool answers as `ask` would (AEV-B4); only the owner changes the golden cases (AEV-B16)
- `docs/adr/speech-to-text-hint-lists-place-names-after-the-question.adr.md`: where the place names stand in the hint and the risk that remains
- `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md`: the model; beside the record above

## Uncertainties

- U3 data: which names of places that are no stop, and which stop names beside them, does the test of criterion 3 use? Detail of the test. TTOOL-AC2 fixes what they must be: like some stop names, none clearly closest. The task names "Głowackiego" as one that is clearly closest to a stop, so it cannot be this example. Route: plan
- U4 limits: does the "between two" case also show a lead above 0 and below 0.1? Its present case is a tie, so no test fails when the required lead is made smaller. Detail of the test. Route: plan

## Gaps

- G1 spec update: when a live feed request that brought nothing is followed by another. `docs/specs/tram-departures.spec.md` states it. Covered by TRAM-B33 and TRAM-AC47
- G2 existing behaviour: the pause between a failed request and the next one. `docs/specs/tram-departures.spec.md` states it. Covered by TRAM-B39 and TRAM-AC50
- G3 existing behaviour: how likeness is measured and from which likeness a name is similar. `docs/specs/tram-departures.spec.md` states it in TRAM-B40 and TRAM-B41. Covered by TRAM-B40 and TRAM-AC52
- G4 spec update: departures of the clearly closest stop, and stop names to choose from when there is none, a place name that is no stop included. `docs/specs/tram-departures-tool.spec.md` states it; only its test is incomplete. Covered by TTOOL-B1 and TTOOL-AC2
- G5 spec update: what the tool says when no stop has the name or a similar one. `docs/specs/tram-departures-tool.spec.md` states it. Covered by TTOOL-B3 and TTOOL-AC6
- G6 spec update: the form of the speech-to-text hint. `docs/specs/voice-turn.spec.md` states it. Covered by TURN-B34 and TURN-AC35
- G7 existing behaviour: the order of the place names in the hint. `docs/specs/voice-turn.spec.md` states it, with the repeated name (TURN-B36) and the empty case (TURN-B37). Covered by TURN-B35 and TURN-AC36
- G8 spec update: where the place names stand in the hint. `docs/specs/voice-turn.spec.md` states it, and its reason is in `docs/adr/speech-to-text-hint-lists-place-names-after-the-question.adr.md`. Covered by TURN-B34 and TURN-AC35
- G9 spec update: a stop selected by its whole name or by a part only one stop name contains, unchanged. Covered by TRAM-B3 and TRAM-AC4
- G10 spec update: what `homespeaker trams next` does with a name that selects no stop, unchanged. Covered by TRAM-B4 and TRAM-AC6
- G11 spec update: the log line about the live feed names no stop, line or question. Covered by AGT-B39 and AGT-AC38

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
