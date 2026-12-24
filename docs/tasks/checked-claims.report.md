# Code report: checked-claims

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_manners.py::test_a_claim_is_checked_before_a_reason_is_looked_for` |
| AC 2 | done | `tests/test_brain_manners.py::test_what_can_change_is_looked_up` |
| AC 3 | done | `tests/test_brain_manners.py::test_every_answer_about_trams_says_where_the_tram_goes` |
| AC 4 | done | `tests/test_brain_research.py::test_a_sentence_set_inside_another_is_kept_apart` |
| AC 5 | done | `tests/test_brain_research.py::test_the_researcher_is_told_to_quote_within_its_own_sentences` |

## Verification

The phases ran only the test files that their rows name:

- Phase 1, first build, `uv run pytest tests/test_brain_research.py`: before the code, the 6 cases of a split sentence failed; before the researcher's new line, the test of that line failed; after both, 19 passed
- Phase 2, `uv run pytest tests/test_brain_manners.py`: before the new lines, 6 cases failed (the claim, what can change, tram directions) and the guard of row 2.1 passed; after them, 19 passed
- Phase 1, rows 1.1 to 1.3 after the review, `uv run pytest tests/test_brain_research.py`: with the new cases and the old code, 11 failed and 23 passed; with the new code, 34 passed

The plan's commands (`uv run pytest tests/test_brain_research.py tests/test_brain_manners.py`, `uv run pytest`, `make check`) are run through the preview and by the gate.

## Review findings

- Finding 1 (two blocks of whole sentences before the sign): the blocks in a row count together (BRES-B2); case `two-sentences-before-the-sign`
- Finding 2 (`Acme Inc.`, `5 p.m.` before a sign): a block with no word of a sentence stays as written (BRES-B5); cases `an-abbreviation-in-a-name` to `a-time`
- Finding 3 (words that end with a comma, semicolon or dash): a sign moves only behind a letter, a digit or a percent, degree or currency sign (BRES-B2); cases `after-a-comma`, `after-a-semicolon` and `after-a-dash`
- Finding 5, not blocking (line breaks around the moved sentence): a line break there is kept (BRES-B2); case `line-break-kept`

## Specs read outside the plan

Searched `docs/specs/` for the instructions and the report that the changed files give: `brain-tasks.spec.md`, `brain-limits.spec.md`, `brain-records.spec.md`, `brain-formatting-signs.spec.md`, `brain-privacy.spec.md`, `brain-evaluation.spec.md`, `brain-feature-requests.spec.md`, `evaluation-report.spec.md`, `evaluation-scores.spec.md`. No behaviour that the search showed is made false.

## Deviations

- `tests/test_brain_limits.py` and `tests/test_brain_records.py`, which no row names: `test_a_summary_counts_among_the_twelve_requests` and `test_summary_closing_and_other_requests_have_names_of_their_own` failed after rows 2.4 to 2.6. Each fills a chat to just under the length at which it is summarized, which counts the instructions, so the longer chat instructions brought a second summary into the run. The plan expected no test to need a change for this. The six notes of each test are now 3400 words in place of 3800, with a comment saying why; no assertion changed. Both tests passed at 3300 and 3600 words and failed at 3000 and 3800
- For the same reason a long chat is now summarized a little earlier in service, by the size of the added lines
- `tests/test_brain_research.py`, the case `paused-mid-sentence`: the reply of the paused turn also holds a thinking block, a search and its result before its words, so that the case shows that none of them reaches the report, as BRES-AC1 says
- `tests/test_brain_manners.py`: a helper `told_to` picks the chat, the background task or the voice question, so that rows 2.1 and 2.3 share it
- As the plan says under "After the run": the real-model measurements and the new scores are made by hand, and `homespeaker eval-check` fails for the changed suites until they are committed

## Changed by hand after the run

The second review (`docs/tasks/checked-claims.review.md`, findings 1 to 5) showed that no list of words tells a name, an amount or a motto from a sentence. So these replace what the plan and the hand-off say about BRES-B2 and BRES-B5:

- Criterion 4 of the task and BRES-B2 are narrower: only a sentence of at least five words with a doubled full stop behind it is set apart, the one shape that real reports have shown. BRES-B5 and BRES-AC6 are gone, and so are the word lists of `src/homespeaker/brain/report_sentences.py`
- What stays run together: two inner sentences in blocks of their own, a sentence of fewer than five words, and one that ends with a closing quotation mark. What would still be split wrongly: a name of five words or more that ends in a full stop with a second full stop behind it
- BRAIN-B25 forbade the web for every question about the weather, while BANS-B20 lets it be asked for a reason. Both now say the same: the weather comes from its tool, and only the reason for weather that holds may come from the web

## Measured with the real models

| Suite | Before | After |
|---|---|---|
| chat | 149 of 150 | 150 of 153 |
| background | 9 of 9 | 9 of 9 |
| voice-research | 15 of 15 | 15 of 15 |
| researcher | 15 of 15 | 15 of 15 |

- Asked twelve more times each: `tram-4-has-not-stopped` 12 of 12, always with the departures alone and no web search, and `prime-minister` 12 of 12, always looked up
- The three refused chat answers were read and are good ones that a word check does not know: `table-and-reminder` takes "can't" and "cannot" but not "couldn't", and `museum-never-closed` wants the word "open" where the answer said "opening hours". Both cases also fail now and then with the old instructions, 1 of 12 each; with the new ones 2 and 3 of 12, and 3 and 1 of 12 in a second round
- `tram-4-has-not-stopped` would refuse a good answer that holds "because" or "due to". None did
- None of the 15 reports of the researcher had two sentences run together. That says little about the joining rule, since only 1 of 60 did before; its tests prove it
- All calls after the run cost about 1.50 dollars
