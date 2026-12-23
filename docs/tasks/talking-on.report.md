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
| AC 9 | done | `tests/test_speaker_voice.py::test_mute_silences_a_follow_up_turn_to_the_end_of_its_recording` |
| AC 10 | done | `tests/test_speaker_voice.py::test_the_ring_follows_a_follow_up_turn` |
| AC 11 | done | `tests/test_speaker_voice.py::test_only_the_wake_word_speak_and_a_follow_up_start_a_turn` |
| AC 12 | done | `tests/test_settings.py::test_a_follow_up_setting_outside_its_range_is_named` |
| AC 13 | done | `tests/test_gateway_follow_up.py::test_only_a_follow_up_turn_tells_the_model_that_no_wake_word_was_said` |
| AC 14 | done | `tests/test_speaker_setup.py::test_the_guide_explains_talking_on_and_how_it_ends` |

## Verification

The phases ran only their own test files, never the whole suite. What their last runs showed:

- Phase 1: `tests/test_settings.py`, `tests/test_gateway_compose.py`, `tests/test_agent.py`, `tests/test_stages.py`: 93 passed
- Phase 2: `tests/test_detector.py`, `tests/test_audio.py`, `tests/test_logs.py`: 49 passed
- Phase 3: `tests/test_gateway_follow_up.py`, `tests/test_gateway_connection.py`, `tests/test_gateway_memory.py`: 101 passed
- Phase 4: `tests/test_speaker_voice.py`: 116 passed, none skipped
- Phase 5: `tests/test_speaker_setup.py`: 21 passed

The visit that fixed finding 1 of the review saw the new test `tests/test_speaker_voice.py::test_mute_undone_before_listen_is_called_is_not_forgotten` fail in its 4 cases before the firmware change, and then `tests/test_speaker_voice.py` and `tests/test_speaker_setup.py`: 141 passed.

The visit that fixed finding 4 of the review saw `tests/test_gateway_follow_up.py::test_words_of_ending_end_the_conversation_without_a_sound` fail for `OK, thanks.` before the change, and then `tests/test_gateway_follow_up.py`: 66 passed. The new cases `OK.` and `OK, okay.` of `test_every_other_transcript_is_asked` passed before the change too, as the code did not know the spelling at all; they guard against it ending a conversation by itself.

The visit that tightened the guide's and two other tests:

- Finding 1 of the review is fixed in this tree by an earlier visit (see Deviations); `tests/test_speaker_voice.py` ran again and passed.
- `tests/test_speaker_setup.py` now asserts "not kept" for SPS-AC23, and "listening again" in the ring table's row for SPS-AC19.
- `test_the_wake_word_takes_over_a_follow_up_turn_and_records_from_the_report` now sets a 3 second window, so that FUP-AC10's "full times" differs from it. With the wait at the takeover in `src/homespeaker/gateway/turn.py` set to 3 seconds for one run, both cases failed; the line was then restored. The test passed 10 times in a row, and 10 more with other test files running beside it.
- `test_defaults` also asserts that `SPEAKER_PLACE_NAMES` is not set (CFG-AC2).
- `tests/test_gateway_follow_up.py`, `tests/test_settings.py` and `tests/test_speaker_setup.py`: 127 passed.

The visit that changed the follow-up instruction on the person's feedback saw `tests/test_agent.py::test_only_a_follow_up_is_told_that_it_was_heard_without_the_wake_word` fail on the new assertion before the change, and then `tests/test_agent.py`, `tests/test_stages.py` and `tests/test_gateway_follow_up.py`: 102 passed. No test calls the real model. The operator reported these measurements of the new wording with it: on sentences not used to choose it, silent 150 of 150 times (the wording before: 101 of 150); on the first set, silent 280 of 300 (before: 264); all 180 messages meant for the speaker answered. This run did not repeat them.

The plan's two commands, `make check` and `uv run pytest`, are run once after this report is written; the gate holds their result.

The first preview of that visit failed `make check`: 1 failed, 1148 passed, the failure being `tests/test_trams_speed.py::test_a_query_on_a_cached_timetable_is_fast`. Run alone right afterwards, the file passed. This is the load-dependent limit described below; neither the test nor its limit was changed.

An earlier `make check` at the gate failed 1 of 1146 tests: the 500 ms limit of `tests/test_trams_speed.py` (TRAM-AC37). The file was then run 10 times in a row, twice over, on this tree:

- With the machine busy: 3 of 10 failed, the fastest command of a failed test taking 0.57 to 1.24 s, and each test taking 3.6 to 12.8 s in all.
- Later, with the machine quieter: 10 of 10 passed, each test taking 2.5 to 3.3 s in all.

The failure follows the machine's load. What `homespeaker trams next` loads changes only by a few standard-library imports in `logs.py` and three settings fields.

The operator then compared the start of `homespeaker trams` 15 times side by side on this branch and on two others: median 0.28 s against 0.27 s. The operator also reported that `make check` then passed on this tree, 1146 tests.

On the operator's request to run the check again, `make check` was run once more, directly, because the preview reused the old failed result. It passed the lint, the format, the types and the shell syntax, and failed the same test: 1 failed, 1145 passed. The three timed commands took 0.61, 1.21 and 1.55 s.

Neither the test, its limit nor the tram code was changed. The same test can fail again if the gate runs on a busy machine.

A later visit ran `tests/test_trams_speed.py`, `tests/test_speaker_voice.py` and `tests/test_speaker_setup.py` together: 142 passed, the speed test taking 2.58 s in all.

After the operator's passing run, the attempts at the gate and through the preview did not run the tests again: they reused the stored failed result, because no source file had changed. That stored result says nothing further about the tree. The fix of finding 4 changes a source file.

`make firmware-check` was not run: it is not a command the run declares. ESPHome has therefore not validated `firmware/speaker.yaml`; CI runs that check on the pull request.

## Deviations

- Row 1.4: proved by extending the existing instructions test in `tests/test_agent.py`, not by adding a second test like it.
- Row 2.5: the constants `SPEECH_GUARD_SECONDS` and `TOTAL_GUARD_SECONDS` are replaced by the margin constants `SPEECH_GUARD_MARGIN_SECONDS` and `TOTAL_GUARD_MARGIN_SECONDS`; nothing else used them.
- Rows 2.1 and 2.2: the new detector tests were not seen failing before the code, as the first run stopped at import errors in the other two test files of the phase.
- Row 2.4: the added assertions (a library DEBUG line that quotes nothing, CFG-AC8) were not seen failing, as the code of row 2.7 was already in `src/homespeaker/logs.py`.
- Row 3.11: the added assertions on the `Sending HTTP Request` line passed on their first run and were not seen failing, as the code already held the behaviour. The row's comment ids are split over its two tests: `TURN-AC20` is only on the test of a meant turn, which asserts it at INFO.
- Rows 4.1 to 4.7: the visit that marked them again checked the tests against their files and ran them; tests and code were built earlier, so it saw no failing run.
- Rows 3.19 and 3.20: a `wake_word_in_follow_up` that arrives before the recorder has begun replaces the recorder instead of calling `start_over`, because `record()` discards an earlier report.
- Row 4.7: the Change wording was corrected in the plan on the person's feedback. Only the lost-gateway test expects the stop of `follow_up` and the cleared `listen_asked`; a turn's end runs `follow_up` only when it was asked for and speech played. Cases for a turn's end and for a call with nothing played were added to the tests. The firmware was not changed by this.
- Finding 1 of the review (criterion 9): a mute press undone before the gateway called `listen` did not keep the next follow-up turn from starting. `firmware/speaker.yaml` now has the global `mute_pressed`, set by the mute switch, cleared by the next wake word and checked by `listen`, in turns of the wake word and follow-up turns alike. No plan row describes it.
- The same fix changes `docs/specs/speaker-voice.spec.md`, which no plan row names: SPK-B30 and SPK-AC32 covered a press only from the call of `listen`, less than criterion 9 asks, and SPK-B28 would have required the follow-up turn. SPK-B30 now covers the whole voice turn in which `listen` is called. The plan's firmware design and discovery's SPK-B30 were short of the criterion here.
- Finding 4 of the review (criterion 5), fixed on the person's feedback: `OK` is now treated exactly like `okay` among the words of ending, in `src/homespeaker/gateway/follow_up.py` and in FUP-B7. The plan's gateway design and rows 3.8 and 3.16 name only `okay`.

- Row 1.1: `test_defaults` also asserts the default of `SPEAKER_PLACE_NAMES`, which the row does not name, as the test carries CFG-AC2.
- Rows 1.5 and 1.12: the follow-up instruction no longer has the wording that the task text gave. On the person's feedback, its sentence on what to answer is replaced: the model answers what goes on from its last answer or asks for something it can give, and takes a question or request about this home or the people in it as said to somebody else. AGT-B44's second scenario, the test and the Change cells of both rows follow. The task file and the plan's gateway design (section 0, which points to the task file's wording) are not changed.

## Specs outside the plan's front matter

Searched for what the changed source files give to someone outside, and the behaviours found were read, in the code step's visit that changed them. For the later change to mute in the firmware the specs were searched again for mute: SPS-AC20 and the `say` scenario of `voice-gateway.spec.md` that cites SPK-B30 still hold.

- `overview.spec.md`: the Purpose's account of following up, SYS-B1
- `agent-evaluation.spec.md`: AEV-B8 (the fingerprint of the instructions; `eval` never asks a follow-up)
- `evaluation.spec.md`: EVAL-B31
- `conversation-memory.spec.md`: CONV-B6
- `telegram-bot.spec.md`: TGB-B12, TGB-B28
- `owner-alerts.spec.md`: TGB-B7, TGB-B9
- `dev-checks.spec.md`, `outbox.spec.md`, `tram-departures.spec.md`, `tram-departures-tool.spec.md`: searched, nothing that the change touches

The change makes none of them false.

## Left for a person

As the plan's hand-off says, the replaced record `docs/adr/voice-connection-between-gateway-and-speaker.adr.md` still reads "before the wake word no audio leaves the device". A replaced record is not edited, so no row touches it; the record `voice-connection-with-follow-up-turns.adr.md` says it replaces it. A person decides whether to add a pointer.

Findings 2, 3 and 5 of `docs/tasks/talking-on.review.md` are marked not blocking and were not changed.

One narrow case around mute, read in the code and not tested: if "Hey Jarvis" stops a follow-up answer and KEY1 is pressed twice before the new turn starts (at most about 2 seconds), that new turn of the wake word starts and sends sound. SPK-B33 covers the rest of the follow-up turn only, so this follows the specs; a person decides whether such a press should also stop the new turn.
