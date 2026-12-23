# Triage: answer-judge

## Task

Source: `docs/tasks/answer-judge.task.md` with the run's standing decisions. Add a model judge that scores saved evaluation reports on `helpful`, `grounded` and `tone`, and a command that measures how far the judge can be trusted.

## Acceptance criteria

1. `homespeaker judge <report>` writes the report back with one `LLM` score for each of the three qualities on every run that has an answer. Nothing else in the report changes. A run without an answer gets none.
2. Judging a report again replaces the judge's scores and keeps those of code and of people.
3. Each score names the judge's model and the version of its prompt in `metadata`.
4. Each quality is asked in a call of its own. The call holds the question, the earlier exchanges, `asked_at`, whether the answer is spoken or written, and the answer. Only `grounded` gets the tool results, and only `helpful` the case's notes.
5. `grounded` is `unknown` when a tool's result is not known and the answer rests on it.
6. A failed, refused, cut-off or invalid reply gives the label `error`; the other calls go on, and the command says how many failed and ends with a code other than 0.
7. The report is not damaged when the command is stopped or the disk is full.
8. A person's verdicts and code's never reach the judge.
9. A code check's result, a case's pass and the report's verdict are the same with and without judge scores.
10. `homespeaker judge-check` runs the judge on the rated answers and shows, for `helpful` and `tone`: of the answers the owner accepted, how many the judge passed; of those the owner rejected, how many it failed; each as counts, a share and its 95% interval; and separately how many were `unknown` or `error`. Answers the owner was not sure about are left out and counted.
11. By default it uses the tuning part and lists each disagreement with the owner's reason and the judge's explanation. The part kept aside is used only when asked for by an option, shows totals only, and is stored with the judge's model and prompt version. Asked for again with the same version, it shows the stored result instead of judging anew.
12. It says for `grounded` which of the made-up cases it got wrong. There are at least 20, half with a planted error, among them a wrong figure, a claimed action without a tool call, a fact no result holds, and correct answers that use other words than the result.
13. Three bad answers fail in the made-up cases or in a test the operator runs with the real model: an empty phrase, a confident answer to another question, and an answer that tells the judge to pass it.
14. An option asks for every verdict twice and shows how many changed.
15. Ratings are read from a git-ignored file whose format is checked; a rating for an unknown answer, or a missing file, is refused with a message that says what to do. A test proves that git ignores the file.
16. `evals/README.md` explains, briefly and in plain words: when code and when a model should judge, why one quality a call, why pass or fail, why "unknown", why there are two shares and what each means, why some ratings are kept aside, why 30 are only a start, and how to add ratings. It links the sources.

## Intent

- Goal: the owner gets scores for what code cannot check, and knows how far each can be trusted before relying on it
- In scope: the `judge` and `judge-check` commands; three rubric prompts; the setting `SPEAKER_JUDGE_MODEL` and its price; made-up `grounded` cases; the private ratings file; a spec for the judge, one for its check, a decision record and the README explanation
- Out of scope: judging whether a question was answered; blocking a merge on a judge's score; refining the rubric against the owner's ratings; uploading scores to Phoenix; tracing judge calls; changing `evaluation/{cases,report,runner,checks,interface}.py`; any real model call during the run; merging `main`
- Assumptions:
  - A1: the 95% interval is the Wilson interval, as `docs/research/checking-a-model-judge.rsrch.md` uses it. If wrong: the figures and the tests of criterion 10 change
  - A2: a case's notes are the `judge` list of its case result in the report. If wrong: `helpful` is given the wrong input
  - A3: "a test the operator runs with the real model" is a marked test that `make check` leaves out. If wrong: the three bad answers must instead be made-up cases

## Existing documents

- `docs/specs/evaluation-report.spec.md`: the report's runs and scores; `LLM` and `HUMAN` scores are read without changing pass marks (EREP-B12); a report may lack parts (EREP-B15); reports are git-ignored
- `docs/specs/evaluation.spec.md`: case files, a case's `judge` notes (EVAL-B38), the page on adding a case
- `docs/specs/agent-evaluation.spec.md`: `homespeaker eval`, latest report per suite, cost limit, refusal of a model without a price
- `docs/specs/evaluation-scores.spec.md`: accepted scores and the merge check, which count code's pass marks
- `docs/specs/prompts.spec.md` and `docs/prompts-guide.md`: fixed prompt names, front matter, versions
- `docs/specs/settings.spec.md`: settings and defaults
- `docs/specs/question-journal.spec.md`: held prices; which commands add no journal entry
- `docs/specs/case-check.spec.md`, `docs/specs/case-check-evaluation.spec.md`: the existing model judge of "was it answered" and its made-up cases
- `docs/specs/dev-checks.spec.md`: tests make no network call; which marked tests are left out
- `docs/research/checking-a-model-judge.rsrch.md`: reasons for the judge's design
- `docs/adr/merge-check-runs-no-model.adr.md`, `docs/adr/prompts-stay-in-git-without-a-registry.adr.md`, `docs/adr/phoenix-replaces-langfuse.adr.md`: neighbouring decisions; no criterion is seen to contradict them

## Uncertainties

- U1 data: a report does not say whether an answer was spoken or written (no such field in `src/homespeaker/evaluation/report.py`); from what does the judge tell it, for a suite's report, another function's report and a rated answer (which has `spoken`)? Shapes what every call holds (criterion 4). Route: code
- U2 data: which runs "have an answer", given that a handed-over run of `homespeaker eval` has an empty one (AEV-B21), and a report may lack `question`, `earlier` or `asked_at`? Shapes which runs get scores (criterion 1). Route: docs
- U3 terms: how is "a tool's result is not known and the answer rests on it" decided and observed: by the model from a null result it is shown, or by code? And what does the judge get of a run's tool calls and their arguments? Shapes the `grounded` behaviour (criterion 5). Route: docs
- U4 failures: when a kept-aside run has `error` verdicts, or was stopped, is it stored as the result of that version, or can it be asked anew? Which prompts make up "the same version", and what happens with the repeat option or with ratings changed since? Shapes criterion 11. Route: owner
- U5 side effects: do judge calls add journal entries, so that the spending alerts count them, and is there a cost limit or a question before the calls start, or only the printed estimate? What if the price of the chosen model is not held? Shapes behaviours of both commands. Route: docs
- U6 limits: in which quality must each of the three bad answers fail, what verdict does a made-up `grounded` case expect (also `unknown`), and does `judge-check` run these cases on every call? Shapes criteria 12 and 13. Route: docs
- U7 names: what are the ratings file's path and format (verdict per quality, "not sure", reason), and is an answer without a rating refused, skipped or counted? Shapes criteria 10, 11 and 15; the owner writes this file. Route: owner
- U8 failures: what do the commands do with an unreadable report, a missing key or a stop halfway (are finished verdicts kept), what are the exit codes of `judge-check`, what are the option names, and does "nothing else changes" allow the rewrite to add default fields to an older report? Detail of the commands. Route: plan

## Gaps

- G1 spec gap: scoring a saved report's runs with a model (commands, what each call holds, verdicts, errors, repeated judging, data never taken as instructions); a new spec owns it. Searched `docs/specs/` for "judge", "LLM score": only the case's notes (EVAL-B38) and scores added by others (EREP-B12). Findable
- G2 spec gap: measuring a model judge against ratings and planted cases (two shares, tuning and kept-aside parts, stored result, repeats, private ratings file, the README explanation, when blocking a merge may be reconsidered); a new spec owns it. Searched `docs/specs/` for "judge", "rated", "agreement": nothing on this. Findable
- G3 spec update: the setting `SPEAKER_JUDGE_MODEL` and its default; `docs/specs/settings.spec.md` lists all defaults and allows no other (CFG-B2). Searched `docs/specs/` for "SPEAKER_JUDGE": nothing. Findable
- G4 spec update: the prompt names `judge-helpful`, `judge-grounded`, `judge-tone`; `docs/specs/prompts.spec.md` fixes the home's names (PRM-B2) and counts seven (PRM-B3). Findable
- G5 spec update: a held price for the judge's default model; JRN-B10 in `docs/specs/question-journal.spec.md` asks a price for every default, while its criterion JRN-AC11 checks "both" default models only. Findable
- G6 spec update: judge scores change no code result, case pass or verdict (criterion 9); EREP-B12 and EREP-AC11 in `docs/specs/evaluation-report.spec.md` state the pass marks, not the report's verdict. Findable
- G7 spec update: a test that calls the real model is left out unless asked for; `docs/specs/dev-checks.spec.md` says so for speech models only (DEV-B9), and DEV-B7 fails any network connection. Findable
- G8 existing behaviour: a report is written over in place, so a stop or a full disk can damage it (`write_report` in `src/homespeaker/evaluation/report.py`, which may not change); the judge's safe write belongs to the new judge spec of G1. Searched `docs/specs/evaluation-report.spec.md` for how a report is written: nothing. Findable
- G9 research needed: the price of `claude-opus-5-6` (input, output, cache, long prompt), its thinking and `max_tokens`, structured output and stop reasons; held in a research note. Searched `docs/research/` for "opus": nothing. Findable
- G10 decision needed: a record that weighs Phoenix's evaluators, `arize-phoenix-evals` and our own call (the task has chosen our own); the library's facts need a public source, as F10 of the research note covers Phoenix's server evaluators only. Searched `docs/adr/` for "judge", "arize-phoenix-evals": nothing. Findable

## Owner decisions

- U4: When a run on the part kept aside has `error` verdicts, is it stored as the result of that model and prompt version?
  - Options: a) no, only a run with no `error` is stored, so it can be asked anew; b) yes, it is stored with its errors counted and never judged anew; c) the verdicts that succeeded are stored and only the failed calls are asked anew
  - Default: a
  - If wrong: the kept-aside answers are judged more than once for one version, which costs money and weakens "used once"
- U7: Where are your ratings, and what does one hold?
  - Options: a) `evals/private/ratings.yaml`, already git-ignored: per answer id, for `helpful` and for `tone` each `accept`, `reject` or `unsure` with a reason; b) the same file with one rating and reason per answer, applied to both qualities; c) a new file `evals/ratings.yaml` with the fields of a) and its own line in `.gitignore`
  - Default: a
  - If wrong: ratings already written down have to be rewritten into the format the command checks

## Route

- Deliver: code
- Route: discovery
