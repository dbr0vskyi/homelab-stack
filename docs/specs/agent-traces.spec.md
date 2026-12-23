# Agent traces

## Purpose

What holds for every trace of the home's agents, of a turn of the text agent and of a run of the brain alike: where it says the question was asked, which prompts its model calls were asked with, what it says they used and what answering cost, and that a trace which cannot be built harms no question. The own entry of a turn or a run is the one above all its other entries.

## Depends on

- `text-agent.spec.md`: a turn and the entry of its trace that is above all others
- `text-agent-instructions.spec.md`: the follow-up instruction
- `brain-records.spec.md`: a run, its trace and the run's own entry
- `question-journal.spec.md`: how the cost of model calls is added up and what is recorded of a call
- `prompts.spec.md`: a prompt, its name and how its version is made
- `voice-hand-over.spec.md`: the line that the gateway adds for a hand-over
- `brain-limits.spec.md`: a closing request and its limits
- Outside: Phoenix, which reads a trace and works out costs of its own
- Outside: OpenInference, whose names Phoenix reads in a trace

## Does not own

- The entries of a turn's trace, and when and where it is sent: `text-agent.spec.md`
- The entries of a run's trace, where they lie, its number of web searches and how a run's outcome shows: `brain-records.spec.md`
- That the trace of a run names no conversation: `brain-records.spec.md`
- How the cost of model calls is added up, and the held prices: `question-journal.spec.md`
- The store that keeps the traces: `trace-store.spec.md`
- What a prompt is, its name and how its version is made: `prompts.spec.md`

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

### TRACE-B14 A model call's entry names its prompts

WHEN a trace shows a model call whose request carried prompts or added lines (TRACE-B15) THE trace SHALL give on the call's entry their names as `prompt.id` and their versions as `llm.prompt_template.version`, each joined by commas in the order in which the request carries them.

- GIVEN a follow-up question to which the gateway added its line WHEN its trace is read THEN a call's `prompt.id` is `voice-agent,hand-over,follow-up` and it holds three versions in that order
- GIVEN a chat message with research, of a chat that can start background tasks, WHEN its trace is read THEN the answering model's entries name `chat-agent,chat-tasks` and the researcher's name `researcher`
- GIVEN a request that got no reply WHEN its trace is read THEN its entry names what it carried as an answered one does

### TRACE-B15 A line that the program adds has a name of its own

WHEN a trace names a line that the program adds to a request beside the prompts THE trace SHALL use the line's own fixed name: `hand-over` for the gateway's (HAND-B5), `follow-up` for the follow-up instruction (AGT-B60), `closing-answer` for the closing line of a run and `closing-report` for that of a research task (BLIM-B9).

- GIVEN a voice question whose closing request carries that line WHEN the request's entry is read THEN `prompt.id` is `voice-research,closing-answer`
- GIVEN a research task whose closing request carries that line WHEN the request's entry is read THEN `prompt.id` is `researcher,closing-report`
- GIVEN a closing request that carries no such line because a web search is still open WHEN its entry is read THEN no closing line is named

### TRACE-B16 An added line's version is made from its words

WHEN a trace names the version of an added line (TRACE-B15) THE trace SHALL give a version made from the words of the line that was sent, in the way that a prompt's is made from its text (PRM-B6).

- GIVEN a traced follow-up and then other words for the follow-up instruction WHEN a later follow-up is traced THEN the two traces hold different versions of `follow-up`

### TRACE-B17 A request with no prompt names none

WHEN a model call's request carried no prompt and no added line THE trace SHALL give its entry neither `prompt.id` nor `llm.prompt_template.version`.

- GIVEN a long conversation that is summarized before a message is answered WHEN its trace is read THEN the summary's entry names nothing and the entries after it name `chat-agent`
- GIVEN a voice turn that failed because its prompt could not be read WHEN its trace is read THEN its failed call's entry names nothing

### TRACE-B18 A trace names the version that was sent

WHEN a prompt's file changes while a turn or a run is under way THE trace SHALL give for each model call the version of the text that the call's request carried.

- GIVEN a prompt edited between a call and the sending of the trace WHEN the trace is read THEN the entry holds the version of the text that was sent, not of the file as it is then

### TRACE-B19 A turn's or a run's own entry lists its prompts

WHEN a turn or a run is traced THE trace SHALL give on the turn's (AGT-B15) or run's own entry (BREC-B28), in `metadata`, an object `prompts` that maps the name of each prompt that one of its model requests carried to the version sent, or to both, joined by a comma, where two texts of it were sent.

- GIVEN a chat message with research WHEN its trace is read THEN `prompts` holds `chat-agent` and `researcher`, and a message answered without research holds no `researcher`
- GIVEN a follow-up question WHEN its turn is traced THEN `prompts` holds `voice-agent` and no `follow-up`, which is no prompt
- GIVEN a handed-over turn whose prompt was edited between its two askings (HAND-B15) WHEN it is traced THEN `prompts` holds both versions of `voice-agent`

## Acceptance criteria

- TRACE-AC1 (TRACE-B1): The traces of a spoken question, of a question asked of the bot and of questions of `homespeaker ask`, `homespeaker think`, `homespeaker voice-check` and `homespeaker eval` say voice, Telegram, terminal, terminal, terminal and evaluation
- TRACE-AC2 (TRACE-B2): The entry of a call with cache reads and with cache writes of both lifetimes carries the whole input as `llm.token_count.prompt`, the tokens read as `llm.token_count.prompt_details.cache_read` and those written as `llm.token_count.prompt_details.cache_write`, and the entry of a call without one of the two does not carry its name
- TRACE-AC3 (TRACE-B3): The entry of a model call with 2 web searches holds the number 2, and that of a call without one holds no number of searches
- TRACE-AC4 (TRACE-B4): The own entry of a traced turn and of a traced run holds the cost in US dollars that JRN-B9 gives for its model calls, with searches and cache writes of both lifetimes at the repository's prices, and a call without a reply and the tokens of a model with no held price add nothing
- TRACE-AC5 (TRACE-B5): With a trace that cannot be built, `homespeaker ask` prints the answer and exits 0, and a run of the brain gives the reply and the journal entry that it gives without a Phoenix key
- TRACE-AC13 (TRACE-B14): The entry of a model call holds the names of the prompts and added lines that its request carried as `prompt.id` and their versions as `llm.prompt_template.version`, comma-joined in the request's order
- TRACE-AC14 (TRACE-B14): Two calls whose requests carried different sets of prompts and added lines differ in `prompt.id` or `llm.prompt_template.version`
- TRACE-AC15 (TRACE-B15): The gateway's line, the follow-up instruction and the two closing lines are named `hand-over`, `follow-up`, `closing-answer` and `closing-report`
- TRACE-AC16 (TRACE-B16): The version of an added line is made from its words as a prompt's is from its text, and changes when the words change
- TRACE-AC17 (TRACE-B17): The entry of a summary request, and that of a call for which no prompt was read, hold neither `prompt.id` nor `llm.prompt_template.version`
- TRACE-AC18 (TRACE-B18): After a prompt's file is edited between a model call and the sending of the trace, the call's entry holds the version of the text that was sent
- TRACE-AC19 (TRACE-B19): The own entry of a traced turn and of a traced run holds in `metadata` under `prompts` the name and version of each prompt that a request carried, the researcher's included, and of no other
- TRACE-AC20 (TRACE-B19): A turn that sent two texts of one prompt holds both versions under that prompt's name
