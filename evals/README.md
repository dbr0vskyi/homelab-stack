# Evaluation: golden cases

A **golden case** is a question with expectations about the answer, the tool calls it leads to and whether the question is handed over to another agent. The harness in `src/homespeaker/evaluation/` asks your function each question, checks what came back with plain code and writes a report. Run it before and after you change a prompt, a model or a tool, then compare the two reports.

[`sample.yaml`](sample.yaml) is a case file that shows every kind of expectation. Its data is invented.

## Add a case

1. Open a case file, such as `evals/sample.yaml`.
2. Add an item to the list under `cases`, with an `id` that no other case in the file uses.
3. Write the `question` that your function will receive.
4. Under `expect`, list what must be true of the run, one kind in each item.
5. Load the file to check its format. This prints nothing when the file is fine; a mistake is refused with the case and the problem:

   ```bash
   uv run python -c 'from pathlib import Path; from homespeaker.evaluation.cases import load_cases; load_cases(Path("evals/sample.yaml"))'
   ```

```yaml
cases:
  - id: "weather-tomorrow"
    question: "Will it rain tomorrow?"
    runs: 3
    expect:
      - tool_call: "weather"
        args:
          day: ["tomorrow", "jutro"]
      - contains: "rain"
```

A follow-up question needs what was said before. List the earlier questions and their answers under `earlier`:

```yaml
cases:
  - id: "weather-follow-up"
    earlier:
      - question: "Will it rain tomorrow?"
        answer: "Yes, light rain is expected tomorrow."
    question: "And the day after?"
    expect:
      - tool_call: "weather"
```

The fields of a case:

| Field | Meaning |
| --- | --- |
| `id` | Text, unique in the file. Reports are compared by it. |
| `question` | Text given to your function. |
| `earlier` | Optional list of earlier exchanges, each with a `question` and an `answer`, both text, the oldest first. There are none by default. They are given to your function. |
| `runs` | How many times to run the case, at least 1. The default is 1. Every run must pass. |
| `expect` | A list with at least one expectation. |

The kinds of expectation:

| Item | It holds when |
| --- | --- |
| `tool_call: "name"`, optionally with `args:` | a call of that name has every listed argument with an accepted value; other arguments and other calls are allowed |
| `no_tool_call: true` | no tool was called |
| `contains: "text"` | the answer holds the text, also inside a longer word |
| `not_contains: "text"` | the answer does not hold the text anywhere |
| `matches: 'pattern'` | the Python regular expression is found somewhere in the answer |
| `max_words: 6` | the answer has at most that many words (split at white space) |
| `handed_over: true` or `false` | the run was handed over (`true`), or was not (`false`) |

A case cannot demand both `handed_over: true` and `handed_over: false`: the file is refused. `handed_over: true` beside `no_tool_call: true` can never pass, because a question is handed over by a tool call.

Text is compared without regard to letter case or Polish diacritics, so `lodz` matches `Łódź`. An argument written as a list means "any one of these". To expect a list as the value itself, nest it: `[["Lodz", "Gdynia"]]`. Numbers, texts and booleans are never equal to each other: `1` is not `"1"`.

**Quote your text.** YAML reads `yes`, `no`, `on` and `off` as booleans and `2026-01-31` as a date. Quoted, they stay text. Put a pattern in single quotes, so that a backslash such as `\d` stays as written.

## Check cases

[`case-checks.yaml`](case-checks.yaml) measures something else: the model call that decides whether an answered question got a useful answer. Each **check case** is a made-up question and answer with the verdict expected of that call.

```yaml
cases:
  - id: "half-trams-and-weather"
    kind: "half answer"
    question: "When is the next tram from Teatr Słowackiego, and will it rain?"
    answer: "Line 3 leaves in 7 minutes. I can't check the weather."
    tools:
      - name: "tram_departures"
        result: "Teatr Słowackiego: line 3 in 7 minutes."
    expect: {answered: false, ability: "weather"}
```

| Field | Meaning |
| --- | --- |
| `id` | Text, unique in the file. The report names cases by it. |
| `kind` | `answered`, `honest no`, `refusal`, `half answer`, `misheard`, `misheard stop` or `contradicted`. |
| `question`, `answer` | What was asked and what the assistant said. |
| `earlier` | Optional: the `question` and `answer` just before. |
| `tools` | Optional list of the tools used, each with a `name` and its `result`. |
| `tools_unknown` | Optional, `false` by default. With `true` the check is told that not all tool calls are known. |
| `spoken` | Optional, `false` by default. With `true` the check is told that the question was spoken, so words may be misheard, and otherwise that it was written. |
| `expect` | `answered: true`, or `answered: false` with the missing `ability`, one of those the check can name (`src/homespeaker/unanswered/instructions.md`). A case that is not answered may also name the expected `cause`: `could not help`, `lacked a tool or data`, `misunderstood` or `contradicted by a tool`. Without it the cause is not compared. |

The cases whose `id` begins `smart-` are answers of the smart agent: from the web, from the chat's memory, with links, about reminders, and lists that were handed over at the speaker.

To add one, add an item under `cases`. Make it up: never copy what somebody at home said, this repository is public.

With `ANTHROPIC_API_KEY` set, run from the repository root:

```bash
uv run homespeaker case-eval
```

It asks the real model once for each case, which costs tokens, and keeps nothing. It prints how many cases it checked, then:

- `Misses`: expected not answered, found answered
- `Wrongly found`: expected answered, found not answered
- `Wrong abilities`: found not answered as expected, with another ability
- `Wrong causes`: found not answered as expected, with another cause than the case names
- `No verdict`: the call failed or the reply held no verdict

It exits 0 when all five say `none`, otherwise 1, and 2 when the key is missing or the file cannot be loaded.

## Why code checks tool calls, not a model

A model could be asked "did the assistant call the right tool?". Plain code is the better judge of that question:

- **The same answer every time.** A changed result means your assistant changed, not the judge.
- **No cost.** Checking takes no tokens, so you can run it as often as you like.
- **No network.** It works offline and in tests, which never touch the network.
- **It says what differed.** A failure shows what was expected and what was seen.

## Run the cases

The harness does not know your assistant. You give it a function that takes the question and the earlier exchanges of the case (an empty sequence when it has none) and returns an `AgentResult`: the answer, the tool calls and the time taken in seconds. It also has `handed_over`, `False` by default, which your function sets when the run handed the question over. This script uses a fake one. Save it and start it with `uv run python` from the repository root.

```python
import sys
from collections.abc import Sequence
from pathlib import Path

from homespeaker.conversation import Exchange
from homespeaker.evaluation.cases import load_cases
from homespeaker.evaluation.interface import AgentResult, ToolCall
from homespeaker.evaluation.report import compare, passes, read_report, to_text, write_report
from homespeaker.evaluation.runner import run_cases


def fake_answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
    call = ToolCall("weather", {"city": "Łódź", "day": "today"})
    return AgentResult(answer="It is 5 degrees.", tool_calls=[call], seconds=0.1)


cases = load_cases(Path("evals/sample.yaml"))
report = run_cases(cases, fake_answer)
print(to_text(report))

reports = Path("evals/reports")
reports.mkdir(exist_ok=True)
write_report(report, reports / "latest.json")

baseline = reports / "baseline.json"
comparison = compare(read_report(baseline), report) if baseline.exists() else None
if comparison is not None:
    print(comparison)

sys.exit(0 if passes(report, threshold=0.9, comparison=comparison) else 1)
```

With this fake function some cases fail, so you can see how a failure reads. The script then exits with code 1.

If your agent is an `async` function, wrap it in an ordinary one. Here `ask_agent` stands for your own function that returns an `AgentResult`:

```python
import asyncio


def answer(question: str, earlier: Sequence[Exchange]) -> AgentResult:
    return asyncio.run(ask_agent(question, earlier))
```

An error raised by the function fails that run only; the other runs still happen.

## Run the misheard cases

[`misheard.yaml`](misheard.yaml) holds questions as speech recognition writes them, some of them wrongly heard. With `ANTHROPIC_API_KEY` set, run from the repository root:

```bash
uv run homespeaker eval --cases evals/misheard.yaml --spoken
```

`--cases` names another case file than the golden cases. `--spoken` adds the instruction lines that a spoken question gets. The command asks the real model, which costs tokens. It overwrites `evals/reports/latest.json`, also when that file holds a report of the golden cases.

## Keep your reports

Write reports under `evals/reports/`, which git ignores. Writing a report **overwrites** the file, so keep the one you compare against under its own name:

```bash
cp evals/reports/latest.json evals/reports/baseline.json
```

Reports hold answers and error texts, which may be private. Never commit them: this repository is public.
