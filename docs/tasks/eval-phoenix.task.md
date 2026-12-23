# Test results in Phoenix

The owner looks at traces in Phoenix and wants to see the evaluations there too. After an evaluation, its cases appear in Phoenix as a dataset and its result as an experiment, where runs of two prompt versions can be compared side by side. This task starts when `docs/tasks/eval-scores.task.md` is merged.

Git stays the source of the cases, the scoring and the accepted scores. Phoenix only shows them: nothing is read back from it, and an evaluation, its report and the merge check work the same without it.

Tried in a local Phoenix 23.2.0 with its REST API and no client library:

- `POST /v1/datasets/upload?sync=true` with `action: "create"` answers 409 when the name exists. `"update"` creates no new example when nothing changed.
- `GET /v1/datasets/{id}/examples` gives each example's id together with the metadata that was sent, so a case can be found again by its own id.
- `POST /v1/datasets/{id}/experiments` takes a name, `metadata` and `repetitions`. `POST /v1/experiments/{id}/runs` takes the example's id, `repetition_number`, `output`, `start_time` and `end_time`.
- `POST /v1/experiment_evaluations` takes `name`, `annotator_kind`, `metadata` and a `result` of `score`, `label` and `explanation`. A result without a score is accepted, which fits "cannot tell".
- An experiment's run holds the id of a trace as text only, with no link in the database, and the weekly deletion removes traces. By reading the source, experiments therefore stay when old traces go. Not tried.

Starting points, to be verified and not decisions:

- Cases of one suite can run a different number of times, and further runs are made of a case that did worse. An experiment has one number of repetitions.
- `tracing.post_once` sends to the named host only, without redirects or a proxy, but returns no body. This task needs the answer's ids.
- The key in `PHOENIX_API_KEY` has admin rights. Phoenix takes no new data once its database holds 2 GiB.
- The evaluation runs on the owner's computer and reaches Phoenix over the tailnet, by `PHOENIX_URL`.

The repository is public: no address, device or tailnet name in it. Tests never touch the network.

Out of scope: Phoenix's own evaluators and prompt store, the traces themselves, and any change to the settings of the `phoenix` service.

Acceptance criteria:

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
