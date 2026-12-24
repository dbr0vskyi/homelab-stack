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
- **Whole sentences.** Code keeps an inserted sentence apart, as "What the code says" describes, and one line of the researcher's instructions asks it to put a page's own words in quotation marks as a part of its sentence.

The prompts stay short: a line that a new one replaces goes away.

## What the code says

- The researcher's report arrives in several text blocks. The API begins a new block where the model quotes or cites a page, also in the middle of a sentence, and such a block may or may not carry `citations`: words from a page that was read carry none. `limits.ReportWords` joins the blocks as they come, through `message.text`.
- Most blocks fit: "The page says " + "it is for use in examples" + ". It also says" is one sentence. The fault is a block that holds a whole sentence of the page and stands inside a sentence of the model: "people may use it without asking permission" + " This domain is for use in examples." + ". It also warns". Joined, it reads "permission This domain is for use in examples.. It also warns". One of 60 saved reports has it. The blocks of that report were not saved; this shape is concluded from its text and from the blocks of eleven new calls.
- The sure mark is a doubled full stop: the inserted sentence ends with one and the block after it begins with another, the one that belongs to the words before. So where the words so far end with a letter or a digit, a block of at least five words begins with a capital letter or a digit and ends with a full stop, and the next block begins with a full stop, the code puts that full stop before the inserted block and leaves it out behind it: "permission. This domain is for use in examples. It also warns". No word is dropped and no other blocks are changed.
- A comma, a semicolon or a colon after such a block is no mark: "It is run by " + "Acme Holdings plc." + ", a map firm" is one sentence, and code cannot tell that name, an amount or a short motto from a sentence by its words. No real report has shown a sentence set apart in that way.
- What has no such mark stays joined as it is, because code cannot tell it from a split sentence: "The museum is called " + "Museum of Clouds." + " It opens at ten". The line in the instructions is for those.
- This happens before the formatting signs are taken out, on the blocks and not on the joined text. A paused turn is several replies whose blocks follow one another.
- `assistant._answer` joins the blocks of a spoken question's answer in the same way. That stays as it is.
- All four instructions of `brain/` end with the line "Tram results: only when live_data_unavailable is true, ..." or, for the researcher, hold none. The rule for the direction belongs beside that line in the instructions for the chat, the background task and the spoken question. Its sense is that of the voice agent's own rule: say with every tram where it goes, and when none leaves, that none does towards the directions the result holds.
- Only the chat has tools for reminders and background tasks. The other two have trams and the weather, so the rule for claims stands in the chat instructions alone.
- `brain/instructions.md` already says "Never guess a fact that a tool can give you" and "Answer simple questions directly". The rule for what can change replaces or sharpens those lines and does not repeat them.

## Measuring, by hand after the run

- Before: the scores committed on main. After: `chat`, `researcher`, `voice-research` and `background`, each as far as its prompt or answers changed. The new scores are committed. No case fails that passed before, least of all one with `must_pass`.
- The cases about the false claim and about the office holder are asked at least nine times in all, because they fail only now and then.
- No case file changes. A good answer that a case refuses is named in the report.
- All real-model calls together cost at most 2.50 dollars.
- No criterion below asks for a score and no gate waits for one: until the new scores are committed, `homespeaker eval-check` fails for the suites whose prompts changed.

## Limits

Out of scope: `src/homespeaker/trams/`, `agent.py`, `fixed_trams.py`, `src/homespeaker/instructions.md`, `gateway/`, `telegram/`, `unanswered/` and the case files. Tests never touch the network. Examples are made up or use the fixed trams.

## Acceptance criteria

1. The chat instructions ask to check a claim about trams, the weather, reminders or background tasks with the agent's own tools before a reason is looked for, and to correct it when it is wrong.
2. The chat instructions ask to look up what can change, and leave what cannot change to a direct answer.
3. The instructions for the chat, the background task and a spoken question ask to name the direction or destination in every answer about trams, "no tram" included.
4. A report whose blocks hold a whole sentence of at least five words inside another one, with that sentence ending in a full stop and the next block beginning with another, reads as whole sentences one after the other, with every word kept. All other blocks, such as those of a name, an amount or a quotation in capitals within one sentence, are joined without a change.
5. The researcher's instructions ask to put the words of a page in quotation marks as a part of its own sentence.
