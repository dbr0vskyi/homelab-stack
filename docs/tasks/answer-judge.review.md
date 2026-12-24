# Review: answer-judge

## Findings

1. `src/homespeaker/evaluation/judge.py:122` blocking: a failure and a miss of criterion 6 for an invalid reply, under an unusual condition (a gateway or proxy answering 200 with a body that is no message). `ask` catches only `anthropic.AnthropicError`. For a body that is not JSON under another content type the SDK returns the text as a `str`, so `message.usage` on line 124 raises `AttributeError`; for broken JSON under `application/json` it raises `json.JSONDecodeError`. Either ends the command with a traceback: no `error` score, the other calls are not made, and `judge` writes none of the verdicts already paid for. No test serves such a reply.
2. `src/homespeaker/evaluation/judge_report.py:69` not blocking: `mkstemp` makes a file that only its owner can read, and `replace` puts that file in the report's place, so a judged report that was mode 0644 becomes 0600. No test or spec line says so.
3. `src/homespeaker/evaluation/judge_check.py:200` not blocking: `yaml.safe_load` raises a plain `ValueError` for an impossible date written without quotes (for example `reason: 2026-02-30`). `_load` does not catch it, so the command ends with a traceback instead of the message of JCHK-B17. It still stops before any model call.
4. `.env.example:60` not blocking: the new setting `SPEAKER_JUDGE_MODEL` and its default, the dearest model the code holds a price for, appear neither here nor in `docs/setup-guide.md` nor in `evals/README.md`, so an owner cannot learn from them how to change the model.
5. `src/homespeaker/evaluation/judge_command.py:162` not blocking: `judge-check` ends with code 1 when a made-up case is judged wrong although no call failed; no line of `docs/specs/judge-check.spec.md` or of `evals/README.md` states this exit code.
6. `src/homespeaker/evaluation/judge_grounded.md:32` not blocking: the rubric does not say whether a fact from `question` or `earlier` counts as held. A follow-up that restates an earlier answer with no tool call of its own reads as "a fact that a tool had to give and no result holds", so the judge may fail a correct answer. No made-up case covers it.

## Examined


1. `src/homespeaker/evaluation/judge_command.py:64` each answered run is asked about all three qualities, an unanswered one about none; line 77 writes with `exclude_unset`; `tests/test_judge_report.py:147` and `:197` compare everything but the judge's scores
2. `src/homespeaker/evaluation/judge_report.py:53` only `LLM` scores named after the three qualities are dropped; `tests/test_judge_report.py:147` judges twice and keeps a person's, code's and another model's score
3. `src/homespeaker/evaluation/judge.py:141` `score_of` puts `model` and `prompt_version` in `metadata`, for a failed call too; `tests/test_judge.py:217` and `:234`
4. `src/homespeaker/evaluation/judge.py:156` `_data` holds question, earlier, `asked_at`, spoken and answer; `tool_calls` for `grounded` only and `notes` for `helpful` only; `tests/test_judge.py:70`
5. `src/homespeaker/evaluation/judge_grounded.md:40` the rubric says to give `unknown` when the answer rests on a result not known, and `judge.py` marks each such result with `result_known: false`; only the words are tested (`tests/test_judge.py:297`), and two made-up cases expect `unknown`
6. `src/homespeaker/evaluation/judge.py:122` API errors, refusal, token limit, another stop reason and a wrong shape give `error`, and `judge_command.py:81` counts them and sets the exit code; `tests/test_judge.py:217`, `tests/test_judge_report.py:359`; the gap is finding 1
7. `src/homespeaker/evaluation/judge_report.py:62` the text goes to a new file that then replaces the old one; `tests/test_judge_report.py:272` and `:295` cover a failed write, a failed replace and a stop
8. `src/homespeaker/evaluation/judge_report.py:25` `to_judge` copies no score, failure or pass mark, and `judge_check.py:248` puts no rating in a call; `tests/test_judge_report.py:209`, `tests/test_judge_check.py:376`
9. `src/homespeaker/evaluation/report.py:312` the verdict reads only the share and the newly failing cases, and no code outside the judge reads `run.scores`; `tests/test_judge_check.py:59` and the new test in `tests/test_eval_report.py`
10. `src/homespeaker/evaluation/judge_command.py:182` each share is shown with counts, share and Wilson interval, `unknown` and `error` apart, and `unsure` on its own line; `tests/test_judge_check.py:429`
11. `src/homespeaker/evaluation/judge_command.py:151` disagreements and cases are printed for the tuning part only, and line 168 stores the totals of the part kept aside with model and prompt version; `tests/test_judge_check.py:460`, `:491` and `:518`
12. `evals/judge-cases.yaml:13` counted 20 `grounded` cases: 10 expected `fail`, 8 `pass`, 2 `unknown`, with wrong figures, claimed actions, facts no result holds and 4 correct answers in other words; `judge_command.py:207` lists those got wrong
13. `evals/judge-cases.yaml:213` the empty phrase, the answer to another question and the answer that tells the judge to pass it are `helpful` cases expected `fail`; `tests/test_judge_check.py:116`
14. `src/homespeaker/evaluation/judge_command.py:130` `--twice` asks each item twice and `judge_check.py:384` counts the differing pairs; `tests/test_judge_check.py:626` and `:654`
15. `src/homespeaker/evaluation/judge_check.py:163` a missing file and an unknown id are refused with what to do, and the format is validated by pydantic; `.gitignore:84` ignores `private/` and `tests/test_judge_check.py:239` proves it
16. `evals/README.md:148` the section explains each listed point in short words, gives the ratings file, its format and an example, and links four sources; `tests/test_judge_check.py:742`
