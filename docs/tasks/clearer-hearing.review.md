# Review: clearer-hearing

## Findings

1. `tests/test_detector.py:289` not blocking: every scrap test uses `FakeDetector`, which reports speech at once, and none shows that the real Silero detector reports speech over before 0.28 s. By pipecat's volume smoothing (factor 0.2, minimum volume 0.6, then 0.2 s of start frames), a detector whose smoothed volume starts near 0 first reports speech at about 0.32 s or later, so the drop can act only when that volume carries over from earlier audio. This was worked out from the library's source, not run. A test of the drop with `SileroDetector` would settle it.
2. `src/homespeaker/gateway/hand_over.py:96` not blocking: when the brain cannot be reached, the answer that is spoken comes from the second asking, which gets no line on speech recognition, so a misheard word of that spoken turn is not repaired there. TURN-B40 excludes this asking on purpose, while criterion 1 speaks of every spoken turn (the first asking of the turn does get the line).
3. `src/homespeaker/trams/tool.py:43` not blocking: `NAMES_LIKE` also tells the agent that for a name that is clearly another place it is to say only that no tram stop has it, so for such a name it does not ask whether one of the offered stops is meant. TTOOL-B9 says so, but criterion 3 names no such exception.
4. `tests/test_stages.py:92` not blocking: it is tagged TURN-AC42, which also names the Telegram bot, but it runs only `ask` and `voice-check`, and no test was found that shows the model calls of a Telegram message hold no line on speech recognition.

## Examined


1. `src/homespeaker/gateway/turn.py:602` the first asking of every spoken turn, follow-up too, passes `SPOKEN_LINES` (the line of `spoken_lines.py` and the hand-over line); `ask` and the brain path of the Telegram bot do not import it; tested at `tests/test_gateway_follow_up.py:457`. The wording was compared with the quote in TURN-B40 and the test, as `criteria.md` does not repeat "the line above"
2. `src/homespeaker/cli.py:141` `--spoken` adds the lines and `--cases` replaces the golden file, and without them path and instructions are as before; `evals/README.md:179` gives the command; tested at `tests/test_agent_evaluation.py:359`
3. `src/homespeaker/trams/stops.py:152` similar names are those at 0.55 or more by spelling or sound, most alike first, at most 3, and the tool returns them with no departure and `NAMES_LIKE`; see finding 3
4. `src/homespeaker/trams/stops.py:160` the stop taken by itself is still chosen by spelling over all stops with the same order and limits, and the words for no similar name are unchanged
5. `src/homespeaker/voice/detector.py:260` a scrap is dropped at the end pause and at the end of audio, the wait still counts from the start of the turn and later speech keeps its lead; `service.py` sets the interruption for the first turn after the report only; tested at `tests/test_gateway_scrap.py:68`; see finding 1
6. `src/homespeaker/voice/detector.py:143` only speech last heard below 0.28 s, in a recorder told to drop scraps, is affected; `take_over` and follow-up turns drop nothing; tested at `tests/test_gateway_scrap.py:151`
7. `src/homespeaker/voice/detector.py:149` one DEBUG line with the seconds and the RMS level and no word, on both drop paths; tested at `tests/test_gateway_scrap.py:234`
