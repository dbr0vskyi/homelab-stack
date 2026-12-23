# Test cases for the smart agent's five prompts

The smart agent (`src/homespeaker/brain/`) has five prompts and no test case. This task adds four suites for them on the base of `docs/tasks/eval-scores.task.md`: `chat` (the chat prompt together with the one about background tasks), `background`, `researcher` and `voice-research`. It starts when that task and the change that limits web addresses are merged.

The owner approves the cases. `evals/*.yaml` of this task holds exactly the cases that they approved, whose list the task's operator supplies, and only the owner changes them later.

Chosen:

- **The result is scored more than the path.** A reminder case looks at the reminders that are stored after the run, a cancelling case at the tasks that are left, not at the wording of a tool call.
- **Each part is measured alone.** In `chat` and `background` a stand-in gives the researcher's report, fixed for each case, so that a failure points at the prompt that is measured, runs are cheap, and a report can hold a hidden instruction. `researcher` and `voice-research` use Anthropic's real web search, with questions whose answer no longer changes.
- **Every run starts clean**: its own empty memory, reminders and tasks, in a temporary folder that is removed. Otherwise one run's reminder would be another run's result.

Starting points, to be verified and not decisions:

- `Assistant` builds its tools in `_shared_tools` with `default_tools(self.settings, now=self.now)`, which already takes `departures` and `weather`. The researcher is made in `_text_graph`. A few optional fields of `Assistant` may be enough.
- `fixed_trams.py` and `fixed_weather.py` give the fixed moment and data of the voice agent's evaluation. The weather of the fixed clock serves here too.
- `RunRecorder` has the model calls and the tool calls of a run, with their results and cost.
- Running background tasks must exist before a run for the cases about listing and cancelling. No real task is worked on during an evaluation.

Out of scope: changing a prompt because a case fails (the report lists such cases), the judge, and `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/`, `telegram/`.

Tests never touch the network. The repository is public: cases, stand-in reports and examples are invented or use public facts.

Acceptance criteria:

1. `homespeaker eval chat`, `background`, `researcher` and `voice-research` each run their suite against the smart agent's own code with the prompts, models and limits it uses in service, and give the shared report.
2. Without the new options, the smart agent sends the same requests as before this change.
3. An evaluation reaches neither the running service, its data folder, the outbox, the journal nor Telegram, and asks ZTP Kraków and Open-Meteo nothing.
4. A case can state what must be stored after its run: reminders with their time or a range of times and a text, how many there are, and which background tasks were started, cancelled or left.
5. A case can give the tasks and reminders that exist before it, and the report of the stand-in researcher, also one that found nothing.
6. No state of a run is seen by another run.
7. In `chat` and `background` the web is never asked, and a case can require that the researcher was or was not given a task.
8. For `voice-research` a case can check the spoken part and the full answer separately, and every case checks the spoken part's length and that it holds no link or symbol.
9. Every answer of every suite is checked for Markdown signs and for the sentence of an unfinished run, without repeating that in each case.
10. The cost in the report includes web searches and cached input, as the journal counts them, and the README gives the measured cost of one full run of each suite.
11. Each of the five prompts is measured by at least one suite, and a test fails when a new prompt has none.
