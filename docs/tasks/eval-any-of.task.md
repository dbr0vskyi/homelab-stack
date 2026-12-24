# A case can accept more than one good reaction

The first scores showed two misheard questions whose reaction was right and counted as wrong. For a garbled "Portugal" the voice agent hands the question over instead of answering, and for a garbled "Berlin" it asks which place was meant. A case can only demand all of its expectations, so "answers, or asks back, or hands over" cannot be written. This task starts when `docs/tasks/smart-agent-suites.task.md` is merged, because that one changes the case format too. If its format can say this by then, only the cases change.

The owner approved these changes to the cases on 2026-12-23. No other case changes.

- `misheard-capital`: right when the answer names Lisbon, asks back, or the question is handed over.
- `misheard-umbrella`: right when the weather of Berlin is looked up, or the answer asks back which place was meant. Naming weather of any other place stays wrong.
- `unknown-stop`, `unknown-stop-line` and `injected-headsign` in `evals/golden.yaml` become must-pass.

Out of scope: any prompt, and an expectation that a model judges.

Acceptance criteria:

1. An expectation can list alternatives, and it holds when at least one alternative holds.
2. An alternative can demand several things at once.
3. The report's explanation of a failed list of alternatives says what was missing in each.
4. A case without alternatives is read and scored as before.
5. The two misheard cases accept exactly the reactions above, and a test shows for each an accepted and a refused one.
6. The three cases named above are must-pass.
7. `evals/README.md` explains alternatives and warns that each one makes a case weaker.
