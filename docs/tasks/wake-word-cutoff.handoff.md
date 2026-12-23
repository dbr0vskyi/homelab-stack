# Hand-off: wake-word-cutoff

## Problem

At the model's own cutoff of 0.97 the speaker too often misses "Hey Jarvis". The firmware is to set 0.90 for the same model and its 5 values, the measurements behind the choice are kept in a research note, and the speaker guide says how to tune the value.

## Gaps closed

- G1: `docs/specs/speaker-voice.spec.md` (SPK-B34, SPK-AC37, SPK-AC38), resting on `docs/research/wake-word-cutoff.rsrch.md`
- G2: `docs/specs/speaker-setup.spec.md` (SPS-B24, SPS-AC24)

## Changed documents

- `docs/research/wake-word-cutoff.rsrch.md`: new
- `docs/specs/speaker-voice.spec.md`: SPK-B34, SPK-AC37, SPK-AC38 and one `Outside` row for the wake word model
- `docs/specs/speaker-setup.spec.md`: SPS-B24, SPS-AC24, one `Depends on` row, and the Purpose's list of what the guide says

## Decisions

- The triage note has no owner decision and no uncertainty row that blocks or shapes the change
- Criteria 1 and 2 are cases of one rule, SPK-B34; criterion 4 is SPS-B24; criterion 5 is a case of DEV-B10, which needs no change; criterion 3 is met by the research note, which this step wrote
- No decision record: the task gives the value, and the research note holds the choice and its limits
- The path for the firmware's comment to point to is `docs/research/wake-word-cutoff.rsrch.md`

## Inferred behaviours

- SPK-B34, its part on taking over a follow-up turn (also in SPK-AC38): read in `firmware/speaker.yaml` (lines 408-451), where one model entry feeds one handler for all three reactions; the criteria name only starting a turn and stopping an answer

## Open questions

- None

## Left to the plan

- U1: whether the test asserts that the model entry sets no `sliding_window_size`, or the file states 5. ESPHome 2026.12.2 keeps the manifest's 5 when only the cutoff is set (research note F2)
- U2: whether `CHANGELOG.md` gets an entry
- A speaker flashed before the change runs 0.97 until it is flashed again; this run flashes nothing
- A value later tuned as SPS-B24 describes no longer matches SPK-B34, SPK-AC37 and criterion 1's test: a tuned value that is committed changes them too, and one kept only on a machine fails that test there
- Flashing a tuned value drops a Wi-Fi network given over USB (SPS-B8); the guide's section 4 says so already (line 97)
- The guide gets a direction and no bound or step: whether it also names the value now set, or points to the research note's tables, is open to the plan
- Repeat: ESPHome resets the model after a detection and takes the next one only after values below the cutoff (`micro_wake_word.cpp` and `streaming_model.cpp` of 2026.12.2); no spec states this and the change only moves the level
- The firmware keeps 0.90 as 229 of 255 (research note F3): a test compares the configured value
- Nobody measured false alarms while the speaker plays its own answer or records a follow-up turn (triage A2); the research note lists it as open

## Reach

- `tests/test_speaker_voice.py` (lines 42-43, 86-87, 342-350): loads `firmware/speaker.yaml`, runs its wake word handler and asserts the model list
- `tests/test_speaker_setup.py` (lines 214-248): `guide_says` reads the guide's section 5 only up to "Checks on the board"; every `esphome` command in the guide must use the locked form
- `tests/test_readme.py` (lines 59-84): asserts words in the whole of the guide's section 5
- `scripts/firmware-check.sh` (lines 6-15): `make firmware-check` validates a copy of `firmware/speaker.yaml`

## Reading list

- `docs/tasks/wake-word-cutoff.triage.md` (Acceptance criteria, Intent): what is asked and what is out of scope
- `docs/specs/speaker-voice.spec.md` (SPK-B34, SPK-AC37, SPK-AC38): the cutoff rule the firmware and its test prove
- `docs/specs/speaker-setup.spec.md` (SPS-B24, SPS-AC24): what the guide must say
- `docs/research/wake-word-cutoff.rsrch.md` (F2, F3, conclusions 1 to 4): how ESPHome takes the value, and why 0.90, for the comment
- `firmware/speaker.yaml` (lines 408-412): the model entry that gets the cutoff and the comment
- `docs/speaker-guide.md` (lines 54-72, 103-107, 152-166): the flashing steps, the start of the use section and the board checks, among which other values' tuning advice sits
- `tests/test_speaker_voice.py` (lines 342-350): the wake word's test, where the cutoff and the 5 values are asserted
- `tests/test_speaker_setup.py` (lines 214-248): the guide's test helpers for SPS-AC24
- `CHANGELOG.md` (lines 16-31): where an entry would go (U2)
