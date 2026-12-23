# Review: researcher-model

## Findings

1. `CHANGELOG.md:22` not blocking: the entry says that a long Haiku 5.5 call is counted at the higher prices "in the journal's sum". The one sum of the journal that the owner is sent, the month's spending alert, still counts it at the lower prices (`src/homespeaker/telegram/watch.py:245`), and `entries_cost` in `src/homespeaker/costs.py` has no caller in `src/`. A reader would take it that the alert counts the higher prices.
2. `docs/setup-guide.md:219` not blocking: the sentence names what the spending alerts leave out (web searches and the prompt cache's prices) but not the prices of a long prompt. The researcher now runs on Haiku 5.5 by default, so the alert can count such a call at a fifth of its price, and the guide does not say so.
3. `docs/research/claude-haiku-5-5-prices.rsrch.md:44` not blocking: F7 says that `PRICES` holds one set of prices for `claude-haiku-5-5`, under a comment that they are for prompts of up to 100,000 tokens. The same change adds the second set and rewrites that comment, so the finding is false as merged.
4. `docs/specs/evaluation.spec.md:258` not blocking: EVAL-B36 says that each model call is priced by its own input tokens, and leaves out what `src/homespeaker/evaluation/report.py:116` does for a function that gives only the totals of a run: it prices them as one call, so several short calls that together pass 100,000 tokens would be priced as long. The one answer function in `src/` gives the calls, so no number is wrong today.
5. `docs/specs/brain.spec.md:243` not blocking: BRAIN-AC3 says that every request other than the researcher's, "a summary's included", names the model of `SPEAKER_BRAIN_MODEL`. A summary of the researcher's own history is asked of the researcher's model (`tests/test_brain_records.py:281` shows it), so the sentence can be read as saying the opposite. BRAIN-B1 says "outside the research", which the criterion does not repeat for the summary.

## Examined


1. `src/homespeaker/settings.py:182` the setting `SPEAKER_RESEARCHER_MODEL` with the default `claude-haiku-5-5`; `.env.example` explains it above its line, and `docker-compose.yml` passes it to the brain
2. `src/homespeaker/brain/assistant.py:362` the researcher gets a copy of the model with only the name replaced; `tests/test_brain_agent.py:106` checks continuations, the closing request and the other requests with two different models
3. `tests/test_brain_agent.py:169` with one model for both, the fields and tools of the researcher's request are compared with fixed values; a model without long-prompt prices leaves the limits' prices as they were
4. `src/homespeaker/brain/recorder.py:85` the model is taken from the request's metadata at its start and used for answered, failed and unanswered calls; `tests/test_brain_records.py:281` reads reply, journal and trace
5. `src/homespeaker/costs.py:30` each call is priced by its own input tokens; `src/homespeaker/evaluation/report.py:124` does the same call by call; `src/homespeaker/telegram/watch.py:245` keeps its own sum, which the ruling leaves unchanged
6. `src/homespeaker/brain/limits.py:382` each request takes its own model's price, and `most_cost` takes the long prices above 100,000 estimated tokens; `tests/test_brain_limits.py:480` and `tests/test_brain_limits.py:548` show the choice and the spending bounds
7. `src/homespeaker/brain/service.py:249` either model without a price raises the same failure before any request; `tests/test_brain_service.py:462` runs both settings
8. `src/homespeaker/brain/researcher_instructions.md:6` the instructions on addresses, with line 7 on writing them in full; `docs/specs/brain-limits.spec.md:63` says that a refused read counts, and `max_uses` bounds the reads
9. `src/homespeaker/brain/researcher_instructions.md:5` the instruction to read the page for a figure, a date or a quotation that the excerpt does not show; `tests/test_brain_agent.py:308` checks the wording
