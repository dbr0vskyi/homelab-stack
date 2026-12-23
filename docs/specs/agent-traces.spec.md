# Agent traces

## Purpose

What holds for every trace of the home's agents, of a turn of the text agent and of a run of the brain alike: where it says the question was asked, what it says the model calls used and what answering cost, and that a trace which cannot be built harms no question. The own entry of a turn or a run is the one above all its other entries.

## Depends on

- `text-agent.spec.md`: a turn and the entry of its trace that is above all others
- `brain-records.spec.md`: a run, its trace and that the trace names no conversation
- `question-journal.spec.md`: how the cost of model calls is added up and what is recorded of a call
- Outside: Phoenix, which reads a trace and works out costs of its own
- Outside: OpenInference, whose names Phoenix reads in a trace

## Does not own

- The entries of a turn's trace, and when and where it is sent: `text-agent.spec.md`
- The entries of a run's trace, where they lie, its number of web searches and how a run's outcome shows: `brain-records.spec.md`
- That a trace of a question asked of the bot names no account or chat: `telegram-bot.spec.md`
- How the cost of model calls is added up, and the held prices: `question-journal.spec.md`
- The store that keeps the traces: `trace-store.spec.md`

## Behaviours

### TRACE-B1 A trace says where its question came from

WHEN a turn or a run is traced THE trace SHALL say which of voice, Telegram, terminal and evaluation its question came from, without saying which conversation, chat or account.

- GIVEN a question spoken to the device, one asked of the bot and one that `homespeaker eval` asks WHEN their traces are read THEN they say voice, Telegram and evaluation
- GIVEN a question typed for `homespeaker ask` or `homespeaker think`, or a recording run through `homespeaker voice-check`, WHEN its trace is read THEN it says terminal
- GIVEN a message of a chat to the brain WHEN the trace of its run is read THEN it says Telegram and holds no name of the conversation (BREC-B8)

### TRACE-B2 A model call's entry shows its cached tokens

WHEN a model call that a trace shows read input from the prompt cache or wrote input to it THE trace SHALL give on that call's entry the tokens read and the tokens written, as parts of the call's input tokens, under the names by which Phoenix reads them.

- GIVEN a call of 1,500 input tokens, of which 1,000 were read from the cache and 200 written to it, WHEN its entry is read THEN it shows an input of 1,500 with those 1,000 and 200 as parts of it
- GIVEN a call that wrote 200 tokens to be kept for 5 minutes and 300 for 1 hour (JRN-B8) WHEN its entry is read THEN it shows 500 written
- GIVEN a call that neither read the cache nor wrote to it WHEN its entry is read THEN it shows no cached token

### TRACE-B3 A model call's entry shows its web searches

WHEN a model call that a trace shows ran web searches THE trace SHALL give their number on that call's entry.

- GIVEN a model call that ran 2 searches WHEN its entry is read THEN it shows 2 searches
- GIVEN a model call that ran none WHEN its entry is read THEN it shows no number of searches

### TRACE-B4 A turn's or a run's own entry holds its cost

WHEN a turn or a run is traced THE trace SHALL give on the turn's (AGT-B15) or the run's own entry its cost in US dollars, added up from its model calls as JRN-B9 does at the prices that the repository holds.

- GIVEN a run whose calls ran 2 web searches WHEN its trace is read THEN its cost counts 0.02 dollars for them, and the costs that Phoenix shows for the calls count nothing for a search, for which Phoenix has no price
- GIVEN a call that wrote to the cache for 1 hour WHEN its trace is read THEN the cost counts those tokens at the price of 1 hour, and Phoenix, which reads one number of written tokens, counts them at its one price for a write
- GIVEN a model for which Phoenix's own list holds another price than the repository, or none, WHEN its trace is read THEN the two costs differ

### TRACE-B5 A trace that cannot be built harms no question

WHEN the trace of a turn or a run cannot be built THE program SHALL answer and record the question as it does with no `PHOENIX_API_KEY` set.

- GIVEN a trace that cannot be built WHEN `homespeaker ask` has its turn traced THEN the command has printed the answer and exits 0
- GIVEN a run of the brain whose trace cannot be built WHEN it ends THEN its caller gets the reply, and the journal the entry, that they get with no key

## Acceptance criteria

- TRACE-AC1 (TRACE-B1): The traces of a spoken question, of a question asked of the bot and of questions of `homespeaker ask`, `homespeaker think`, `homespeaker voice-check` and `homespeaker eval` say voice, Telegram, terminal, terminal, terminal and evaluation, and none holds a conversation's name or an account's number
- TRACE-AC2 (TRACE-B2): The entry of a call with cache reads and with cache writes of both lifetimes carries the whole input as `llm.token_count.prompt`, the tokens read as `llm.token_count.prompt_details.cache_read` and those written as `llm.token_count.prompt_details.cache_write`, and the entry of a call without either carries neither name
- TRACE-AC3 (TRACE-B3): The entry of a model call with 2 web searches holds the number 2, and that of a call without one holds no number of searches
- TRACE-AC4 (TRACE-B4): The own entry of a traced turn and of a traced run holds the cost in US dollars that JRN-B9 gives for its model calls, with searches and cache writes of both lifetimes at the repository's prices, and a call without a reply adds nothing
- TRACE-AC5 (TRACE-B5): With a trace that cannot be built, `homespeaker ask` prints the answer and exits 0, and a run of the brain gives the reply and the journal entry that it gives without a Phoenix key
