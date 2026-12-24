# Code report: checked-claims

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_manners.py::test_a_claim_is_checked_before_a_reason_is_looked_for` |
| AC 2 | done | `tests/test_brain_manners.py::test_what_can_change_is_looked_up` |
| AC 3 | done | `tests/test_brain_manners.py::test_every_answer_about_trams_says_where_the_tram_goes` |
| AC 4 | open | `tests/test_brain_research.py::test_a_sentence_set_inside_another_is_kept_apart` |
| AC 5 | done | `tests/test_brain_research.py::test_the_researcher_is_told_to_quote_within_its_own_sentences` |

## Verification

The phases ran only the test files that their rows name:

- Phase 1, `uv run pytest tests/test_brain_research.py`: before the code, the 6 cases of a split sentence failed; before the researcher's new line, the test of that line failed; after both, 19 passed
- Phase 2, `uv run pytest tests/test_brain_manners.py`: before the new lines, 6 cases failed (the claim, what can change, tram directions) and the guard of row 2.1 passed; after them, 19 passed

The plan's commands (`uv run pytest tests/test_brain_research.py tests/test_brain_manners.py`, `uv run pytest`, `make check`) are run through the preview and by the gate. The first complete preview found 2 failing tests of 3605 in `uv run pytest` and in `make check`, both caused by this change (see the first deviation). After their fix, `uv run pytest tests/test_brain_limits.py tests/test_brain_records.py` gave 131 passed.

## Specs read outside the plan

Searched `docs/specs/` for the instructions and the report that the changed files give: `brain-tasks.spec.md`, `brain-limits.spec.md`, `brain-records.spec.md`, `brain-formatting-signs.spec.md`, `brain-privacy.spec.md`, `brain-evaluation.spec.md`, `brain-feature-requests.spec.md`, `evaluation-report.spec.md`, `evaluation-scores.spec.md`. No behaviour that the search showed is made false.

## Deviations

- AC 4 is open. The review's blocking findings 1 to 3 are not fixed: the code does what BRES-B2 and the plan say in each case (read in `src/homespeaker/brain/report_sentences.py`), and another result would make BRES-B1 or BRES-B2 false. BRES-B2 has to change first, then the plan. The visit after the review changed only this report
  - Finding 1, two blocks of whole sentences before the sign: BRES-B2 speaks of one block, the plan settles this case as unchanged (line U3) and row 1.2 asks for the test `two-sentences-before-the-sign` that asserts it. Proposed: blocks of whole sentences that follow one another count as one, so the case reads `Visitors may take photos. Flash is not allowed. Tripods are allowed. Bring a permit.` and moves from row 1.2 to row 1.1
  - Finding 2, an abbreviation before a sign (`Acme Inc.`, `5 p.m.`): the hand-off took default a of owner decision U1, which accepts the stray full stop. The review holds it against the second sentence of AC 4, which ranks above that assumption. Proposed: reopen U1 and take option b, where a block that ends in a listed abbreviation stays joined; such a list cannot be complete. Option c, moving only a full stop, would leave the comma, semicolon and colon cases of AC 4 unmet
  - Finding 3, words that end with a comma, semicolon or dash: BRES-B2 does not list these endings, so it asks for the move (plan R1, and the hand-off's line under "Left to the plan"). To decide in BRES-B2: leave such blocks joined as written, which keeps a true insertion after a comma run together, or let the full stop take the place of that sign, which keeps every word but changes BRES-B2's "every other character of the report stays". A list marker `- ` should stay as written in both
- `tests/test_brain_limits.py` and `tests/test_brain_records.py`, which no row names: `test_a_summary_counts_among_the_twelve_requests` and `test_summary_closing_and_other_requests_have_names_of_their_own` failed after rows 2.4 to 2.6. Each fills a chat to just under the length at which it is summarized, which counts the instructions, so the longer chat instructions brought a second summary into the run. The plan expected no test to need a change for this. The six notes of each test are now 3400 words in place of 3800, with a comment saying why; no assertion changed. Both tests passed at 3300 and 3600 words and failed at 3000 and 3800
- For the same reason a long chat is now summarized a little earlier in service, by the size of the added lines
- Row 1.2: the reply of the turn that is paused in the middle of a sentence also holds a thinking block, a search and its result before its words, so that the case shows that none of them reaches the report, as BRES-AC1 says
- `tests/test_brain_manners.py`: a helper `told_to` picks the chat, the background task or the voice question, so that rows 2.1 and 2.3 share it
- As the plan says under "After the run": the real-model measurements and the new scores are made by hand, and `homespeaker eval-check` fails for the changed suites until they are committed
