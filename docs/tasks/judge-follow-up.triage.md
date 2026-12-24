# Triage: judge-follow-up

## Task

`docs/tasks/judge-follow-up.task.md`: the judge must stop calling an answer "not grounded" because a report holds only titles and addresses of web pages, the judge check must take a second, private round of rated answers, some continuing a conversation, and small gaps of the first task are closed. Specs change first.

Standing decisions of this run, which change no criterion:

- No real model call with the project's key, in tests or to try something out. The operator measures after the run. No figure of agreement or cost is made up in its place.
- The run gets no rating, stored result or second-round answer and looks for none in another folder. Tests use invented ones, marked as such.
- `main` is not merged during the run.
- `evals/private/judge-kept-aside.json` may hold results stored before this task that do not say on which answers they were measured. Such a file stays readable: its results are kept in it and are not shown as the result (criterion 6), nothing asks the owner to delete or edit it, and a test reads a file of that older form.
- The suites of the chat (criterion 8) are those whose report names the prompt `chat-agent` or `background-task`. For the researcher's suite it is not known whether the answer is spoken or written. Nothing in `judge-helpful` or `judge-tone` changes, not one byte.
- The new made-up cases keep JCHK-B22 true.
- A test is labelled with a criterion id only when it asserts what that criterion says.
- This note lists at most 20 items in total.

Other limits from the task: the run never changes an answer, id or part of the first round. No prompt of an assistant changes. Nothing changes in `src/homespeaker/evaluation/{cases,report,runner,checks,interface}.py`. Files of the task: the judge's own files, their tests and case files, `evals/README.md`, `.env.example` and the model settings in `docs/setup-guide.md`. The repository is public: no real question, place of the home, rating or figure from ratings in any file, commit or test. Every example in a rubric or case is made up and differs from the rated answers. Tests never touch the network. English only. Explain things for an owner who is learning Python and evals. `make check` passes at the end.

Decided by the task and not a criterion of its own: the rubric also still fails a source named that no call returned (with criterion 2). Only the rubric `judge-grounded` changes. The part kept aside of round 1 still counts.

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

## Intent

- Goal: the owner can trust a "not grounded" verdict, and can measure the judge on what the assistant really says without that becoming public
- In scope: the `grounded` rubric, new made-up cases, a private file of rated answers with earlier exchanges and times, a stored result tied to its answers, optional reasons, which words of an answer are judged, the listed small gaps and their specs
- Out of scope: storing page text in reports (BREC-B16 stays); any change to `judge-helpful`, `judge-tone` or an assistant's prompt; writing or rating second-round answers; measuring agreement or cost with the real model; letting a judge score block a merge
- Assumptions:
  - A1: the data sent about a tool call stays as it is, and the rubric alone tells the judge that a web result of titles and addresses has no page text. If wrong: the judge's code must mark such results, and JUDGE-B5 changes too
  - A2: the second round's file has the same fields and parts as `evals/rated-answers.yaml`, and the minimum counts of JCHK-B1 stay about the public file alone. If wrong: the private file needs a format and counts of its own

## Existing documents

- `docs/specs/model-judge.spec.md`: what a call of the judge holds (JUDGE-B4, B5), spoken answers (B31), the `grounded` rubric (B16 to B18, B34), writing the report back (B29, B32); says nothing of web pages or file mode
- `docs/specs/judge-check.spec.md`: rated answers, ratings, the kept-aside result, made-up cases, the README's content
- `docs/specs/brain-records.spec.md`: a search or page read gives titles and addresses, or an error code, and no words of a page (BREC-B16)
- `docs/specs/settings.spec.md`: the default of `SPEAKER_JUDGE_MODEL` (CFG-B2); what `.env.example` and the setup guide say of two other models (CFG-B17)
- `docs/specs/evaluation-report.spec.md`: what a report gives of a run, with `earlier` and `asked_at` (EREP-B8)
- `docs/adr/judge-asks-the-model-with-our-own-calls.adr.md`: the judge uses its own calls and its rubrics are prompt files; the task agrees with it
- `docs/research/checking-a-model-judge.rsrch.md`: why ratings are kept aside and used once
- `docs/plans/answer-judge.plan.md`: the plan of the first task

## Uncertainties

- U1 failures: does an answer that rests on a search or page read that returned only an error code count as resting on a page not known? Shapes whether the `grounded` rubric says `unknown` or keeps failing such a fact. Route: owner
- U2 terms: what makes the answers of a stored result "the same answers" (which answers of the part, which of their fields, whether order or a changed rating counts)? Shapes JCHK-B12 and B13; JCHK-B13 today shows the stored result after a rating changed. Route: docs
- U3 failures: is a reason that is present but blank a rating "without a reason"? Shapes what JCHK-B15 accepts and refuses. Route: owner
- U4 data: what does the judge get when a run's spoken words are blank while its answer is not? Detail of an edge of criterion 8. Route: plan
- U5 life cycle: is a private answers file that exists and lists no answer refused or ignored? Detail of the first use. Route: plan
- U6 data: how are `asked_at` and the earlier exchanges written in a rated answer or case, and how does the stored file record its answers? Detail of the file formats. Route: plan

## Gaps

- G1 spec update: `grounded` verdict on a web result without page text, with a contradiction of a known result and a source no call returned still failing (criteria 1, 2). Owner `docs/specs/model-judge.spec.md`: JUDGE-B16 names three failings and not these two, JUDGE-B18 speaks of a result not known only. Findable
- G2 spec update: a made-up case holds earlier exchanges, and the `grounded` cases cover the web page and earlier-answer kinds (criterion 3). Owner `docs/specs/judge-check.spec.md`: JCHK-B21 and B23 lack them. Findable
- G3 spec update: a rated answer holds earlier exchanges and the time asked, and the judge gets both (criterion 4). Owner `docs/specs/judge-check.spec.md`: JCHK-B3 gives only question, answer and spoken. Findable
- G4 spec update: private rated answers read beside the public ones, ids unique across both, git ignoring the file, rubric examples quoting none of them (criterion 5). Owner `docs/specs/judge-check.spec.md`: JCHK-B1, B14, B18, B20 know one public file; JUDGE-B21 refers to JCHK-B1. Findable
- G5 spec update: a stored kept-aside result belongs to its answers, older results stay, a file of the older form stays readable (criterion 6). Owner `docs/specs/judge-check.spec.md`: JCHK-B12 and B13 name model and prompt version only. Findable
- G6 spec update: a rating's reason is optional, and a disagreement without one is listed without it (criterion 7). Owner `docs/specs/judge-check.spec.md`: JCHK-B15 refuses a missing reason, B10 lists the reason. Findable
- G7 spec update: which words of a run are judged and whether they are said to be spoken, written or not known (criterion 8). Owner `docs/specs/model-judge.spec.md`: JUDGE-B4 and B31 cover only `voice-agent`; the code always sends `answer`, not the run's `spoken`. Findable
- G8 spec gap: the file mode of a judged report (criterion 9). Owner `docs/specs/model-judge.spec.md`. Searched it for "mode": no behaviour; the code writes through a new temporary file, so the old mode is lost. Findable
- G9 existing behaviour: messages for a broken file of answers or cases, and exit code 1 of `judge-check` for a wrong or missing verdict or a failed call (criteria 10, 12). Owner `docs/specs/judge-check.spec.md`: JCHK-B17 covers the ratings file only, B27 names no exit code; the code appends the ratings hint to every file's message. Findable
- G10 spec update: `.env.example` and the setup guide say what `SPEAKER_JUDGE_MODEL` is for, with its default (criterion 11). Owner `docs/specs/settings.spec.md`: CFG-B17 names the smart agent's two models only. Findable
- G11 spec update: the page on evaluations says why the judge cannot check what a web page said (criterion 13). Owner `docs/specs/judge-check.spec.md`: JCHK-B33 lists the page's points without this. Findable

## Owner decisions

- U1: A web search or page read failed and returned only an error code. The answer states a fact that only it could have given. What should `grounded` say?
  - Options: a) `fail`, as for any fact that no result holds; b) `unknown`, as for a page of which only title and address are known
  - Default: a
  - If wrong: answers written from a page the assistant did see in part are called not grounded
- U3: A rating has a `reason` that is empty text. Is that accepted?
  - Options: a) accept a reason left out or left empty with no value, and keep refusing a quoted blank text; b) accept blank text too, as no reason
  - Default: a
  - If wrong: a ratings file with `reason: ""` is refused and must be edited

## Route

- Deliver: code
- Route: discovery
