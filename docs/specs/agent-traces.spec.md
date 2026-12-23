# Agent traces

## Purpose

What holds for every trace of the home's agents, of a turn of the text agent and of a run of the brain alike: where it says the question was asked, what it says the model calls used and what answering cost, and that a trace which cannot be built harms no question. The own entry of a turn or a run is the one above all its other entries.

## Depends on

- `text-agent.spec.md`: a turn and the entry of its trace that is above all others
- `brain-records.spec.md`: a run, its trace and the run's own entry
- `question-journal.spec.md`: how the cost of model calls is added up and what is recorded of a call
- Outside: Phoenix, which reads a trace and works out costs of its own
- Outside: OpenInference, whose names Phoenix reads in a trace

## Does not own

- The entries of a turn's trace, and when and where it is sent: `text-agent.spec.md`
- The entries of a run's trace, where they lie, its number of web searches and how a run's outcome shows: `brain-records.spec.md`
- That the trace of a run names no conversation: `brain-records.spec.md`
- That the trace of a question asked of the bot names no account, chat or conversation: `telegram-bot.spec.md`
- How the cost of model calls is added up, and the held prices: `question-journal.spec.md`
- The store that keeps the traces: `trace-store.spec.md`

## Behaviours

### TRACE-B1 A trace says where its question came from

WHEN a turn or a run is traced THE trace SHALL say which of voice, Telegram, terminal and evaluation its question came from.

- GIVEN a question spoken to the device, one asked of the bot and one that `homespeaker eval` asks WHEN their traces are read THEN they say voice, Telegram and evaluation
- GIVEN a question typed for `homespeaker ask` or `homespeaker think`, or a recording run through `homespeaker voice-check`, WHEN its trace is read THEN it says terminal
- GIVEN a message of Telegram and a voice question that the brain works on WHEN the traces of their runs are read THEN they say Telegram and voice
- GIVEN a background task that a message of Telegram started WHEN its trace is read THEN it says Telegram

### TRACE-B2 A model call's entry shows its cached tokens

WHEN a trace shows a model call THE trace SHALL give on its entry the tokens read from the prompt cache and those written to it as parts of the call's input tokens, under the names by which Phoenix reads them, leaving out a number that is zero.

- GIVEN a call of 1,500 input tokens, of which 1,000 were read from the cache and 200 written to it, WHEN its entry is read THEN it shows an input of 1,500 with those 1,000 and 200 as parts of it
- GIVEN a call that wrote 200 tokens to be kept for 5 minutes and 300 for 1 hour (JRN-B8) WHEN its entry is read THEN it shows 500 written
- GIVEN a call that read the cache and wrote nothing to it WHEN its entry is read THEN it shows the tokens read and no number of tokens written

### TRACE-B3 A model call's entry shows its web searches

WHEN a model call that a trace shows ran web searches THE trace SHALL give their number on that call's entry.

- GIVEN a model call that ran 2 searches WHEN its entry is read THEN it shows 2 searches
- GIVEN a model call that ran none WHEN its entry is read THEN it shows no number of searches

### TRACE-B4 A turn's or a run's own entry holds its cost

WHEN a turn or a run is traced THE trace SHALL give on the turn's (AGT-B15) or the run's own entry (BREC-B28) its cost in US dollars, added up from its model calls as JRN-B9 does at the prices that the repository holds, so that the tokens of a model with no held price add nothing.

- GIVEN a run whose calls ran 2 web searches and wrote to the cache for 1 hour WHEN its trace is read THEN its cost counts 0.02 dollars for the searches and those tokens at the price of 1 hour, while Phoenix, which has no price for a search and one price for a write, shows other costs for the calls
- GIVEN a model for which Phoenix's own list holds another price than the repository, for the tokens read from the cache alone or for all, or none, WHEN its trace is read THEN the entry holds the cost at the repository's price, not the one that Phoenix shows
- GIVEN `SPEAKER_LLM_MODEL` naming a model with no held price WHEN a turn of it is traced THEN the turn's entry holds a cost of 0

### TRACE-B5 A trace that cannot be built harms no question

WHEN the trace of a turn or a run cannot be built THE program SHALL answer and record the question as it does with no `PHOENIX_API_KEY` set.

- GIVEN a trace that cannot be built WHEN `homespeaker ask` has its turn traced THEN the command has printed the answer and exits 0
- GIVEN a run of the brain whose trace cannot be built WHEN it ends THEN its caller gets the reply, and the journal the entry, that they get with no key

## Acceptance criteria

- TRACE-AC1 (TRACE-B1): The traces of a spoken question, of a question asked of the bot and of questions of `homespeaker ask`, `homespeaker think`, `homespeaker voice-check` and `homespeaker eval` say voice, Telegram, terminal, terminal, terminal and evaluation
- TRACE-AC2 (TRACE-B2): The entry of a call with cache reads and with cache writes of both lifetimes carries the whole input as `llm.token_count.prompt`, the tokens read as `llm.token_count.prompt_details.cache_read` and those written as `llm.token_count.prompt_details.cache_write`, and the entry of a call without one of the two does not carry its name
- TRACE-AC3 (TRACE-B3): The entry of a model call with 2 web searches holds the number 2, and that of a call without one holds no number of searches
- TRACE-AC4 (TRACE-B4): The own entry of a traced turn and of a traced run holds the cost in US dollars that JRN-B9 gives for its model calls, with searches and cache writes of both lifetimes at the repository's prices, and a call without a reply and the tokens of a model with no held price add nothing
- TRACE-AC5 (TRACE-B5): With a trace that cannot be built, `homespeaker ask` prints the answer and exits 0, and a run of the brain gives the reply and the journal entry that it gives without a Phoenix key
