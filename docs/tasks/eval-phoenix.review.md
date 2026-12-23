# Review: eval-phoenix

## Findings

1. `evals/README.md:292` not blocking: the page says sending needs the settings `PHOENIX_URL` and `PHOENIX_API_KEY`, but `PHOENIX_URL` has a default and `.env.example:62` says to leave it empty for this stack. A reader who follows the page may set it, and that value also applies to the gateway and the smart agent, which reach Phoenix at other addresses. Say that only the key has to be set.
2. `src/homespeaker/cli.py:284` not blocking: `eval-send` exits 1 when Phoenix does not take the report, 2 when nothing may be sent and 0 on success, and the tests assert these codes (`tests/test_evaluation_in_phoenix.py:965`). No behaviour or criterion of `docs/specs/evaluation-in-phoenix.spec.md` states the exit code of this command.
3. `tests/test_evaluation_in_phoenix.py:1019` not blocking: `eval --send` is tested with a refused key and an edited case file, but not without `PHOENIX_API_KEY` or with an unreachable Phoenix, which criterion 10 names for the report and verdict of `homespeaker eval`. The code takes the same path for them.
4. `docs/research/phoenix-datasets-and-experiments.rsrch.md:83` not blocking: the tests of the sending run against a fake built from this note, and the note says nothing was run against a Phoenix for F3 (the two ids of an example), F6 (runs) and F7 (evaluations). Criteria 5 to 9 rest on these readings of the source. One sending, then a second with an added score that has no value, against the local Phoenix would confirm them.

## Examined


1. `src/homespeaker/cli.py:288` `eval-send` loads the settings, takes the suite's latest report or the one after `--report` and sends it; `tests/test_evaluation_in_phoenix.py:895` runs both
2. `src/homespeaker/cli.py:247` `eval --send` sends the suite's report after it is written, and nothing when it was not written; `tests/test_evaluation_in_phoenix.py:1020` and `:1055`
3. `src/homespeaker/evaluation_in_phoenix.py:202` the upload names the dataset for the suite and gives each case of the file its question, earlier exchanges, expectations and id; `tests/test_evaluation_in_phoenix.py:237`, also for a case with no run
4. `src/homespeaker/evaluation_in_phoenix.py:202` the upload is an `update` with the case ids as example ids and content from the case file alone; `tests/test_evaluation_in_phoenix.py:270`, against the fake
5. `tests/test_evaluation_in_phoenix.py:285` a changed, a removed and an added case change the dataset, and the earlier experiment stays equal in the fake; what real Phoenix keeps rests on F2 and F5 of the research note
6. `src/homespeaker/evaluation_in_phoenix.py:254` one experiment for each report that differs in more than added scores, named with the suite and 12 digits of each prompt's fingerprint, with prompts, models, cost and share passed in its metadata; `tests/test_evaluation_in_phoenix.py:507`, `:563` and `:579`
7. `src/homespeaker/evaluation_in_phoenix.py:303` every run of every case is posted on its example with number, answer, start and end from its seconds, and its error; `tests/test_evaluation_in_phoenix.py:643`
8. `src/homespeaker/evaluation_in_phoenix.py:332` every score is posted with a name of its own, kind, score, label, explanation and metadata, with an empty result when it has no value; `tests/test_evaluation_in_phoenix.py:690` and `:736`
9. `src/homespeaker/evaluation_in_phoenix.py:236` the identity of a report leaves out `LLM` and `HUMAN` scores, held runs are not posted again and evaluations are sent again by name; `tests/test_evaluation_in_phoenix.py:521`, `:771` and `:813`
10. `src/homespeaker/cli.py:276` a missing key and a failed request each give one line in fixed words, and `eval` ignores the result of the sending; `tests/test_evaluation_in_phoenix.py:409`, `:965` and `:1020`
11. `src/homespeaker/evaluation_in_phoenix.py:154` only a suite found in `evals/` whose case file git tracks is sent, and only a report with the fingerprint of its cases; `tests/test_evaluation_in_phoenix.py:327`, `:914` and `:1137`
12. `evals/README.md:287` the section explains dataset and experiment, names where Phoenix shows them and gives the steps to compare two prompt versions
