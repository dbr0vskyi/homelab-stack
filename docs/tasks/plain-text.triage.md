# Triage: plain-text

## Task

`docs/tasks/plain-reports.task.md`: the brain removes Markdown by code from the researcher's report and from text and background answers, the researcher says "not found" briefly, the chat asks one question about one thing, and the check `no_markdown` gets a rule of its own.

## Acceptance criteria

1. A report of the researcher with heading signs and paired emphasis reaches the answering model without them, with its words and addresses unchanged.
2. An answer to a text message and the answer of a background task are cleaned in the same way.
3. An address with underscores or asterisks, a list item, a sum with an asterisk, a hashtag and a lone asterisk are left as they are.
4. The researcher's instructions ask for a short statement of what was not found, for no details of another thing than the one asked about, and for no opening hours at all, general ones included.
5. The chat instructions ask for exactly one question about one thing where the agent asks back.
6. The check `no_markdown` has a rule of its own that uses nothing of the cleaning function. It fails for leftovers of formatting (a heading sign at the start of a line, a pair around words, a link's brackets, a table row) and holds for a sum with an asterisk, a lone sign, a hashtag, a list item and an address.

## Intent

- Goal: a person reading a chat sees no stray formatting signs, gets no unasked facts when something was not found, and can answer a question back with one thing; the evaluation reports the formatting a reader would see and nothing else
- In scope: a function in a small module of its own that removes heading signs at the start of a line and paired signs of emphasis or code around words; its use on the researcher's report (in service, in an evaluation, and on the stand-in's report) and on the answers to a text message and of a background task, before keys are masked; the researcher's instructions (leave out a quoted page's formatting signs; a "not found" of one or two sentences, at most one likely other thing named as another one and without its details, no opening hours); the chat instructions (one question about one thing, the one that changes the answer most); the new rule of `no_markdown`, which also fails for a quotation sign or "* " at the start of a line and for a code fence
- Out of scope: voice answers; `src/homespeaker/instructions.md`; `gateway/`, `telegram/`, `unanswered/`; every case file in `evals/`; removing links, tables, quotations or code fences in the function; changing replies already stored in a conversation's memory; accepting a score of `researcher`; the real-model measurements and the new score of `chat`, which are made by hand after the run
- Assumptions:
  - A1: the rules of criterion 4 apply to a report that did not find the thing asked about (the task says "It gives no opening hours at all then"); a report that found it gives what was asked, opening hours included, also where one detail is missing. If wrong: the researcher drops opening hours, or other details, that a person asked for, and the behaviour about "not found" is rewritten
  - A2: "where the agent asks back" means every question back that the chat instructions allow (a personal matter, a costly unclear detail, an unclear cancel), and the rules of when to ask stay as they are. If wrong: only the question about a personal matter is narrowed, or the rules of when to ask are changed too
  - A3: a text message includes one asked with `homespeaker think` (as `brain.spec.md` defines it), so its answer is cleaned. If wrong: the terminal's answer keeps its signs
  - A4: what is sent and remembered about a background task is the cleaned answer, while a chat's memory keeps a text message's reply as the model wrote it, so the reply's previous exchange may hold signs. If wrong: the previous exchange or a task's remembered message needs another rule
  - A5: `background` has no accepted score (`evals/scores/` holds none), so only `chat` needs a new one. If wrong: a second score is left stale
  - A6: until the new `chat` score is committed, `homespeaker eval-check` fails for `chat`, also in CI on the pull request, and this is accepted (the task says so). If wrong: the run cannot merge before the owner measures

## Existing documents

- `docs/specs/brain.spec.md`: text answers are asked for in English plain text without Markdown (BRAIN-B2), a conversation is remembered (BRAIN-B3), only a research task's report is kept (BRAIN-B11), the previous exchange of a reply (BRAIN-B35), the researcher's instructions on pages and sources (BRAIN-B29 to B32, B36); nothing on removing signs, on "not found" or on the form of a report
- `docs/specs/brain-answers.spec.md`: asking back (BANS-B1 to B7); BANS-B1 says "ask one question", not that it is about one thing or which
- `docs/specs/brain-tasks.spec.md`: a task is instructed on the form of its answer (BTASK-B9), its result is sent and remembered (BTASK-B15 to B17, B22), an unclear cancel is asked about (BTASK-B6)
- `docs/specs/brain-privacy.spec.md`: BREC-B36 masks keys in a reply's tool calls and memory texts
- `docs/specs/brain-evaluation.spec.md`: a stand-in researcher gives the case's report (BEV-B8); a run's answer is what the brain would send (BEV-B11)
- `docs/specs/evaluation.spec.md`: EVAL-B45 and EVAL-AC47, the check `no_markdown`, which fails for any asterisk or backtick
- `docs/specs/evaluation-scores.spec.md`: a changed prompt makes a score stale (SCORE-B11)
- `docs/specs/telegram-bot.spec.md`: the bot sends a message's text unchanged (TGB-B46), so cleaning is the brain's

## Uncertainties

- U1 terms: which underscores around one word are "a single name of code" and stay, when `__init__` and an emphasized `_rain_` or `__rain__` have the same shape? Shapes what the function removes and what `no_markdown` fails for (criteria 1 and 6). Route: owner
- U2 data: is a heading sign after leading spaces still "at the start of a line" for the function and the check (EVAL-B45 allows spaces today)? Detail of the two patterns. Route: plan
- U3 terms: what counts as an address whose signs stay: only one with `http://` or `https://`, or also `www.` and a bare host with a path? Detail of how criteria 3 and 6 are met. Route: plan

## Gaps

- G1 spec gap: removing formatting signs from what the brain's models write (the researcher's report, the answer to a text message and of a background task; what is removed, what stays, before keys are masked; voice answers untouched). Owner: `docs/specs/brain.spec.md`. Searched `docs/specs/` for "Markdown", "formatting", "emphasis", "asterisk", "plain text": only instructions, the check and the bot's unchanged sending. Findable
- G2 existing behaviour: the form the researcher is told to report in (plain text without Markdown, at most 250 words, the answer first), to which the task adds that a quoted page's formatting signs are left out. Owner: `docs/specs/brain.spec.md`. Read `researcher_instructions.md`; the same search and BRAIN-B29 to B36 state none of it. Findable
- G3 spec gap: what a research report says when the thing asked about is not found (one or two sentences, at most one other thing without details, no opening hours). Owner: `docs/specs/brain.spec.md`. Searched `docs/specs/` for "not found", "found nothing", "not find": only stop names, weather places, the stand-in and feature requests. Findable
- G4 spec update: a question back asks exactly one thing, the one that changes the answer most. Owner: `docs/specs/brain-answers.spec.md`, where BANS-B1 and BANS-AC1 ask for "one question" only. Searched `docs/specs/` for "one question", "asks back". Findable
- G5 spec update: what the check `no_markdown` fails for and lets pass. Owner: `docs/specs/evaluation.spec.md`, EVAL-B45 and EVAL-AC47. Findable
- G6 spec update: a chat's memory keeps the model's reply as the model wrote it, while the reply sent is cleaned. Owner: `docs/specs/brain.spec.md`, where BRAIN-B3 and BRAIN-B35 speak of the "answer" without telling the two apart. Findable
- G7 existing behaviour: the answer of a text message, of a background task and of a lone research run has the values of secret settings masked. Owner: `docs/specs/brain-privacy.spec.md`, where BREC-B36 names only tool calls and memory texts. Read `src/homespeaker/brain/assistant.py` lines 310, 329 and 350. Findable
- G8 spec update: the stand-in researcher's report is cleaned as the researcher's is. Owner: `docs/specs/brain-evaluation.spec.md`, where BEV-B8 gives the case's report as it is. Findable

## Owner decisions

- U1: Which underscores around one word stay, because the word is a name of code?
  - Options: a) double underscores around one word stay (`__init__`), single ones around one word are removed (`_rain_`), underscores inside a word always stay; b) every pair of underscores around one word stays, only pairs around several words are removed; c) only a fixed form stays: double underscores around lower-case ASCII letters and underscores, every other pair is removed
  - Default: a
  - If wrong: an emphasis written `__word__` keeps its signs in an answer and passes the check, or a name of code loses or keeps its underscores against the owner's wish

## Route

- Deliver: code
- Route: discovery
