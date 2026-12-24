# Plain reports, a short "not found", and one question at a time

Three small faults of the smart agent (`src/homespeaker/brain/`), seen when its prompts were measured and tried.

1. The researcher sometimes leaves the formatting signs of a web page in its report, such as `####` in front of a heading and `*` around words, although it is told to write plain text.
2. Asked for something that does not exist, it says honestly that it found nothing and then adds the opening hours of other places that nobody asked for.
3. In a chat, the question back is sometimes two questions in one sentence, such as what a backpack is for and what it may cost.

## What to build

- **Plain text by code.** What the researcher reports, and what the agent answers a text message or a background task with, passes through one function that removes Markdown: heading signs at the start of a line, and signs of emphasis or code in pairs around words. It changes nothing else. Addresses stay letter for letter, underscores included, and so do list items that begin with "- ", a sum such as "3 * 4", a hashtag and a lone asterisk. No code for this exists yet. The prompts keep their rule, and the researcher's says that a quoted page's formatting signs are left out.
- **One meaning of a sign.** The check `no_markdown` of the evaluation (EVAL-B45, `src/homespeaker/evaluation/checks.py`) counts every asterisk and backtick today, also the one in "3 * 4". It is changed to count of these only what the function removes, so that both agree. It goes on counting what the function does not remove: `](`, a line that begins with "> " or "|", and also a line that begins with "* " and a code fence.
- **A short "not found".** The researcher says in one or two sentences what it looked for and did not find. It may name one likely other thing that was meant, clearly as another one, without details of it.
- **One question.** The chat instructions ask for exactly one question about one thing: the one that changes the answer most.

## What the code says

- The function belongs in a small module of its own that loads no LangChain, because the evaluation uses it too.
- Signs of emphasis are `*`, `**` and `***`, and of code the backtick, each in a pair on one line that stands directly around words: the opening one follows no letter or digit and the closing one precedes none. An underscore is no sign: the check never counted it, and names such as `__init__` hold it. Signs inside an address belong to the address, while a pair around a whole address is removed. A heading sign is one or more `#` at the start of a line, followed by a space.
- The researcher's report passes `limits.ReportWords`, in service and in an evaluation. The report of the stand-in (`assistant._stand_in`) is cleaned as well, so that an evaluation sees what the service does.
- `assistant._answer` also serves a voice question, whose answer stays as it is: `Assistant.run` cleans only the answer to a text message, and `run_task` that of a background task.
- An answer is cleaned before `redact` masks keys, because removing signs could join the parts of a key.
- The conversation's memory keeps the model's own reply as the model wrote it. The API binds the model's thinking to what came before it, so stored replies are not changed.

## Limits

Out of scope: voice answers, `src/homespeaker/instructions.md`, `gateway/`, `telegram/`, `unanswered/`, and every case file in `evals/`. Tests never touch the network. Examples are made up.

The chat suite is measured with the real model by hand after the run, and its new score is committed then. In it no case may fail that passed before. No criterion below asks for the score and no gate waits for it: until it is committed, `homespeaker eval-check` fails for `chat`. The researcher and background suites run at most once each for comparison; for `researcher` no score is accepted here, because another change does that. If `background` keeps an accepted score, its new score is committed too when its prompt or its answers changed. All real-model calls together cost at most 1.50 dollars.

## Acceptance criteria

1. A report of the researcher with heading signs and paired emphasis reaches the answering model without them, with its words and addresses unchanged.
2. An answer to a text message and the answer of a background task are cleaned in the same way.
3. An address with underscores or asterisks, a list item, a sum with an asterisk, a hashtag and a lone asterisk are left as they are.
4. The researcher's instructions ask for a short statement of what was not found, and for no details of another thing than the one asked about.
5. The chat instructions ask for exactly one question about one thing where the agent asks back.
6. The check `no_markdown` fails for an answer with a sign that the function removes, and holds for the texts of criterion 3.
