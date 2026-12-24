# Review: judge-follow-up

## Findings

1. `docs/specs/model-judge.spec.md:127` not blocking: JUDGE-B16 still says to fail a fact that a tool had to give and that neither a result nor an earlier exchange holds, with no exception for a page shown without its words, while JUDGE-B35 says `unknown` for that case and names only JUDGE-B36 and JUDGE-B37 as overriding it. The rubric settles this (`judge_grounded.md`, "Web pages"), but the two spec lines disagree.
2. `evals/README.md:209` not blocking: criterion 13 asks for the reason in a sentence or two and the paragraph has three. Its last sentence, that an answer resting on such a page is `unknown`, also leaves out that a claimed action, a contradicted result or an unreturned source still fails it (JUDGE-B36).
3. `src/homespeaker/evaluation/judge_helpful.md:16` not blocking: the judge now gets `spoken: false` for chat and background answers, but this rubric and `judge_tone.md:16` explain only `true`. Only `judge_grounded.md` says that `false` means the person reads the answer.
4. `tests/test_judge.py:409` not blocking: the comment says that a failure must not print a private text, but this holds only for the assertion. If the private answers file is broken, `load_answers` raises a `CheckFileError` chained from the YAML or pydantic error, and pytest prints that cause, which can quote the private line or input value.

## Examined


1. `src/homespeaker/evaluation/judge_grounded.md:48` says that a web search or a page read may show only titles and addresses, that this says nothing about what the page holds, and that an answer resting on such a page is `unknown`; `tests/test_judge.py:331` looks for the three phrases.
2. `src/homespeaker/evaluation/judge_grounded.md:50` keeps a claimed action, a contradicted result and an unreturned source as `fail` beside an unknown page, and line 52 keeps the other rules for other facts; `tests/test_judge.py:350` looks for the phrases.
3. `evals/judge-cases.yaml:214` starts the four new cases (page unknown, page with claim, lasting and changing earlier fact); `tests/test_judge_check.py:116` checks their kinds and verdicts, and `case_items` passes `earlier` on (`judge_check.py:321`).
4. `src/homespeaker/evaluation/judge_check.py:296` builds the call with `earlier` and `asked_at` of the rated answer; `tests/test_judge_check.py:579` checks that both reach the calls.
5. `src/homespeaker/evaluation/judge_check.py:169` appends the private answers when the file exists and refuses an id found in both, naming it; `tests/test_judge_check.py:610`, `:640` and `:297` (git ignores the file, through `private/` in `.gitignore`).
6. `src/homespeaker/evaluation/judge_check.py:502` matches quality, model, prompt version and fingerprint of the answers, and `store_text` keeps the older results; `tests/test_judge_check.py:910` and `:935`.
7. `src/homespeaker/evaluation/judge_check.py:90` makes the reason optional and `judge_command.py:207` prints the line only when there is one; `tests/test_judge_check.py:221` and `:563`.
8. `src/homespeaker/evaluation/judge_report.py:39` takes the spoken part as spoken, else says spoken for `voice-agent`, written for `chat-agent` or `background-task` and not known otherwise; `tests/test_judge_report.py:272`, `:291` and `:309`. The suites' `prompts` in `evals/*.yaml` match these names.
9. `src/homespeaker/evaluation/judge_report.py:89` copies the old file's mode to the new file before the replace; `tests/test_judge_report.py:323` covers 0644 and 0600.
10. `src/homespeaker/evaluation/judge_check.py:227` adds the hint only where one is passed, which is for the ratings file alone; `tests/test_judge_check.py:679`.
11. `docs/setup-guide.md:67` names `SPEAKER_JUDGE_MODEL`, its default and its use, as `.env.example:63` does with its comment above; `tests/test_settings.py:194`.
12. `docs/specs/judge-check.spec.md:249` says that a failed call or a made-up case without its expected verdict ends the run with code 1; `judge_command.py:167` does so and `tests/test_judge_check.py:484` covers it.
13. `evals/README.md:209` says that a report holds only the title and address of a web page and none of its words; `tests/test_judge_check.py:1150`.
