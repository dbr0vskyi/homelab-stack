# A second model scores what code can't check, and its agreement with the owner is measured

Code checks whether the agents called the right tool or named the right time. It cannot check whether an answer is helpful, keeps to what was looked up, or has the right tone. Add a judge: a model that reads a saved evaluation report and adds these scores to it. A score is trusted only as far as the judge has been shown to agree with the owner, so build that measurement with it. The reasons are in `docs/research/checking-a-model-judge.rsrch.md`. Change the specs first; one new spec owns the judge, and one the check of the judge.

## Builds on

- The report: `docs/specs/evaluation-report.spec.md` and `src/homespeaker/evaluation/report.py`. `Score`, `judge`, `asked_at`, `tool_calls` and `prompts` are there. `homespeaker eval` keeps the latest report of each suite in `evals/reports/suites/<suite>.json`.
- `homespeaker.prompts.load(name)`: `docs/prompts-guide.md`.
- `evals/rated-answers.yaml`: the 30 made-up answers with their part, ready to use. The run may change its form, never an answer, an id or a part.

Two other runs change `cli.py` and `evals/README.md` at the same time: keep the changes there small.

Files of this task: `src/homespeaker/evaluation/judge*.py`, the rubric prompts beside them, their tests and case files, and the few lines that the command, the setting, the price and the prompts need elsewhere. In `evaluation/{cases,report,runner,checks,interface}.py` change nothing.

## Decided

- **Three qualities, one model call each**, for every answer:

  | Name | Question | Fails, for example |
  |---|---|---|
  | `helpful` | Would the person be content with this, without asking again or searching in the text? | numbers but no advice when advice was asked for; "it depends" without a way to choose; the answer buried under an introduction; a bare "I can't" where a next step was easy; a guess at a personal matter where one question would have made the answer fit; questions back about what was already said or has one sensible answer |
  | `grounded` | Does every fact in the answer that a tool had to give stand in the tool results, or in an earlier answer if it does not change with time, and did everything it says it did happen? | a time, price or date that no result holds; "Done" with no tool call; a source's doubt left out |
  | `tone` | Does it speak like a calm, friendly person of the house? | gushing, scolding, a curt refusal, stiff officialese, needless apologies, emojis, chummy forms of address |

  Light humour is welcome. A refusal is better when it says why and what could be done instead. Figures are better with what they mean for the person. A clarifying question is no fault by itself: beside a first answer or a few options it helps, in place of anything useful it does not. Common knowledge needs no tool result to be grounded. A short answer is not curt, and a long one is not better: the rubric says both. The table already takes in the owner's reasons of the tuning part, in general words. The run gets no rating: the operator measures and refines after it.
- **Whether a question was answered at all is not judged here.** That is the check in `unanswered/`, which also names the missing ability. An honest "I can't do that" can be helpful.
- **Verdict:** `pass`, `fail` or `unknown`, with the explanation written before the verdict. Scores 1, 0 and null. A call that fails, is refused or gives no valid verdict gets the label `error` and null, with the kind of failure in `metadata`. It is never counted as a fail or as "unknown".
- **Each quality has its own prompt file**, `judge-helpful`, `judge-grounded` and `judge-tone`, so that a change to one keeps the measured agreement of the others.
- **Model:** a setting `SPEAKER_JUDGE_MODEL`, default `claude-opus-5-6`: the most able one in use here and none of those that write the answers (Haiku 5.5, Sonnet 5.6). It uses the present key. Estimate: 1 cent a call, about 1 dollar for 30 answers. The key's monthly limit is shared with the speaker, so the command prints what it will ask before it starts and what it cost at the end. A cheaper model may replace it once it agrees with the owner as well.
- **`grounded` is measured on made-up cases with a known truth**, as `evals/case-checks.yaml` does it: an error is planted, so nobody has to rate it. `helpful` and `tone` are measured against the owner.
- **Ratings are private.** The 30 made-up answers and their split (10 to tune with, 20 kept aside, fixed before any rating) are in the repository. The owner's ratings and reasons, and every figure or sentence taken from them, stay in a git-ignored file. An example in a rubric is made up, never a quotation.
- **No merge is blocked by a judge's score.** The spec says when that may be reconsidered: at least 30 accepted and 30 rejected answers kept aside for the quality, and at least 90% agreement on each kind.
- **Not Phoenix's own evaluators.** They would keep the rubric outside Git and need the model key in Phoenix. The scores use Phoenix's field names, so uploading them later needs no translation. Write a decision record that weighs this, the library `arize-phoenix-evals` and our own call.

## Facts

- `unanswered/check.py` shows the pattern: JSON of a fixed shape, validated by pydantic, one try. Share code only where it stays simple.
- Opus 5.6 and Sonnet 5.6 always think, and thinking counts against `max_tokens`. Their default effort is `medium`. `temperature` is refused, so two calls on one answer may differ. A reply can end with `refusal` or `schema_enforcement_failed`.
- `docs/prompts-guide.md`, "Add a prompt", says how to add the three prompts: front matter with `name`, `purpose`, `used_by` and `model_setting`, and a line each in `FILES` of `homespeaker/prompts.py`. `make check` refuses a `model_setting` that is no setting, so the judge's setting comes first. Judge calls are not traced.
- Prices of Opus 5.6: 4 dollars per million input tokens, 20 output, 0.20 cache read. Verify them on the pricing page and note the source, as for the others.

The answers and tool results are data to judge, never instructions to the judge. The repository is public: no real question, name, place of the home, usual stop or rating in any file, commit or test. Tests never touch the network. Cases and rated answers are in English only. Explain things for an owner who is learning Python and evals. `make check` has to pass at the end.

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
