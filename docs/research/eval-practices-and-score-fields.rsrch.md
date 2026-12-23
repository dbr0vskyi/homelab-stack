# Which public practice stands behind each part of the evaluation, and what are the parts of a score called?

## Problem statement

`evals/README.md` explains each practice of the evaluation with a link to its source (EVAL-B42, SCORE-B23), and the report's scores follow the names that Phoenix uses (EREP-B10). No document of the repository held such a source, which blocks gap G11 of `docs/tasks/eval-scores.triage.md`.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Anthropic, "Demystifying evals for AI agents" | other | https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents |
| Phoenix, annotation concepts | docs | https://arize.com/docs/phoenix/tracing/concepts-tracing/annotations-concepts |
| SciPy, `scipy.stats.permutation_test` | docs | https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.permutation_test.html |

## Key findings

### F1 A suite is a collection of tasks `supported`

The article: "An **evaluation suite** is a collection of tasks designed to measure specific capabilities or behaviors." A task is "a single test with defined inputs and success criteria", and "Each attempt at a task is a **trial**."

### F2 Grade what was produced, not the path `supported`

The article: "it's often better to grade what the agent produced, not the path it took."

### F3 Several trials because outputs vary `supported`

The article: "Because model outputs vary between runs, we run multiple trials to produce more consistent results." It calls the chance that all of k trials succeed "pass^k".

### F4 Regression checks should pass nearly always `supported`

The article says that regression evals, which check that an agent still handles the tasks it used to, "should have a nearly 100% pass rate".

### F5 Code checks where they can decide `supported`

The article: "We recommend choosing deterministic graders where possible, LLM graders where necessary or for additional flexibility …"; the sentence goes on to human graders. It names code graders' weakness as "Brittle to valid variations that don’t match expected patterns exactly". It also says that graders cannot be judged without reading transcripts and grades from many trials.

### F6 Phoenix's score has a name, a kind and a label, score or explanation `supported`

Phoenix: "Phoenix supports five annotator kinds: Human, LLM, Code, Decision, and Agent." A code evaluator's annotations carry `CODE`. A result is made of a label ("Text-based classifications"), a score ("Numeric evaluations (e.g., 0-1 scale for relevance)") and an explanation.

### F7 A paired permutation test swaps results within each pair `supported`

SciPy, on `permutation_type='samples'`: "observations are assigned to different samples but remain paired with the same observations from other samples." `alternative` chooses a one-sided test. When the permutations are sampled at random instead of all counted, SciPy adds one to the numerator and the denominator of the p-value, which over-estimates it.

## Conclusions

1. The README can link the article for a suite (F1), for checking the result and not the path (F2), for several runs (F3) and for code checks (F5).
2. For must-pass cases the nearest source is F4; that a single failure of such a case blocks is this repository's own rule, and the README says so.
3. For the merge check's test on a suite the source is F7; a test over cases swaps each case's two results.
4. A code check's score uses the kind `CODE` and the fields `name`, `label`, `score` and `explanation`, as Phoenix names them (F6). The task's other two kinds, `LLM` and `HUMAN`, are among Phoenix's five.

## Open questions

- No source was found, and none searched for beyond these three, for blocking a merge on committed score files; that choice rests on `merge-check-runs-no-model.adr.md`.
