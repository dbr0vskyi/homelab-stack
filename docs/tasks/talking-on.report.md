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

## This visit: findings 1 and 6 of the review

Finding 1: at `SPEAKER_FOLLOW_UP_SECONDS=15` the speaker's 30 s limit could stop a follow-up turn before the gateway, whose guard is 32 s, ended the recording.

- `turn_limit` in `firmware/speaker.yaml` has a templated delay: 40 s for a follow-up turn that records, 30 s for everything else. The range of the setting stays 0 to 15.
- SPK-B8 and SPK-AC8 say so, with one scenario for the 40 seconds; the two earlier 30 second scenarios are merged, as a behaviour has at most three.
- `tests/test_speaker_voice.py` gained `test_a_follow_up_turn_that_records_is_given_40_seconds` and `test_a_follow_up_turn_outlasts_the_gateways_longest_recording`, which reads the largest wait from `Settings` and the guard's parts from `voice/detector.py`. Both failed with 30 s before the firmware change. The pretend speaker now works out the length of `turn_limit` as it starts.
- The speaker guide names the 40 seconds.

Finding 6: `CHANGELOG.md` has an entry under `Unreleased` for talking on and its three settings.

`uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py`: 143 passed. Findings 2 to 5 were left as the reason of this visit says: the operator handles finding 2 when the branch is merged, and 3 to 5 need no change.

## An earlier visit: the mute finding

The finding: a mute press undone before the gateway calls `listen` did not end the listening (criterion 9, `firmware/speaker.yaml`). The tree holds the fix from an earlier visit.

- The mute switch turning on sets the global `mute_pressed`, the next wake word clears it, and `listen` is refused while it is set, in turns of the wake word and follow-up turns alike.
- SPK-B30 and SPK-AC32 cover a press from the start of the turn in which `listen` is called, and plan rows 4.8 and 4.9 name `mute_pressed`.
- `tests/test_speaker_voice.py::test_mute_undone_before_listen_is_called_is_not_forgotten` has the four cases (wake-word or follow-up turn, press while recording or while answering). The visit that made the fix saw all four fail before the firmware change.
- That visit ran `uv run pytest tests/test_speaker_voice.py`: 120 passed.

## Changes on the person's feedback in an earlier visit

- The follow-up instruction gained one sentence, `So was a question about what the listener saw, did or plans to do.` (`src/homespeaker/agent.py`). The test of AGT-B44 was changed first and failed for the missing sentence.
- The record's assumption A3 gives the measurements of this wording, and the speaker guide says what mute does and does not stop.
- `uv run pytest tests/test_agent.py tests/test_gateway_follow_up.py tests/test_speaker_setup.py`: 115 passed.

## Verification

The phases ran only their own test files, never the whole suite:

- Phase 1: `tests/test_agent.py`, `tests/test_settings.py`, `tests/test_stages.py`, `tests/test_gateway_compose.py`: 93 passed
- Phase 2: `tests/test_logs.py`, `tests/test_detector.py`, `tests/test_audio.py`: 49 passed
- Phase 3: `tests/test_gateway_follow_up.py`, `tests/test_gateway_connection.py`, `tests/test_gateway_memory.py`, `tests/test_say.py`: 120 passed
- Phase 4: `tests/test_speaker_voice.py`: 120 passed
- Phase 5: `tests/test_speaker_setup.py`: 21 passed

The plan's two commands, `make check` and `uv run pytest`, are run once through the preview after this report is written; the gate holds their result.

`tests/test_trams_speed.py` (TRAM-AC37, a 500 ms limit) failed the gate's `uv run pytest` in an earlier visit (1148 passed, 1 failed). The person says other programs loaded the machine heavily then, and asked that the test, its limit and the tram code stay as they are. This task changes none of them. The test can fail again under load.

`make firmware-check` was not run: it is not a command the run declares. ESPHome has therefore not validated `firmware/speaker.yaml`; CI runs that check on the pull request.

No test calls the real model. The operator reported these measurements of the follow-up instruction with the agent's newest tools, which the run did not repeat: silent in 636 of 660 runs with speech meant for others (without the new sentence: 571), and an answer in 280 of 285 runs with speech meant for the speaker (without it: 285).

## Deviations

From this visit's fix of finding 1, each asked for by the reason of the visit:

- The plan's design line "The speaker's 30 s limit (SPK-B8) gets no other number for a follow-up turn", and assumption A4 of the triage note that it rests on, no longer hold. Neither was edited: the code step changes only marks and status in the plan.
- `docs/specs/speaker-voice.spec.md` (SPK-B8, SPK-AC8) and `CHANGELOG.md` are changed, and no plan row names them.

The follow-up instruction's wording differs from the plan as first written, on the person's feedback: it now also says that a question about what the listener saw, did or plans to do was said to somebody else. The operator's measurements above show that 5 of 285 runs with speech meant for the speaker are no longer answered. In line with it, this visit changed:

- `docs/specs/text-agent.spec.md`: AGT-B44's second scenario, with the example `Did you see what the president said?`.
- The plan: the Change cells of rows 1.5 and 1.12; their marks carry today's date.
- `docs/adr/voice-connection-with-follow-up-turns.adr.md`: assumption A3 gives these measurements in place of those of an earlier wording and its link to the task file. No plan row names this file.

`docs/speaker-guide.md` (row 5.3) no longer says that mute ends the conversation "at once": nothing more is sent from then on, but what was said before the press may still be answered.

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
- `docs/specs/text-agent.spec.md`: AGT-B44's second scenario follows the follow-up instruction as changed on feedback.
- `docs/specs/follow-up-turn.spec.md`: FUP-B7 treats `OK` like `okay`.

## Specs outside the plan's front matter

Searched for what the changed source files give to someone outside, and the behaviours found were read, in the code step's visits that changed them. For the later change to mute in the firmware the specs were searched again for mute: SPS-AC20 and the `say` scenario of `voice-gateway.spec.md` that cites SPK-B30 still hold. For the new sentence of the follow-up instruction the specs were searched for AGT-B44 and the instruction: only `follow-up-turn.spec.md` (FUP-B9) and `text-agent.spec.md` speak of it, and AEV-B8 of the instructions file, which is unchanged.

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
- Findings 2 to 5 of the latest `docs/tasks/talking-on.review.md` are marked not blocking and were not changed.
- The 40 seconds are proved against the pretend speaker only. ESPHome has not validated the templated delay here (`make firmware-check`, see Verification), and no board has run it.
- One narrow case around mute, read in the code and not tested: if "Hey Jarvis" stops a follow-up answer and KEY1 is pressed twice before the new turn starts (at most about 2 seconds), that new turn of the wake word starts and sends sound. SPK-B33 covers the rest of the follow-up turn only, so this follows the specs; a person decides whether such a press should also stop the new turn.
