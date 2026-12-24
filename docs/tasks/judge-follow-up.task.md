# The judge no longer blames answers for web pages it can't see, and can be measured on real answers

The first use of the judge on real reports showed a fault. Reports hold only titles and addresses of web pages, on purpose (BREC-B16). The judge read the missing text as an invented claim and called right answers "not grounded". Fix that. The owner also rates a second round of answers, some of which continue a conversation, and the check of the judge cannot hold that yet. Close the small gaps from the first task along the way. Change the specs first.

## Builds on

- `docs/specs/model-judge.spec.md`, `docs/specs/judge-check.spec.md`, `src/homespeaker/evaluation/judge*.py`, `evals/judge-cases.yaml`, `evals/rated-answers.yaml`.
- The answers of the second round are what the assistant really gave to test cases. They stay out of the repository, in a git-ignored file of the same form as `evals/rated-answers.yaml`. The run does not get them and does not need them. It never changes an answer, an id or a part of the first round.
- `src/homespeaker/unanswered/instructions.md` already has a rule for web results that hold titles and addresses only.

Files of this task: the judge's own files, their tests and case files, `evals/README.md`, `.env.example` and the model settings in `docs/setup-guide.md`. No prompt of an assistant changes. In `evaluation/{cases,report,runner,checks,interface}.py` change nothing.

## Decided

- **A web result without its text is a result not known**, for what the page said. An answer that rests on it is `unknown`, not `fail`. The rubric still fails what can be seen to be wrong: a claimed action that did not happen, a fact that contradicts a known result, a source named that no call returned.
- **Only the rubric `judge-grounded` changes.** The versions of `judge-helpful` and `judge-tone` stay as they are, because their agreement with the owner is measured.
- **Answers can be private too.** `evals/private/rated-answers.yaml` is read beside the public file when it exists.
- **Both rounds are measured together.** The part kept aside of round 1 was used once, for totals only, and nothing was tuned on it, so it still counts. A stored result belongs to the answers it was measured on: with other answers it is not shown as the result.
- **The spoken words are what is judged** where the report holds them apart from a longer written text.
- **A reason is optional** in a rating.
- **A wrong made-up case ends the command with code 1.** The code does this already; the spec says so too.

The run gets no rating and makes no paid call. The rated answers are no source for examples: every example in a rubric or a case is made up and differs from them. The repository is public: no real question, place of the home, rating or figure from ratings in any file, commit or test. Tests never touch the network. English only. Explain things for an owner who is learning Python and evals. `make check` has to pass at the end.

## Acceptance criteria

1. The `grounded` instructions say that a web search or a page read may show only titles and addresses, that this says nothing about what the page holds, and that an answer resting on such a page is `unknown`.
2. They still fail a claimed action that no call did, and a fact that contradicts a known result, also when a web result is among the calls.
3. `evals/judge-cases.yaml` has at least four new `grounded` cases: an answer resting on a page of which only title and address are known; one with such a page and a claimed action that did not happen; a fact from an earlier answer that does not change; and a changing fact, such as a departure, taken from an earlier answer. A case can hold earlier exchanges.
4. A rated answer can hold earlier exchanges and the time it was asked. The judge gets both.
5. When `evals/private/rated-answers.yaml` exists, its answers are measured together with the public ones. Without it, everything works as before. An id that stands in both files is refused with a message that names it. A test proves that git ignores the file.
6. A stored result of the part kept aside is shown only for the same answers, model and prompt version. With other answers, the part is judged anew and the older result is kept.
7. A rating without a reason is accepted, and a disagreement on it is listed without one.
8. For a run whose spoken words are known apart from the written text, the judge gets the spoken words and is told that they are spoken. For the suites of the chat it is told that the answer is written, and for a suite it does not know, that this is not known.
9. A judged report keeps the file mode it had.
10. A broken file of answers or cases gives a message about that file, without the hint about adding ratings.
11. `.env.example` and the setup guide name `SPEAKER_JUDGE_MODEL` with its default and what it is for.
12. The spec says that a made-up case judged wrong ends `judge-check` with code 1.
13. `evals/README.md` says, in a sentence or two, why the judge cannot check what a web page said.
