# Code report: talking-on

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_gateway_follow_up.py::test_after_a_whole_answer_the_device_is_asked_to_listen_before_the_turn_ends` |
| AC 2 | done | `tests/test_speaker_voice.py::test_a_follow_up_turn_starts_after_the_answer_and_the_pause` |
| AC 3 | done | `tests/test_gateway_follow_up.py::test_a_follow_up_turn_without_words_ends_without_a_sound` |
| AC 4 | done | `tests/test_gateway_follow_up.py::test_follow_up_turns_in_a_row_are_limited_and_the_wake_word_starts_anew` |
| AC 5 | done | `tests/test_gateway_follow_up.py::test_words_of_ending_end_the_conversation_without_a_sound` |
| AC 6 | done | `tests/test_gateway_follow_up.py::test_a_follow_up_turn_not_meant_for_the_speaker_leaves_no_line_that_quotes_it` |
| AC 7 | done | `tests/test_gateway_follow_up.py::test_an_early_failure_is_silent_in_a_follow_up_turn_only` |
| AC 8 | done | `tests/test_speaker_voice.py::test_the_wake_word_takes_over_a_follow_up_turn` |
| AC 9 | done | `tests/test_speaker_voice.py::test_mute_undone_before_listen_is_called_is_not_forgotten` |
| AC 10 | done | `tests/test_speaker_voice.py::test_the_ring_follows_a_follow_up_turn` |
| AC 11 | done | `tests/test_speaker_voice.py::test_only_the_wake_word_speak_and_a_follow_up_start_a_turn` |
| AC 12 | done | `tests/test_settings.py::test_a_follow_up_setting_outside_its_range_is_named` |
| AC 13 | done | `tests/test_gateway_follow_up.py::test_only_a_follow_up_turn_tells_the_model_that_no_wake_word_was_said` |
| AC 14 | done | `tests/test_speaker_setup.py::test_the_guide_explains_talking_on_and_how_it_ends` |

## The blocking finding that sent the step back

The finding: a mute press undone before the gateway calls `listen` did not end the listening (criterion 9, `firmware/speaker.yaml`). The tree holds the fix from an earlier visit, and the visits since changed no source or test file.

- The mute switch turning on sets the global `mute_pressed`, the next wake word clears it, and `listen` is refused while it is set, in turns of the wake word and follow-up turns alike.
- SPK-B30 and SPK-AC32 cover a press from the start of the turn in which `listen` is called, and plan rows 4.8 and 4.9 name `mute_pressed`.
- `tests/test_speaker_voice.py::test_mute_undone_before_listen_is_called_is_not_forgotten` has the four cases (wake-word or follow-up turn, press while recording or while answering). The visit that made the fix saw all four fail before the firmware change.
- This visit ran `uv run pytest tests/test_speaker_voice.py -k "mute or dropped or interruption_drops or another_turn_in_the_pause"`: 34 passed, 86 deselected.

## Verification

The phases ran only their own test files, never the whole suite:

- Phase 1: `tests/test_agent.py`, `tests/test_settings.py`, `tests/test_stages.py`, `tests/test_gateway_compose.py`: 93 passed
- Phase 2: `tests/test_logs.py`, `tests/test_detector.py`, `tests/test_audio.py`: 49 passed
- Phase 3: `tests/test_gateway_follow_up.py`, `tests/test_gateway_connection.py`, `tests/test_gateway_memory.py`, `tests/test_say.py`: 120 passed
- Phase 4: `tests/test_speaker_voice.py`: 120 passed
- Phase 5: `tests/test_speaker_setup.py`: 21 passed

The plan's two commands, `make check` and `uv run pytest`, are run once through the preview after this report is written; the gate holds their result.

`tests/test_trams_speed.py` (TRAM-AC37, a 500 ms limit) failed the gate's `uv run pytest` after the previous visit (1148 passed, 1 failed). This visit ran it three times outside the full suite before this report, and it failed each time, with best times of 1.32 s, 0.78 s (run together with `tests/test_trams_cli.py`) and 1.04 s. The whole test took 12 to 24 s; in an earlier visit where it passed it took about 2.5 s, which points to a busy machine.

Neither the test, its limit nor the tram code was changed by this task. Read in the diff against the run's start (`ba9c6d4`), not measured here: what `homespeaker trams next` loads changed only by the three fields in `settings.py` and by `logs.py` (standard library imports, two classes and a filter on the log handler). The operator reported an earlier comparison of the start time, 0.28 s against 0.27 s. The test can fail again under load.

`make firmware-check` was not run: it is not a command the run declares. ESPHome has therefore not validated `firmware/speaker.yaml`; CI runs that check on the pull request.

The follow-up instruction's wording was changed on the person's feedback. No test calls the real model. The operator reported these measurements of the wording, which the run did not repeat: on sentences not used to choose it, silent 150 of 150 times (the wording before: 101 of 150); on the first set, silent 280 of 300 (before: 264); all 180 messages meant for the speaker answered.

## Deviations

Rows that were already built when they were marked, so no failing run was seen for them:

- Row 1.12: checked against `src/homespeaker/agent.py` and AGT-B44 and marked with no file change in that visit.
- Rows 2.1 and 2.2: the first run stopped at import errors in the other two test files of the phase.
- Row 2.4: its test was already in `tests/test_logs.py`, and the code of row 2.7 in `src/homespeaker/logs.py`.
- Rows 3.3, 3.5 to 3.16: checked against `tests/test_gateway_follow_up.py` and `src/homespeaker/gateway/follow_up.py`.
- Row 3.11: the assertions on the `Sending HTTP Request` line passed on their first run.
- Rows 4.1 to 4.13: checked against `firmware/speaker.yaml` and `tests/test_speaker_voice.py`.
- Rows 5.1 and 5.2: the guide of row 5.3 was already written.

Rows 3.23 and 3.24 added comments and one assertion for behaviour that already held, so they did not fail first.

Differences from the plan's rows:

- Row 1.1: `test_defaults` also asserts the default of `SPEAKER_PLACE_NAMES` (CFG-AC2).
- Row 1.4: proved by extending the existing instructions test in `tests/test_agent.py`, not by adding a second test like it.
- Row 2.5: the constants `SPEECH_GUARD_SECONDS` and `TOTAL_GUARD_SECONDS` are replaced by the margin constants `SPEECH_GUARD_MARGIN_SECONDS` and `TOTAL_GUARD_MARGIN_SECONDS`; nothing else used them.
- Row 3.11: the comment ids are split over its two tests; `TURN-AC20` is only on the test of a meant turn.
- Rows 3.19 and 3.20: a `wake_word_in_follow_up` that arrives before the recorder has begun replaces the recorder instead of calling `start_over`, because `record()` discards an earlier report.

Spec files the code step changed that no plan row names, each following feedback on a review or from the person:

- `docs/specs/speaker-voice.spec.md`: SPK-B30 and SPK-AC32 cover the whole voice turn in which `listen` is called, as criterion 9 asks.
- `docs/specs/text-agent.spec.md`: AGT-B44's second scenario follows the changed follow-up instruction.
- `docs/specs/follow-up-turn.spec.md`: FUP-B7 treats `OK` like `okay`.

## Specs outside the plan's front matter

Searched for what the changed source files give to someone outside, and the behaviours found were read, in the code step's visits that changed them. For the later change to mute in the firmware the specs were searched again for mute: SPS-AC20 and the `say` scenario of `voice-gateway.spec.md` that cites SPK-B30 still hold.

- `overview.spec.md`: the Purpose's account of following up, SYS-B1
- `agent-evaluation.spec.md`: AEV-B8 (the fingerprint of the instructions; `eval` never asks a follow-up)
- `evaluation.spec.md`: EVAL-B31
- `conversation-memory.spec.md`: CONV-B6
- `telegram-bot.spec.md`: TGB-B12, TGB-B28
- `owner-alerts.spec.md`: TGB-B7, TGB-B9
- `dev-checks.spec.md`, `outbox.spec.md`, `tram-departures.spec.md`, `tram-departures-tool.spec.md`: searched, nothing that the change touches

The change makes none of them false.

## Left for a person

- The replaced record `docs/adr/voice-connection-between-gateway-and-speaker.adr.md` still reads "before the wake word no audio leaves the device". A replaced record is not edited, so no row touches it; `voice-connection-with-follow-up-turns.adr.md` says it replaces it. A person decides whether to add a pointer.
- The findings of the latest `docs/tasks/talking-on.review.md` are all marked not blocking and were not changed.
- One narrow case around mute, read in the code and not tested: if "Hey Jarvis" stops a follow-up answer and KEY1 is pressed twice before the new turn starts (at most about 2 seconds), that new turn of the wake word starts and sends sound. SPK-B33 covers the rest of the follow-up turn only, so this follows the specs; a person decides whether such a press should also stop the new turn.
