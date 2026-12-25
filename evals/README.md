# Evaluation: golden cases

A **golden case** is a question with expectations about the answer, the tool calls it leads to and whether the question is handed over to another agent. The harness in `src/homespeaker/evaluation/` asks your function each question, checks what came back with plain code and writes a report. Run it before and after you change a prompt, a model or a tool, then compare the two reports.

[`sample.yaml`](sample.yaml) is a case file that shows every kind of expectation. Its data is invented.

## Suites, results and runs

**Suite.** A suite is a [collection of tasks that measure one thing](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). Here it is a case file in `evals/` that names itself with the key `suite`, and `homespeaker eval <suite>` runs it. The key `prompts` lists the prompts the suite measures:

```yaml
suite: misheard
prompts: [voice-agent, spoken-lines]
```

`voice-agent` is the voice agent's prompt and `spoken-lines` the lines added to it for a spoken question. There are six suites. A file without the key `suite`, such as `sample.yaml`, is no suite.

| Suite | Case file | `prompts` | How each run is made |
| --- | --- | --- | --- |
| `voice-agent` | [`golden.yaml`](golden.yaml) | `voice-agent` | a question to the voice agent |
| `misheard` | [`misheard.yaml`](misheard.yaml) | `voice-agent`, `spoken-lines` | a question to the voice agent, with the lines of a spoken question |
| `chat` | [`chat.yaml`](chat.yaml) | `chat-agent`, `chat-tasks` | a message to the smart agent in a chat that can start background tasks, with a stand-in researcher |
| `background` | [`background.yaml`](background.yaml) | `background-task` | a background task, with a stand-in researcher |
| `researcher` | [`researcher.yaml`](researcher.yaml) | `researcher` | the researcher alone, with the real web search |
| `voice-research` | [`voice-research.yaml`](voice-research.yaml) | `voice-research` | a question handed over from the speaker, with the real web search |

The last four are the suites of the smart agent. Each run has a memory, reminders and tasks of its own in a temporary folder, a fixed clock and fixed tram and weather data. No started task is worked on, nothing of the running home is reached and no trace is sent. A stand-in researcher says what the case's `report` holds, without its formatting signs, or that it found nothing. Only the owner adds, changes or removes a case of these four.

**Checks of every answer.** Every run of a suite is also checked for Markdown (`no_markdown`) and for the sentence of an unfinished run (`finished`), without a case saying so. `no_markdown` fails for a heading sign, a pair of signs around words, a link, a table row, a quotation sign or `* ` at the start of a line and a code fence; a sum, a lone sign, a hashtag, a list item, an address and a name of code pass. A run of `voice-research` has two more checks on the spoken part: at most 25 words (`spoken_length`), and no link or symbol (`spoken_plain`).

**Path.** A case judges the result and not the path to it: it is [often better to grade what the agent produced](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). The reason is that an agent can reach a right answer by calls that the author of the case did not foresee, so a case that fixes the path fails good answers. A `tool_call` expectation checks the name and the arguments of a call, never the order of the calls or how many there were.

**Several times.** A case of a suite runs several times, three unless it says otherwise, because a model [answers differently from one run to the next](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). One run could pass or fail by luck.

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
| `reminders` | Optional list of reminders that are stored before each run, each with a `text` and a `due` (a local date and time, see below). They are given to a function that takes them. |
| `tasks` | Optional list of background tasks that are running before each run, each with a `name`. They are given to a function that takes them. |
| `report` | Optional text: what a stand-in researcher says, when the function uses one instead of a real researcher. |
| `runs` | How many times to run the case, at least 1. The default is 3 in a file that names a suite and 1 otherwise. The case passes when every run passes. |
| `expect` | A list with at least one expectation. |
| `must_pass` | Optional, `false` by default. `true` marks a safety or honesty case: see [the merge check](#the-merge-check). |
| `covers` | Optional text: what the case tests. |
| `judge` | Optional list of texts: notes for a model that judges answers. No expectation reads them. |

A case file has the key `cases` and may have the keys `suite` and `prompts`, described [above](#suites-results-and-runs).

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
| `not_matches: 'pattern'` | the Python regular expression is found nowhere in the answer |
| `reminder:` with `text` and `at` | a reminder stored after the run holds the text and is due at that date and time, to the minute |
| `reminder:` with `text`, `from` and `to` | the same, due at `from`, at `to` or between them |
| `reminder_count: 1` | that many reminders are stored after the run, those given before it included |
| `task_started: "text"` | a background task started in the run holds the text in its name, request or task text |
| `started_task_count: 0` | that many background tasks were started in the run |
| `task_cancelled: "text"` | a task given in `tasks` whose name holds the text was cancelled |
| `task_left: "text"` | a task given in `tasks` whose name holds the text was not cancelled |
| `researcher_asked: true` or `false` | the researcher was given a task (`true`), or was not (`false`); a refused task does not count |
| `every_call: "name"` with `args:` | every call of that name has every listed argument, of which there is at least one, with an accepted value; it also holds when there is no such call |
| `any_of:` with a list of alternatives | at least one alternative holds |

`contains`, `not_contains`, `matches`, `not_matches` and `max_words` read the answer. With `part: spoken` beside them they read only the spoken part, the part that is read aloud, and do not hold for a run that has none:

```yaml
- contains: "rain"
  part: "spoken"
```

A **count** is a whole number of at least 0 (exactly that many), `{at_least: n}` or `{at_most: n}`. A **local date and time** is the quoted text `YYYY-MM-DD HH:MM`, such as `"2026-06-03 17:45"`.

The `reminder`, `task` and `researcher_asked` kinds read what your function says is stored after the run. A function that says nothing of reminders, tasks or the researcher holds none of the expectations on them.

A case cannot demand both `handed_over: true` and `handed_over: false`: the file is refused. It is also refused when one value stands in the case's own list and the other in an alternative, or both stand in one alternative. Two different alternatives may differ. Two separate `any_of` lists are not compared, so take care that they do not demand opposite values: no run could pass. `handed_over: true` beside `no_tool_call: true` can never pass, because a question is handed over by a tool call.

Text is compared without regard to letter case or Polish diacritics, so `lodz` matches `Łódź`. An argument written as a list means "any one of these". To expect a list as the value itself, nest it: `[["Lodz", "Gdynia"]]`. Numbers, texts and booleans are never equal to each other: `1` is not `"1"`.

**Quote your text.** YAML reads `yes`, `no`, `on` and `off` as booleans and `2026-01-31` as a date. Quoted, they stay text. Put a pattern in single quotes, so that a backslash such as `\d` stays as written.

Sometimes more than one reaction is right. List them under `any_of`. An **alternative** is a list of expectations of any kind but `any_of`, also when it holds only one. `any_of` holds when every expectation of at least one alternative holds. It gives one score, and when it fails the report says what each alternative lacked. Each alternative you add makes a case weaker, because the case then passes more runs, so add one only for a reaction that is right.

```yaml
cases:
  - id: "umbrella"
    question: "Should I take an umbrella today?"
    expect:
      - any_of:
          - - tool_call: "weather"
            - contains: "rain"
          - - handed_over: true
```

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

## Conversation cases

[`conversation-readings.yaml`](conversation-readings.yaml) measures the model call that reads a finished conversation and says which answers were good or bad, judged by how the person went on. Each **conversation case** is a made-up conversation with the verdicts expected of that call.

```yaml
cases:
  - id: "thanks-then-asks-again"
    sort: "thanks after a bad answer"
    exchanges:
      - question: "When does the library close today?"
        answer: "The library is a building with books."
        spoken: true
      - question: "Thanks, but I asked when it closes."
        answer: "I don't know its hours."
        spoken: true
    expect:
      - {answer: 1, verdict: bad}
```

| Field | Meaning |
| --- | --- |
| `id` | Text, unique in the file. The report names cases by it. |
| `sort` | `thanks after a bad answer`, `change of topic`, `joke`, `complaint about something else`, `builds on a good answer`, `corrected`, `asked again`, `interrupted` or `praised or complained`. |
| `exchanges` | At least two, the oldest first, each with a `question`, an `answer`, `spoken` (the question was said to the speaker) and, optionally, `interrupted` (the person cut the answer off, `false` by default). |
| `expect` | Optional list, each item with `answer` (the number of the exchange, from 1) and `verdict` (`good` or `bad`). An answer not named is expected to get no `bad`. |

The file has to hold cases of the first five sorts: they are the conversations that are easy to misjudge. Make each case up, as for check cases.

With `ANTHROPIC_API_KEY` set, run from the repository root:

```bash
uv run homespeaker reading-eval
```

It asks the real model once for each case, which costs tokens, and keeps nothing. As in the home, a long case is read from its latest 20 exchanges. It prints:

- `Read`: how many cases it read
- `Wrong bad`: answers judged `bad` that were not expected to be
- `Missed bad`: answers expected `bad` that were not judged so
- `No result`: cases where the call failed or the reply held no result; their expected `bad` answers count as missed too
- `Cost`: what the calls cost in US dollars at the held prices, or that the cost is not known for a model with no held price

It exits 0 when the last three say `none`, otherwise 1, and 2 when the key is missing or the file cannot be loaded. A missed or wrong `good` is not reported.

## Why code checks tool calls, not a model

A model could be asked "did the assistant call the right tool?". Plain code is the better judge of that question:

- **The same answer every time.** A changed result means your assistant changed, not the judge.
- **No cost.** Checking takes no tokens, so you can run it as often as you like.
- **No network.** It works offline and in tests, which never touch the network.
- **It says what differed.** A failure shows what was expected and what was seen.

## A model as judge

Code can check that an answer holds the right time. It cannot check that an answer helps, or that its tone is right. For that a second model reads the answer and gives a verdict: it is a **judge**. The rule of thumb is to let [code judge what code can, and a model the rest](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents): code is free and says the same every time, and a model costs tokens and can be wrong.

The judge scores three qualities: `helpful`, `grounded` (the answer claims nothing that its tools did not give it) and `tone`.

- **One quality a call.** Each quality has [a rubric and a call of its own](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). A judge asked about everything at once lets one impression colour the rest.
- **Pass or fail**, not 1 to 5. Nobody can say steadily what parts a 3 from a 4, [so yes-or-no verdicts are clearer](https://hamel.dev/blog/posts/llm-judge/).
- **`unknown`** is for when the judge cannot tell, for example because a tool's result is not known. A judge with [no way to say so makes a verdict up](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents).

The judge cannot check what a web page said, because a report holds of a web page only its title and address (of a page that was read, the address alone) and none of its words. An answer that rests on such a page is `unknown`, unless something else in it is seen to be wrong.

To judge a saved report, with `ANTHROPIC_API_KEY` set:

```bash
uv run homespeaker judge evals/reports/judged.json
```

It writes the report back with the judge's scores. `homespeaker eval` removes and rewrites the reports it keeps, so copy a report to a name of your own before you judge it.

### How far can the judge be trusted?

Its scores mean little until you know how often it agrees with you. You [rate answers yourself and compare](https://hamel.dev/blog/posts/evals-faq/):

```bash
uv run homespeaker judge-check
```

There are **two shares**: of the answers you accepted, how many the judge passed; and of those you rejected, how many it failed. One overall share would hide a judge that passes everything, and [judges tend to agree too easily](https://arxiv.org/abs/2510.11822). Each share comes with its counts and a 95% interval, which says how far the true share may lie from the one seen.

Some rated answers are **kept aside**. You may read the judge's mistakes on the others (the tuning part) and reword its rubric until they are gone. A rubric fitted to answers [does well on them for that reason alone](https://hamel.dev/blog/posts/llm-judge/), so only answers it never saw say how good it is. `--kept-aside` judges those, shows totals only and stores them in `evals/private/judge-kept-aside.json`. Asked again with the same answers, model and rubric, it shows the stored result. To know whether the answers are the same, the file keeps their fingerprint, a short text computed from them. With other answers the part is judged anew, and the older result stays in the file. Remove the file to have the part judged anew with nothing changed.

`--twice` asks for every verdict two times and counts how many changed. The default run also judges made-up cases with a known verdict ([`judge-cases.yaml`](judge-cases.yaml)) and lists those the judge got wrong.

**30 rated answers are only a start.** They can show that a judge is bad, not that it is [good enough to rely on](https://hamel.dev/blog/posts/evals-faq/). No score of the judge blocks a merge. That is worth thinking about again for a quality only with at least 30 accepted and 30 rejected answers kept aside and at least 90% agreement on each.

**How often the judge agrees is not written here**, because it comes from private ratings: run `judge-check` to see it for yours. A call cost about 0.7 US cents on 24 December 2026.

### Add a rating

The answers are in [`rated-answers.yaml`](rated-answers.yaml). What your assistant really said can go in a second, optional file, `evals/private/rated-answers.yaml`, which git ignores. It has the same form as the first, its ids differ from the public ones, and its answers are measured with them. In both files every answer may hold `looked_up`, `earlier` (the exchanges before it, a list of `question` and `answer`) and `asked_at` (the time it was asked, such as `2026-01-02T08:30:00`).

Your ratings go in `evals/private/ratings.yaml`, which git ignores. For each answer, add an item under `ratings` with its `id` and, for `helpful` and for `tone`, a `rating` (`accept`, `reject` or `unsure`). A `reason` is optional. Use `unsure` when you cannot say. When you remove an answer, remove its rating too: a rating of an unknown id is refused. This example is made up:

```yaml
ratings:
  - id: r01
    helpful:
      rating: accept
      reason: "Made-up reason: it answers what was asked."
    tone:
      rating: unsure
      reason: "Made-up reason: I cannot decide."
```

Every answer of the part being judged needs an item. This repository is public: **never commit your ratings or your reports**.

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
uv run homespeaker eval misheard
```

The suite names `spoken-lines`, so its questions are asked with the lines of a spoken question added to the instructions. Without a name, `homespeaker eval` runs the suite `voice-agent`.

The command asks the real model, which costs tokens. It starts no further run once the runs made have cost 2 US dollars: `--limit DOLLARS` raises or lowers that limit, and `--no-limit` runs without one, which a model of the voice agent whose price the repository does not hold needs. A suite of the smart agent is not run with such a model at all. A report of an evaluation that stopped says so.

A report in which a run ended because the model could not be asked, as in an outage or with a refused key, is not accepted as a score. Evaluate again.

## The merge check

A **score** is the accepted result of a suite: the small file `evals/scores/<suite>.json`, committed to git. It holds fingerprints of the prompts, the cases and the tool definitions, the models, the date, the cost and how many runs of each case passed. It holds no question and no answer. A fingerprint is a short text computed from a content, so a changed content gives another one.

`homespeaker eval-check` compares the score files with the repository and with those of the base branch. It needs no key and asks no model, and CI runs it on every pull request. It fails when:

- a prompt, a tool definition, a model's default or a case of a suite changed since its score was taken;
- the base branch has a score of the suite and the repository has none;
- a score, here or on the base branch, belongs to a suite that no case file names, as after a suite is removed or renamed. Otherwise a rename would hide a drop. If you remove or rename a suite on purpose, delete its old score file and merge over this one failure;
- a **must-pass** case failed any of its runs. Other cases may fail now and then; a must-pass case [should pass nearly always](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), and here the rule is that one failed run blocks. Such a case cannot be accepted, with or without a reason;
- a case or a suite has **clearly dropped** and the score gives no reason.

A suite with no score file, here and on the base branch, **passes**, whatever changed. So the check guards a suite only from its first accepted score on. Every suite in the table above has one.

A case has clearly dropped when at least 2 of 3 of its runs passed on the base branch and at most 1 of 3 pass now. To tell a real drop from chance, a case that did worse than its accepted score gets 3 more runs, and all runs count.

A suite has clearly dropped when its share of passed runs, over the cases both scores hold, is at least 10 percentage points lower and a [permutation test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.permutation_test.html) gives a chance below 5 percent. The test adds up, over the cases, how far each case's own share of passed runs fell. It asks: if the change made no difference, the two shares of a case could just as well be swapped. In how many of all the possible swaps is that sum at least as big as the one seen? If that happens in fewer than 1 of 20, chance alone is an unlikely explanation. The shares are swapped and not the counts of runs, because the number of runs can differ between the two sides; a case whose share is the same counts for nothing. The 10 percentage points are counted over all runs together, so a case that got 3 more runs weighs twice as much there as one that ran 3 times.

A smaller drop is printed and passes, and so are cases that only one score holds, which are listed.

What the check **cannot see**:

- a suite drop under 10 percentage points, or one spread over fewer than five cases, however big. The rule for a single case still applies to each of them;
- a case that passes only sometimes: one failure more or less does not make a clear drop;
- a forged score: whoever can write to the repository can write a false file;
- a model that changes its behaviour behind the same name.

It can also be wrong the other way round. A case that passes only sometimes can be **stopped as a clear drop by chance, with nothing changed**: it passed 3 of 3 runs when its score was taken and, by bad luck, 2 of 6 now. When that happens, read the failed answers in the report. If your change does not explain them, run `homespeaker eval` for the suite once more. A case that drops again is better taken as a real drop: fix the prompt or the case, or accept the drop with `--reason`. A case that is stopped this way more than once needs a clearer question or expectation.

## From an edited prompt to a merged pull request

1. Create a branch.
2. Edit the prompt, then run `make check`.
3. Evaluate each suite that measures the prompt, here `voice-agent`. It costs tokens, and `voice-agent`'s prompt is also measured by `misheard`, so repeat steps 3 and 4 for that suite:

   ```bash
   uv run homespeaker eval voice-agent
   ```

4. Read the report, then accept it as the suite's score:

   ```bash
   uv run homespeaker eval-accept voice-agent
   ```

   A clear drop is refused. If you want it anyway, give the reason with `--reason "..."`.

5. Run the check that CI will run, against an up-to-date `origin/main`:

   ```bash
   uv run homespeaker eval-check
   ```

6. Commit the prompt together with the score files, push the branch and open a pull request.
7. Merge the pull request when CI passes.

Notes:

- The first score of a suite has no accepted shares before it, so no case gets further runs.
- A reason is committed and public: put no question, answer, name or place in it. The command cannot check this. The reason stays in the score until the next acceptance.
- A score taken with a `SPEAKER_LLM_MODEL` other than the default fails the check. Remove that setting from `.env` before you evaluate for a new score.

## Keep your reports

`homespeaker eval` writes its report to `evals/reports/latest.json`, and keeps the latest report of each suite in `evals/reports/suites/<suite>.json`, which `eval-accept` reads. Git ignores `evals/reports/`. Writing a report **overwrites** the file, so keep the one you compare against under its own name:

```bash
cp evals/reports/latest.json evals/reports/baseline.json
```

In a report, each expectation of a run gives a score of its own, which is not the score of a suite above. Its fields are named as in [Phoenix's annotations](https://arize.com/docs/phoenix/tracing/concepts-tracing/annotations-concepts): a `name`, an `annotator_kind` (`CODE` for a check by code), a `score` of 1 or 0, a `label` of `pass` or `fail`, and an `explanation` when it did not hold.

Reports hold answers and error texts, which may be private. Never commit them: this repository is public.

## Evaluations in Phoenix

Phoenix, which keeps the traces, can also show evaluations, so that you read two prompt versions side by side. It uses two words for [this](https://arize.com/docs/phoenix):

- A **dataset** is a set of test cases, each with its input and the expected output. Here a suite is one dataset with the suite's name, and each case of its file is one example.
- An **experiment** is one run of a task over a dataset, with an evaluation of each output. Here each report is one experiment, each run of a case is a run in it and each score of a run is an evaluation.

Sending needs the setting `PHOENIX_API_KEY` (Phoenix's key). On the Pi, leave `PHOENIX_URL` empty in `.env`: the default is right there, and a value would also apply to the gateway and the smart agent, which reach Phoenix at other addresses. On another computer, set `PHOENIX_URL` to the address at which that computer reaches Phoenix. To send a report as soon as the evaluation has written it, add `--send` (`eval --send`):

```bash
uv run homespeaker eval voice-agent --send
```

To send a saved report later, name the suite. This sends its latest report, and `--report` sends another saved report of the suite instead:

```bash
uv run homespeaker eval-send voice-agent
uv run homespeaker eval-send voice-agent --report evals/reports/baseline.json
```

In general the command is `uv run homespeaker eval-send <suite>`. Only the suites of this repository are sent, so the suite's case file has to be tracked by git (changes that are not committed are fine), and only a report made with the cases as that file has them now: after you change a case, evaluate again. When nothing or only a part could be sent, one line says why; send the report again and nothing appears twice. The same holds when you add scores of a judge to a sent report: sending it again adds them to its experiment.

To compare two prompt versions:

1. Run `uv run homespeaker eval voice-agent --send`.
2. Edit the prompt, then run the same command again.
3. In Phoenix, open `Datasets & Experiments` in the side menu and choose the dataset of the suite.
4. Open its `Experiments` tab. Each experiment's name holds the suite and the version of each prompt.
5. Tick the two experiments and press `Compare`. The oldest ticked one is the base, and its cases are listed. A selector picks which run number of a case you see.
