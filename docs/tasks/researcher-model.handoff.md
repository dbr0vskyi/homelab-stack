# Hand-off: researcher-model

## Problem

The brain's researcher gets a model setting of its own, `SPEAKER_RESEARCHER_MODEL`, `claude-haiku-5-5` by default, so that a researched message costs much less. A run then asks two models, and Haiku 5.5 costs five times as much above 100,000 input tokens, so the records, the cost sums, the limits, the evaluation report and the researcher's instructions have to follow.

## Gaps closed

- G1: `docs/specs/brain.spec.md` (BRAIN-B1, BRAIN-B27, BRAIN-B28; BRAIN-AC3, BRAIN-AC20)
- G2: `docs/specs/settings.spec.md` (CFG-B2, CFG-B17) and `docs/specs/brain-service.spec.md` (BSVC-B10); the lines of `.env.example`, `docker-compose.yml` and `docs/setup-guide.md` are the code step's
- G3: `docs/specs/brain-records.spec.md` (BREC-B30)
- G4: `docs/specs/question-journal.spec.md` (JRN-B16, JRN-B17); the prices are in `docs/research/claude-haiku-5-5-prices.rsrch.md`
- G5: `docs/specs/owner-alerts.spec.md` (ALR-B8): by the ruling on U1 the alert keeps the lower price, and the spec says so
- G6: `docs/specs/owner-alerts.spec.md` (ALR-B8, ALR-B9)
- G7: `docs/specs/evaluation.spec.md` (EVAL-B36) and `docs/specs/agent-evaluation.spec.md` (AEV-B18)
- G8: `docs/specs/brain-limits.spec.md` (BLIM-B36, BLIM-B37)
- G9: `docs/specs/brain-limits.spec.md` (BLIM-B22, BLIM-AC15)
- G10: `docs/specs/brain-limits.spec.md` (BLIM-B35, BLIM-AC25); research F23
- G11: `docs/specs/brain.spec.md` (BRAIN-B29, BRAIN-B30); research F24
- G12: `docs/specs/brain.spec.md` (BRAIN-B31, BRAIN-B32)

## Uncertainties closed

"The ruling" is the one given with this run: decisions on the owner's questions, taken by the agent that operates the run on the owner's direction.

- U1: Owner: c, by the ruling: `src/homespeaker/telegram/` stays untouched because other work is changing it; the month's alert keeps its own sum, which takes the lower price of Haiku 5.5, prices every input token at the input price and counts no web search (ALR-B8, ALR-B9)
- U2: Owner: a, by the ruling: `SPEAKER_RESEARCHER_MODEL` (CFG-B2)
- U3: Owner: a, by the ruling: with both models equal, only the text of the researcher's instructions may differ from what is sent today
- U4: Answered: the web fetch tool's documentation says "Failed fetches count against the limit", and fetches of earlier requests of the same turn count too (research F23). So a refused read counts, `max_uses` stays 3 (`src/homespeaker/brain/limits.py`, line 60) and the brain counts nothing of its own (BLIM-B6, BLIM-B35)

## Changed documents

- `docs/specs/brain.spec.md`: Depends on, BRAIN-B1, BRAIN-AC3, new BRAIN-B27 to BRAIN-B32 and BRAIN-AC20 to BRAIN-AC24
- `docs/specs/settings.spec.md`: CFG-B2 and its first scenario, new CFG-B17 and CFG-AC16
- `docs/specs/brain-service.spec.md`: Depends on, new BSVC-B10 and BSVC-AC8
- `docs/specs/brain-limits.spec.md`: Depends on, BLIM-B22, new BLIM-B35 to BLIM-B37, BLIM-AC9, BLIM-AC15, BLIM-AC21, new BLIM-AC25 to BLIM-AC27
- `docs/specs/brain-records.spec.md`: Does not own, new BREC-B30 and BREC-AC23
- `docs/specs/question-journal.spec.md`: Does not own, new JRN-B16, JRN-B17 and JRN-AC19
- `docs/specs/owner-alerts.spec.md`: Depends on, new ALR-B8, ALR-B9 and ALR-AC11
- `docs/specs/evaluation.spec.md`: Depends on, new EVAL-B36 and EVAL-AC37
- `docs/specs/agent-evaluation.spec.md`: AEV-B18, new AEV-AC28
- `docs/research/claude-haiku-5-5-prices.rsrch.md`: new
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`: sources, F23 to F25, conclusions 11 and 12, an open question

## Decisions

- U1: answered c, by the ruling.
- U2: answered a, by the ruling.
- U3: answered a, by the ruling.
- Criterion 8's "written in full as they stand there" is read as the ruling corrects it: the researcher writes an address in full with `https://` or `http://`, never makes one up or changes its path, and searches first when none was given (BRAIN-B29, BRAIN-B30). A trial refused an address without `https://` (research F24). The planning model's instructions do not change.
- A refused page read counts among the 3, by the ruling on U4; no counting of our own.
- No decision record: the record of the harness (`docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`) stands; the most a request can cost is still worked out before it is sent, now with its own model's price.

## Inferred behaviours

- BRAIN-B28: read, the researcher takes the answering model's object today (`src/homespeaker/brain/assistant.py`, lines 98-119 and 354-386) and the cache marker is set for every role (`src/homespeaker/brain/limits.py`, lines 389-393). Criterion 3 asks it for equal models; for different ones it rests on assumption A1 of the triage note
- BRAIN-B31: read, `src/homespeaker/brain/researcher_instructions.md` (line 5), sent at `src/homespeaker/brain/assistant.py` (lines 355-359); gap G12
- ALR-B8 and ALR-B9: read, `src/homespeaker/telegram/watch.py` (lines 239-246); gap G6 and the ruling on U1
- BSVC-B10: the intent of the triage note and gap G2; `docker-compose.yml` (line 416) passes the answering model's variable this way
- CFG-B17, its setup-guide part: gap G2 (criterion 1 asks only for `.env.example`); `docs/setup-guide.md` (lines 184-197)
- BLIM-B35, failed reads of any kind: research F23; criterion 8 speaks only of refused addresses

## Open questions

- Criterion 4 names the journal for a failed call too, while the journal holds no call without a reply (BREC-B1, BREC-B4, BREC-B10), and the task forbids changing `_finish` and `_settle`. Options: a) the journal keeps answered calls only, and a failed call's asked model is in the trace (BREC-B30); b) the journal also gets each failed call, with its model and zero counts, which needs changes to `service.py` that the task excludes. Until answered: a

## Left to the plan

- U5 (Detail), with the ruling: the largest estimate of a request decides its price tier. It is counted input + 10,000 per search + the page limit per page (`src/homespeaker/brain/limits.py`, lines 149-162; the read-again allowance is dollars, not tokens). Above 100,000 the whole request takes the long prices. Every estimate (request, closing after it, answering closing, own closing, summary) goes through that one function with its own token count.
- One price per run today (`limits.py`, lines 271-274; made at `assistant.py`, lines 337-343). The research role's estimates (`limits.py`, lines 366-409) need the researcher's price, while the answering closing and the summary keep the answering model's. `spent()` (lines 291-292) already prices each recorded call by the model it carries, so it is right once the recorder names the asked model.
- A request with web passes may report more input than its estimate (finding F6 of the Haiku note). An estimate of at most 100,000 with a reported count above it is summed at the long prices, above what was estimated. The plan says whether the read-again allowance (line 74) covers this for criterion 6, or what does.
- The recorder keeps only the start time of a request (`src/homespeaker/brain/recorder.py`, lines 73-81) and names the brain's model for answered and failed calls (lines 92-99 and 117-118). It has to note the asked model at the start, since a failed call has no reply. Only the model's name may change in this file.
- The check for a model without a price covers the brain's setting alone (`src/homespeaker/brain/service.py`, lines 248-249). That code serves messages, voice questions and background tasks, so checking both settings there fails all three, as BLIM-B22 says.
- The researcher's sub-agent takes a `model` key and inherits the main model without it. Its built-in summarizer is then on the researcher's model (research F25); by inference that request passes no limit middleware, as today, and comes only near the context window. The harness profile is per provider and applies to both models.
- With equal models the researcher's requests must stay as they are, so a second model object should differ from the first in the model's name only (BRAIN-AC3, BRAIN-AC20).
- `PRICES` keeps its shape: `telegram/` reads `.input`, `.output` and membership (`telegram/watch.py`, lines 239-246; `telegram/bot.py`, lines 23 and 278), which stay the short-prompt prices. A new price field needs a default (`limits.py`, line 274). Nothing in `telegram/` changes.
- Follow-up the code report lists (ruling on U1): the alert's sum should use `homespeaker.costs`.
- A report's results carry run totals only (`src/homespeaker/evaluation/interface.py`, lines 15-24; `evaluation/report.py`, lines 39-46; `agent_evaluation.py`, lines 66-67), so per-call counts have to reach the report, and old report files stay readable (EVAL-B32). `costs.py` imports `agent_evaluation` and `evaluation/report.py` (lines 11-12), so `report.py` importing `costs` would close a cycle.
- The files that carry the setting: `docker-compose.yml` (line 416), `.env.example` (lines 54-57), the table of `docs/setup-guide.md` (line 193, "not asked" without a price, holds for both settings) and the Unreleased list of `CHANGELOG.md`.
- Test traps: the BRAIN-AC3 test today sets the brain's model to `claude-haiku-5-5` (`tests/test_brain_agent.py`, line 108), the researcher's default, so it cannot tell the two apart; the fake's replies always name `claude-sonnet-5-6` (`tests/fake_claude_brain.py`, line 96), so the recorded model must not come from the reply; no refused page read is faked, only a refused search (lines 79-85).
- Last look: an empty `SPEAKER_RESEARCHER_MODEL` counts as not given (`src/homespeaker/settings.py`, lines 149-150); kept calls of a task keep their stored model (`brain/tasks.py`, lines 168-179); an existing install gets Haiku for research on upgrade with no change to `.env`; a brain model set to Haiku puts answering requests under BLIM-B37 too; if the API refused the request settings for the researcher's model, every research would fail (assumption A1).

## Reach

- `src/homespeaker/brain/assistant.py` (lines 98-142 and 337-386): makes the model, the limits' price and the researcher
- `src/homespeaker/brain/limits.py` (lines 149-189, 268-316 and 357-416): works out costs and spend
- `src/homespeaker/brain/service.py` (lines 248-249 and 427-446): the price check, and the reply that holds the calls
- `src/homespeaker/brain/tasks.py` (lines 168-179): stores each call of a task with its model
- `src/homespeaker/costs.py` (lines 21-48): prices every recorded call, for the limits
- `src/homespeaker/agent_evaluation.py` (lines 29-36 and 44-71): holds `PRICES` and sums a turn's tokens
- `src/homespeaker/evaluation/report.py` (lines 27-46 and 86-101): `Price` and the report's cost
- `src/homespeaker/evaluation/interface.py` (lines 15-24): what a run's result carries
- `src/homespeaker/evaluation/runner.py` (lines 12-49): hands results to the report
- `src/homespeaker/cli.py` (lines 141-148): passes the text agent's price to the evaluation
- `src/homespeaker/telegram/watch.py` (lines 239-246): the alert's own sum; unchanged
- `src/homespeaker/telegram/bot.py` (lines 23 and 278): reads `PRICES`; unchanged

## Reading list

- `docs/specs/brain.spec.md` (BRAIN-B1, BRAIN-B27 to BRAIN-B32, BRAIN-AC3, BRAIN-AC20 to BRAIN-AC24): each request's model and the researcher's instructions
- `docs/specs/settings.spec.md` (CFG-B2, CFG-B17, CFG-AC16): the setting and its documents
- `docs/specs/brain-service.spec.md` (BSVC-B10, BSVC-AC8): the setting in the service
- `docs/specs/brain-limits.spec.md` (BLIM-B6, BLIM-B22, BLIM-B35 to BLIM-B37, BLIM-AC9, BLIM-AC15, BLIM-AC21, BLIM-AC25 to BLIM-AC27): limits with two models
- `docs/specs/brain-records.spec.md` (BREC-B30, BREC-AC23): the model of each record
- `docs/specs/question-journal.spec.md` (JRN-B9, JRN-B16, JRN-B17, JRN-AC19): the sum and the long-prompt prices
- `docs/specs/owner-alerts.spec.md` (ALR-B8, ALR-B9, ALR-AC11): the alert's sum, unchanged code that needs proving
- `docs/specs/evaluation.spec.md` (EVAL-B32, EVAL-B36, EVAL-AC37): cost per call in a report
- `docs/specs/agent-evaluation.spec.md` (AEV-B18, AEV-AC28): the same for `homespeaker eval`
- `docs/research/claude-haiku-5-5-prices.rsrch.md` (F1 to F7): the two price tiers
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md` (F23 to F25): refused reads, address forms, the sub-agent's model
- `src/homespeaker/brain/assistant.py` (lines 98-142, 337-386): model, limits and researcher
- `src/homespeaker/brain/limits.py` (lines 43-76, 149-189, 268-316, 336-416): the estimates and the one price
- `src/homespeaker/brain/recorder.py` (lines 73-118): where a call gets its model's name
- `src/homespeaker/brain/service.py` (lines 240-277): the price check before a run
- `src/homespeaker/costs.py` (lines 1-48): the sum that needs the long prices
- `src/homespeaker/agent_evaluation.py` (lines 29-71): `PRICES` and the per-turn sum
- `src/homespeaker/evaluation/report.py` (lines 27-46, 86-101): `Price` and the report's cost
- `src/homespeaker/evaluation/interface.py` (lines 15-24): the totals a run carries
- `src/homespeaker/evaluation/runner.py` (lines 12-49): how results reach the report
- `src/homespeaker/cli.py` (lines 93-148): the price the eval command passes
- `src/homespeaker/brain/researcher_instructions.md` (lines 1-8): the text to change
- `src/homespeaker/settings.py` (lines 149-150, 178-180): where the setting goes
- `.env.example` (lines 54-57): where the setting is explained
- `docker-compose.yml` (lines 400-446): the brain's environment
- `docs/setup-guide.md` (lines 184-197): the smart agent's table
- `CHANGELOG.md` (lines 16-21): the Unreleased list
- `tests/test_brain_agent.py` (lines 104-144, 273-285): model names and researcher instructions asserted today
- `tests/fake_claude_brain.py` (lines 79-114): the fake API and how it tells roles apart
- `tests/test_brain_limits.py` (lines 194-228, 408-463): page uses, pinned cost figures and the spending bound
- `tests/test_brain_service.py` (lines 460-482): the reply for a model without a price
- `tests/test_brain_compose.py` (lines 52-77, 115-152): the service's environment
- `tests/test_costs.py` (lines 95-118): held prices and the sum
- `tests/test_telegram_watch.py` (lines 63-66, 145-164, 321-329): the alert's cost, to stay as it is
- `tests/test_eval_report.py` (lines 288-305): the report's cost
- `tests/test_agent_evaluation.py` (lines 472-486): the cost of an evaluation
- `tests/test_settings.py` (lines 82-115): defaults and `homespeaker config`
