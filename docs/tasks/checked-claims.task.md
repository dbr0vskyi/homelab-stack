# Claims are checked, tram answers name the direction, reports read as whole sentences

Four small faults of the smart agent (`src/homespeaker/brain/`), seen in measurements and in use.

1. **A false claim is believed.** Asked why a tram no longer runs from a stop where one leaves in a few minutes, the agent once sent the researcher after a reason and answered as if the claim were true. In other runs it checked the departures and still ran a web search that nobody needed.
2. **What can change is sometimes answered from memory,** such as who holds an office now (1 of 6 runs).
3. **A tram answer does not always name the direction,** least of all when there is no tram.
4. **Two sentences run together** in some of the researcher's reports: "people may use it without asking permission This domain is for use in documentation examples".

## What to build

- **Claims.** Before the agent explains why something is so, it checks with its own tools whether it is so, where they can tell: trams, the weather, the person's reminders and background tasks. If the claim is wrong, the answer says so kindly and gives what is true. It looks for a reason on the web only when the claim holds and the person wants the reason.
- **What can change** is looked up and not answered from memory: who holds an office, prices, opening hours, results, versions. What stays as it is, such as a sum or a capital, is still answered directly.
- **Direction.** Every answer about trams names the direction or destination, also one that says that no tram runs. The shared tool's result gives the directions; that change is made elsewhere and is on main before this one starts. The rule goes into the instructions for the chat, for the background task and for a spoken question.
- **Whole sentences.** Find the cause of the joined sentences first, in a saved report and in the text blocks from which `limits.ReportWords` puts a report together. If code joins them, code fixes it, without tearing apart a sentence that the API has split into several blocks because of its citations. If the model writes them so, a line in the researcher's instructions is the fix, and the report of this task says so.

The prompts stay short: a line that a new one replaces goes away.

## Measuring, by hand after the run

- Before: the scores committed on main. After: `chat`, `researcher`, `voice-research` and `background`, each as far as its prompt or answers changed. The new scores are committed. No case fails that passed before, least of all one with `must_pass`.
- The cases about the false claim and about the office holder are asked at least nine times in all, because they fail only now and then.
- No case file changes. A good answer that a case refuses is named in the report.
- All real-model calls together cost at most 2.50 dollars.

## Limits

Out of scope: `src/homespeaker/trams/`, `agent.py`, `fixed_trams.py`, `src/homespeaker/instructions.md`, `gateway/`, `telegram/`, `unanswered/` and the case files. Tests never touch the network. Examples are made up or use the fixed trams.

## Acceptance criteria

1. The chat instructions ask to check a claim about trams, the weather, reminders or background tasks with the agent's own tools before a reason is looked for, and to correct it when it is wrong.
2. The chat instructions ask to look up what can change, and leave what cannot change to a direct answer.
3. The instructions for the chat, the background task and a spoken question ask to name the direction or destination in every answer about trams, "no tram" included.
4. A report that is put together from several text blocks reads as whole sentences: blocks that belong to one sentence are joined without a change, and two sentences are kept apart. Where the cause is not in code, the researcher's instructions ask for it and the report of this task gives the evidence.
