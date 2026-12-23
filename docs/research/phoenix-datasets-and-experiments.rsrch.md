# How does Phoenix 23.2.0 keep datasets, experiments, runs and evaluations that are sent over its REST API, also a second time or part of the way?

## Problem statement

The stack runs Phoenix 23.2.0 (`docs/adr/phoenix-replaces-langfuse.adr.md`). Evaluation reports are to be shown there, sent over its REST API. It was not known how Phoenix brings a dataset to changed cases, what it does with something that it holds already, how it keeps two evaluations of one name, what a full database refuses and where its pages show the result (gaps G2 to G5 and G7 of the task `eval-phoenix`, questions U4 to U7 of its triage note).

## Sources consulted

Source files of Phoenix are at the tag `arize-phoenix-v23.2.0` under `https://raw.githubusercontent.com/Arize-ai/phoenix/arize-phoenix-v23.2.0/`. They were read through a fetcher that summarises a page. Nothing was run.

| Source | Type | Where |
|---|---|---|
| Dataset routes | code | `src/phoenix/server/api/routers/v1/datasets.py` |
| How an upload changes a dataset | code | `src/phoenix/db/insertion/dataset.py` |
| Examples of a version, and of an experiment | code | `src/phoenix/db/helpers.py` |
| Experiment, run and evaluation routes | code | `src/phoenix/server/api/routers/v1/experiments.py`, `experiment_runs.py`, `experiment_evaluations.py` |
| Tables and their constraints | code | `src/phoenix/db/models.py` |
| Insert or update | code | `src/phoenix/db/insertion/helpers.py` |
| Full database and router-wide checks | code | `src/phoenix/server/authorization.py`, `src/phoenix/server/api/routers/v1/__init__.py` |
| Comparison of experiments | code | `src/phoenix/server/api/queries.py`, `js/app/src/pages/experiment/ExperimentCompareTable.tsx` |
| Pages and their names | code | `js/app/src/Routes.tsx`, `js/app/src/pages/Layout.tsx`, `js/app/src/pages/experiments/ExperimentsTable.tsx`, `js/app/src/pages/experiments/ExperimentSelectionToolbar.tsx` |
| Datasets and experiments, Phoenix's guide | docs | https://arize.com/docs/phoenix/get-started/get-started-datasets-and-experiments.md |
| Calls tried by hand in a local Phoenix 23.2.0 | other | `docs/tasks/eval-phoenix.task.md` |

## Key findings

### F1 One upload route makes and changes a dataset `confirmed`

`POST /v1/datasets/upload` takes `action` (`create`, `append` or `update`), `name`, `inputs`, `outputs`, `metadata` and `example_ids`, the lists of equal length. With `?sync=true` it answers `dataset_id`, `version_id` and the numbers of created, updated and deleted examples. `create` answers 409 when the name exists (the code, and the task's trial). `update` makes the dataset when no dataset has the name.

### F2 `update` brings a dataset to the examples that are sent `supported`

It compares the upload with the latest version. An example is matched by its `example_ids` entry when one is sent, else by its content. The content that is compared is `input`, `output` and `metadata` alone. A matched example with other content gets a new revision of the same example, a previous example that the upload lacks is marked deleted in the new version, and an unmatched one is created; a sent id that was deleted earlier gets its old example back. A new version is made only when something changed (also the task's trial: nothing changed, no new example).

### F3 An example has two ids `supported`

`GET /v1/datasets/{id}/examples` gives, unpaged, each example's `id` (the id that was sent, else Phoenix's own), `node_id` (always Phoenix's own), `input`, `output` and `metadata`. A run's `dataset_example_id` takes Phoenix's own id only and answers 404 to any other. It does not check that the example belongs to the experiment.

### F4 Each request to create an experiment makes another one `supported`

`POST /v1/datasets/{id}/experiments` takes `name`, `metadata`, `version_id` (the latest version when left out) and `repetitions` (1 when left out; the answer's form requires more than 0). No name is checked for being taken. `GET /v1/datasets/{id}/experiments` lists each experiment's id, name, metadata, version, repetitions and run counts, in pages of 50 unless `limit` says otherwise.

### F5 An experiment keeps the examples of its dataset version `supported`

At creation the examples of that version are copied to the experiment's own list, without deleted ones. A later upload changes neither that list nor the experiment's runs.

### F6 A run is one per experiment, example and repetition number `supported`

`POST /v1/experiments/{id}/runs` takes `dataset_example_id`, `output`, `repetition_number` (more than 0), `start_time` and `end_time` (all required), `trace_id` and `error` (optional). A second request for a run that is held without an error answers 409 and changes nothing. One held with an error is replaced under the same id, and its evaluations that are not `HUMAN` are deleted. `GET /v1/experiments/{id}/runs` lists each run's id, `dataset_example_id`, `repetition_number`, output, times and error, all of them when no `limit` is given.

### F7 An experiment holds one evaluation per run and name `supported`

`POST /v1/experiment_evaluations` takes `experiment_run_id`, `name`, `annotator_kind` (`LLM`, `CODE`, `HUMAN`, `DECISION`, `AGENT`), `start_time` and `end_time` (both required), `result` with `label`, `score` and `explanation`, or `error`, and `metadata`. A `result` whose three fields are all missing is accepted; a request with neither `result` nor `error` is refused. The table allows one row per run and name, the kind not being part of it, and a second request updates that row (insert or update, `DO_UPDATE` by default).

### F8 A full database refuses new datasets, experiments and runs `supported`

The upload, the experiment and the run routes answer 507 while Phoenix has stopped taking data. The evaluation route declares no such check and keeps taking evaluations.

### F9 What the comparison of experiments shows `supported`

Experiments of one dataset can be compared, whatever versions they hold. The listed examples are those of the base experiment, with the content of its version, and runs are matched by example, so an example that only another experiment has is not listed. A listed example without a run in an experiment shows `No Run`. With `repetitions` above 1 a selector, starting at 1, takes the experiment's `repetitions` as the number to choose among; a number without a run shows `Missing Repetition`.

### F10 Where Phoenix's pages show them `confirmed`

The side menu entry `Datasets & Experiments` lists the datasets. A dataset's page has the tabs for its experiments, examples and versions. Ticking experiments and pressing `Compare` opens the comparison, the oldest ticked one being the base; opening one experiment and adding others does the same (the code, and Phoenix's guide, which names the `Experiments` tab).

### F11 What Phoenix calls a dataset and an experiment `supported`

Phoenix's guide: a dataset is test cases with inputs and expected outputs; an experiment runs a task over a dataset and evaluates each output, so that prompts or models can be compared.

## Conclusions

1. One `update` upload keeps a dataset equal to the cases sent, when each case's id is its `example_ids` entry and its content is the same for the same case; unchanged cases add nothing, and earlier experiments keep their examples and runs (F2, F5).
2. Phoenix does not recognise a report that it was sent before. A sender has to find its experiment among those of the dataset before it creates one (F4).
3. A sending that broke off can be completed without anything twice: the runs that are held can be listed, and every evaluation can be sent once more (F6, F7). A 409 for a run says that Phoenix holds it.
4. Two scores of one run need different names, or one replaces the other (F7).
5. Every run and every evaluation needs a start and an end time (F6, F7).
6. A run names its example by `node_id`, not by the case's id (F3).
7. All runs of a case can be selected in the comparison only when the experiment's `repetitions` is at least the number of those runs (F9).

## Open questions

- Nothing was run against a Phoenix for this note. A trial by hand of a local Phoenix 23.2.0 would confirm F3, F6 and F7, which the task's trial did not try.
