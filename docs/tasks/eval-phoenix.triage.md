# Triage: eval-phoenix

## Task

Source: `docs/tasks/eval-phoenix.task.md` with the run's standing decisions. A saved evaluation report is sent to Phoenix, the cases as a dataset and the result as an experiment, so that two prompt versions can be compared there.

Standing decisions, which bind every later step and change no criterion:

1. No change in `src/homespeaker/brain/`, `src/homespeaker/unanswered/` or `evals/*.yaml`. `src/homespeaker/tracing.py` changes only if a criterion needs the body of Phoenix's answer, and then only for a small sender that both share; what is sent as a trace stays as it is.
2. Changes in `src/homespeaker/cli.py` and `evals/README.md` stay small (two other tasks change these files). New code goes into modules of its own.
3. No request to the real Phoenix and no real model call. Tests use a fake Phoenix. A local Phoenix 23.2.0, reachable from this computer alone and removed afterwards, is allowed for a trial by hand; no test depends on it.
4. The Phoenix key is never printed or logged. No address, device name or tailnet name in the repository, a commit message or a report; examples use `localhost` or an `.example` host.
5. `main` is not merged during the run.
6. This note lists at most 20 items.
7. The score files in `evals/scores/`, the merge check and the shape of the report stay as they are. A further report field, only if a criterion needs it, is optional, and an earlier report still loads.

Facts the task states from a trial of Phoenix 23.2.0 (dataset upload, example ids with metadata, experiments, runs, evaluations) are in the task file and are the starting point for the source questions below.

## Acceptance criteria

1. One command sends a saved report of a suite to Phoenix.
2. An option of `homespeaker eval` does the same after the report is written.
3. The dataset has the suite's name and one example for each case, with the question, the earlier exchanges, what is expected and the case's id.
4. A second report of unchanged cases adds no example and no dataset.
5. A changed, added or removed case changes the dataset accordingly, and earlier experiments keep their results.
6. Each report is one experiment. Its name says the suite and the prompt versions, and its metadata holds the prompts' fingerprints, the models, the cost and the share of cases passed.
7. Every run of every case is there with its answer, its time and its error, if any.
8. Every score of a run is there with its name, kind, score, label, explanation and metadata, also one without a score.
9. Scores of a judge that are added to a report later reach the same experiment when the report is sent again, and nothing is there twice.
10. Without `PHOENIX_API_KEY`, or when Phoenix refuses or can't be reached, the command says so in one line without the key. The report and the verdict of `homespeaker eval` stay as they are.
11. Only suites of the repository, whose cases are made up, can be sent.
12. `evals/README.md` explains what a dataset and an experiment are, where to find them in Phoenix and how to compare two prompt versions there.

## Intent

- Goal: the owner reads evaluation results beside the traces in Phoenix and compares runs of two prompt versions side by side
- In scope: a command and an option of `homespeaker eval` that send a report; the dataset, the experiment, its runs and scores; refusal and failure messages; the explanation in `evals/README.md`
- Out of scope: Phoenix's own evaluators and prompt store; the traces and what they hold; the settings of the `phoenix` service; building a judge; reading cases or scores from Phoenix into the repository; any change to the accepted scores or the merge check; case files of the check of unanswered questions
- Assumptions:
  - A1: "nothing is read back" means that no case, score or verdict comes from Phoenix; reading ids from Phoenix in order to send without duplicates is allowed. If wrong: ids must be kept or derived on this computer and the sending is designed differently
  - A2: a run's "time" is how long it took (the report's `seconds`), not the moment it was made. If wrong: the report needs a further field with each run's start
  - A3: a "prompt version" in an experiment's name is the version of PRM-B6, the start of the prompt's fingerprint in the report. If wrong: the name is built from something else
  - A4: an experiment's runs need no link to the traces of the evaluation. If wrong: the report needs a trace id for each run
  - A5: the weekly deletion of traces (TRC-B16) removes no experiment (the task read this in Phoenix's source and did not try it). If wrong: comparisons older than 30 days are lost

## Existing documents

- `docs/specs/evaluation-report.spec.md`: what a report holds: suite, prompt fingerprints, models, cases fingerprint, date, each run's question, earlier exchanges, answer, error, seconds and scores (EREP-B1 to EREP-B14), scores added by others (EREP-B12), older reports (EREP-B15). A report holds no expectations of a case
- `docs/specs/agent-evaluation.spec.md`: `homespeaker eval`, its suites (AEV-B1, AEV-B26, AEV-B28), where reports are written (AEV-B7, AEV-B38), the exit code (AEV-B10)
- `docs/specs/evaluation.spec.md`: the case file, expectations, suites, runs per case and further runs (EVAL-B14, EVAL-B39), the cost limit
- `docs/specs/evaluation-scores.spec.md`: accepted scores and the merge check; says nothing about Phoenix
- `docs/specs/text-agent.spec.md`: how a trace is sent: key, wait limit, only `PHOENIX_URL`, no redirect (AGT-B15, AGT-B25, AGT-B49, AGT-B50); states this for traces only
- `docs/specs/trace-store.spec.md`: the `phoenix` service, its key, deletion of old traces and storage limit (TRC-B14, TRC-B16, TRC-B17); nothing about datasets or experiments
- `docs/specs/settings.spec.md`: `PHOENIX_URL`, `PHOENIX_API_KEY` and hiding of secrets (CFG-B2, CFG-B5)
- `docs/specs/prompts.spec.md`: a prompt's version and fingerprint (PRM-B6, PRM-B7)
- `docs/adr/phoenix-replaces-langfuse.adr.md`: Phoenix 23.2.0 on the Pi; no criterion contradicts it
- `docs/adr/prompts-stay-in-git-without-a-registry.adr.md`: prompts stay in Git; no criterion contradicts it

## Uncertainties

- U1 data: the dataset needs what each case expects, and a report does not hold it, so it must come from somewhere else than the saved report (the suite's case file as it is at sending time, unless the report gains a field). What happens with a report whose cases differ from the file now? Shapes criteria 3, 5 and 9. Route: owner
- U2 scope: what makes a suite one "of the repository, whose cases are made up": being read from `evals/`, being tracked by git, or being one of the named suites; and is a report that only claims such a suite's name refused? Shapes criterion 11. Route: owner
- U3 life cycle: what makes a second sending the same report, so the same experiment, when a report carries a date but no id of its own, and two evaluations of one day can have equal suite, prompts and models? How is that experiment found again? Shapes criteria 6 and 9 and whether the report needs an optional field. Route: code
- U4 data: a run can hold two scores of one name (two `contains` expectations, EREP-B10). Does Phoenix keep both as evaluations of one run, or does the later replace the earlier? The same for a resent score of a given name and kind. Shapes criteria 8 and 9. Route: source
- U5 failures: when a sending breaks off part way (Phoenix unreachable, refusing, or full), what is left there, and does sending again complete the experiment without a second dataset, experiment, run or score? What does Phoenix answer to a run or evaluation that it already holds? Shapes criteria 9 and 10. Route: source
- U6 life cycle: how does an `update` upload treat a changed and a removed case, do earlier experiments stay tied to the earlier dataset version, can two experiments on different versions still be compared, and does sending an older report move the dataset back to older cases? Shapes criteria 4 and 5. Route: source
- U7 data: cases of one suite run different numbers of times and an experiment has one `repetitions`. Which number is sent, and how does Phoenix show a case with fewer runs, or none after a stop at the cost limit? Shapes criterion 7. Route: source
- U8 names: what is the command called and what does it take: a suite's name (its latest report, as `eval-accept`), a path to any saved report, or both? And what is the option of `eval` called? Shapes criteria 1 and 2. Route: docs
- U9 data: Phoenix takes a run's `start_time` and `end_time`, and the report holds its duration and the report's date only, with no duration for a run that raised. Which times are sent? Detail of criterion 7. Route: plan
- U10 failures: the exit code of the sending command when nothing or only a part was sent, and how long it waits for each request. Detail of criterion 10. Route: plan
- U11 limits: an older report without `suite`, prompts, fingerprints or cost, and a report of an evaluation that stopped at its limit: which are sent, and what stands for a missing value? Detail of criteria 6 and 11. Route: plan

## Gaps

- G1 spec gap: sending a saved report to Phoenix, by a command of its own and by an option of `homespeaker eval` after the report is written (criteria 1, 2). No spec owns results in Phoenix yet; the option belongs beside AEV-B7 and AEV-B9 of `docs/specs/agent-evaluation.spec.md`. Searched `docs/specs/` for "dataset", "experiment": nothing. Findable
- G2 spec gap: a suite's dataset: its name, one example for each case with its content, and how it follows changed, added and removed cases while earlier experiments stay (criteria 3, 4, 5). No spec owns it yet. Same search: nothing. Findable
- G3 spec gap: a report as an experiment: its name, its metadata and every run with answer, time and error (criteria 6, 7). No spec owns it yet; the report's content is owned by `docs/specs/evaluation-report.spec.md`. Same search: nothing. Findable
- G4 spec gap: every score of a run in the experiment, and sending a report again with added scores without anything twice (criteria 8, 9). No spec owns it yet; EREP-B12 covers only reading added scores. Same search: nothing. Findable
- G5 spec gap: a missing key, a refusing or unreachable Phoenix said in one line without the key, with the report and the verdict unchanged (criterion 10). No spec owns it yet; AGT-B18, AGT-B19 and AGT-B47 of `docs/specs/text-agent.spec.md` cover traces, silently and at DEBUG. Findable
- G6 spec gap: which suites may be sent (criterion 11). No spec owns it yet. Searched `docs/specs/` for "Phoenix": no rule on what besides traces is sent. Findable
- G7 spec gap: `evals/README.md` explains datasets, experiments, where they are and how to compare two prompt versions (criterion 12). Searched `docs/specs/` for "dataset", "experiment": nothing; AEV-B25 and PRM-B18 cover other pages or parts. Findable
- G8 spec update: what leaves the program for Phoenix goes to the host of `PHOENIX_URL` alone, with no redirect or proxy, waits for a limited time and has keys masked. `docs/specs/text-agent.spec.md` owns the mechanism and states AGT-B25, AGT-B49 and AGT-B50 for traces only; the code is `src/homespeaker/tracing.py` (`post_once` returns no body, `_build_spans` masks each text with `redact`). The new sending must hold the same. Findable

## Owner decisions

- U1: A report does not hold what its cases expect. May a report be sent after its suite's case file has changed?
  - Options: a) no: expectations are read from the case file, and a report whose cases fingerprint differs from the file's is refused with one line; b) yes: reports gain an optional field with the expectations and are sent as they were measured, a report without it being refused when the file has changed
  - Default: a
  - If wrong: an older report, also one with judge scores added later, cannot be sent after a case changed, until the sending is extended
- U2: Which suites may be sent to Phoenix?
  - Options: a) every suite that `homespeaker eval` reads from `evals/`, if the report's cases match its file; b) only those whose case file is committed to git without local changes; c) only `voice-agent` and `misheard`
  - Default: a
  - If wrong: a case file that someone put into `evals/` without committing it, with real questions in it, can be sent to Phoenix, where it stays until deleted by hand

## Route

- Deliver: code
- Route: discovery
