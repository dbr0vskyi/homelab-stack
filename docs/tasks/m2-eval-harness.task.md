# Evaluation harness for the text agent

No prompt, model or tool of the assistant may change without a measurement. This task adds the part that measures: golden cases in a file, checks in plain code, and a report. It judges nothing with a model; a model as judge is a later task.

The agent and the tram departures tool are built at the same time by other tasks. The harness therefore knows neither: it takes any Python function that turns a question into an answer text, a list of tool calls (name and arguments) and a time taken. Joining the harness to the real agent, and the 20 real cases, come after the three tasks are merged.

The repository is public: cases hold no personal data. Tests never touch the network.

Acceptance criteria:

1. Golden cases are read from a YAML file; each has a unique id, a question, and at least one expectation.
2. A case can expect a call of a named tool with given arguments, that no tool is called, that the answer contains or does not contain a text, that the answer matches a pattern, and a largest number of words in the answer.
3. An expected argument can be given as an exact value or as a list of accepted values, and text is compared without regard to letter case or Polish diacritics.
4. A file with an unknown field, a repeated id, or a case without an expectation is refused before any case runs, with a message that names the case and the problem.
5. A case passes only when every expectation of it holds; a failed case reports each expectation that did not hold, with what was expected and what was seen.
6. A case whose function raises an error counts as failed with that error, and the other cases still run.
7. Each case can run several times; the report gives the share of its runs that passed.
8. The report gives the share of cases passed, the result of each case, and the median and 95th percentile of the time taken, as text for a person and as a JSON file for a program.
9. Two JSON reports can be compared: the comparison lists the cases that newly fail, the cases that newly pass, and the change in the median time.
10. The result is a failure when the share of cases passed is below a given threshold, or when a comparison lists a case that newly fails; the caller can turn it into an exit code.
11. The repository holds a sample file of at least 3 cases that shows every kind of expectation, and a page that explains to a Python learner how to add a case and why tool calls are checked by code and not by a model.
