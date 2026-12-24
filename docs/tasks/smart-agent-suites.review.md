# Review: smart-agent-suites

## Findings

1. `README.md:61` cannot be met: criterion 10 asks the README to give the measured cost of one full run of each suite, and all four rows say `not measured`. A measurement is a paid run against the real Claude API, which needs a real `ANTHROPIC_API_KEY` and the owner's money; this workspace holds no `.env` and the tests never touch the network. BEV-B31 in `docs/specs/brain-evaluation.spec.md` accepts "not measured", which is weaker than the criterion.
2. `src/homespeaker/brain/assistant.py:341` not blocking: the lone researcher's report goes through `_answer`, which raises `NoAnswerError` for any stop reason but `end_turn`. In service a researcher reply that is cut off (`max_tokens`) still reaches the answering model as its report, while the `researcher` suite gives a failed run with no answer.
3. `src/homespeaker/evaluation/fingerprints.py:23` not blocking: the cases fingerprint dumps every field, so the new fields `reminders`, `tasks`, `report` and `part` change it for the `voice-agent` and `misheard` suites although their case files are unchanged. A score accepted before this change (for example on an open branch) reads as stale in `eval-check`. The workspace holds no score file.
4. `src/homespeaker/cli.py:665` not blocking: the help of `eval` still says "measure the text agent on a suite of cases", though it now measures the smart agent too.
5. `src/homespeaker/cli.py:261` not blocking: for a suite of the smart agent the message names only the suite's prompts, but measuring `chat` or `background` also reads `researcher`. A decoding error in that file, whose text holds no path, is then blamed on the suite's own prompts.

## Examined


1. `src/homespeaker/brain/evaluation.py:171` each of the four parts calls `Assistant.run`, `run_task` or `run_research` with the service's model, prompts, limits and time, and `cli.py` passes the run to the shared `run_cases` report
2. `tests/test_brain_agent.py:349` compares the whole request bodies of a text message, a background task and a voice question; the new `Assistant` options default to the service's sources and researcher
3. `src/homespeaker/brain/evaluation.py:127` the data folder is replaced by the run's temporary one, departures and weather are the fixed ones, and no service, journal, outbox, bot or trace is called
4. `src/homespeaker/evaluation/checks.py:211` `reminder` with a time or a range and a text, `reminder_count`, and at line 231 the started, cancelled and left task kinds
5. `src/homespeaker/evaluation/runner.py:48` a case's reminders, tasks and report are given to each run, and a case without a report gets the sentence that nothing was found (`brain/evaluation.py:155`)
6. `src/homespeaker/brain/evaluation.py:125` memory, reminders and tasks are made anew in a temporary folder for every run; `tests/test_brain_evaluation.py:616` shows that the folder is removed
7. `src/homespeaker/brain/assistant.py:411` the stand-in takes the researcher's place in the text graph, so no web tool is declared; `researcher_asked` is judged in `evaluation/checks.py`
8. `src/homespeaker/brain/evaluation.py:403` `spoken_length` and `spoken_plain` are added for the voice part, and `part: spoken` reads the spoken part alone
9. `src/homespeaker/evaluation/runner.py:151` every case file that names a suite gets `no_markdown` and `finished` on the answer and the spoken part
10. `README.md:61` each row says `not measured`, so the measured cost is missing (finding 1); `evaluation/report.py` counts searches and cached input per call as `costs.py` does
11. `tests/test_brain_suites.py:142` fails for a prompt of the package that no suite names, `answer-check` apart
12. `tests/test_brain_suites.py:102` counts 23, 3, 5 and 5 cases, the 12 must-pass ids, and a `judge` note and an expectation on each
13. `tests/test_eval_scores.py:236` a report with a run whose model could not be asked is refused, also as a first score and with a reason, with a message to evaluate again
14. `tests/test_brain_suites.py:72` every case of the four suites runs against the fake model, and any run error fails the test
