# Agent traces

## Purpose

What holds for every trace of the home's agents, of a turn of the text agent and of a run of the brain alike: where the question was asked, which prompts the model calls were asked with, what they used and what answering cost, how what two programs send makes one trace and a conversation one session, and that a trace which cannot be built harms no question. The own entry of a turn or a run is the one above all its other entries. A trace context names a trace and one of its entries, below which another program adds to that trace: a version `00` `traceparent` of W3C Trace Context, which is `00`, a trace id of 32 and an entry id of 16 lower case hexadecimal digits, neither all zeros, and 2 such digits of flags, joined by `-`. A session name, the value of `session.id` by which Phoenix groups traces into a session, is 32 lower case hexadecimal digits. A spoken conversation is a spoken turn that is given no earlier exchange (TURN-B30) with the spoken turns after it, up to the next that is given none. A chat conversation is the messages of one chat to one running bot up to the end that READ-B6 sets for a chat's conversation. It begins with a message, answered or not, and its end is counted so also while `SPEAKER_CASE_DAYS` is 0 and no exchange is held for a reading (READ-B28).

## Depends on

- `text-agent.spec.md`: a turn and the entry of its trace that is above all others
- `brain-records.spec.md`: a run, its trace, the run's own entry and how a run's outcome shows
- `question-journal.spec.md`: how the cost of model calls is added up and what is recorded of a call
- `voice-turn.spec.md`: a spoken turn and the earlier exchanges that it is given
- `conversation-memory.spec.md`: what an earlier exchange is
- `voice-hand-over.spec.md`: what the gateway gives the brain with a handed-over question
- `follow-up-turn.spec.md`: the follow-up turns that count as meant for the speaker
- `text-agent-instructions.spec.md`: the follow-up instruction
- `prompts.spec.md`: a prompt, its name and how its version is made
- `brain-limits.spec.md`: a closing request and its limits
- `conversation-reading.spec.md`: when a chat's conversation ends
- Outside: Phoenix, which reads a trace, works out costs of its own and groups traces into sessions
- Outside: OpenInference, whose names Phoenix reads in a trace
- Outside: W3C Trace Context, whose `traceparent` form a trace context takes

## Does not own

- The entries of a turn's trace, and when and where it is sent: `text-agent.spec.md`
- The entries of a run's trace, where they lie below the run's own entry, its number of web searches and how a run's outcome shows: `brain-records.spec.md`
- That the trace of a run names no conversation: `brain-privacy.spec.md`
- How the cost of model calls is added up, and the held prices: `question-journal.spec.md`
- The store that keeps the traces: `trace-store.spec.md`
- What the gateway gives the brain, and what it gives the trace of a handed-over turn: `voice-hand-over.spec.md`
- How a message carries a trace context and a session name to the brain: `brain-client.spec.md`
- What the brain does with a trace context or a session name that it cannot use: `brain-records.spec.md`
- Which exchanges a spoken turn is given, and when they are forgotten: `voice-turn.spec.md`
- Which earlier exchange the brain gives its model with a message of a chat: `brain.spec.md`
- That speech not meant for the speaker is not traced: `follow-up-turn.spec.md`
- What a prompt is, its name and how its version is made: `prompts.spec.md`
- What ends a chat's conversation: `conversation-reading.spec.md`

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

WHEN the trace of a turn or a run cannot be built THE program SHALL answer and record the question as it does with no `PHOENIX_API_KEY` set, save that the reply of a run holds the id of its trace.

- GIVEN a trace that cannot be built WHEN `homespeaker ask` has its turn traced THEN the command has printed the answer and exits 0
- GIVEN a run of the brain whose trace cannot be built WHEN it ends THEN its caller gets the reply, and the journal the entry, that they get with no key, save the trace id in the reply

### TRACE-B6 A run joins the trace that its message names

WHEN the brain traces the run of a message that came with a trace context THE brain SHALL send it as part of the trace that the context names, with the run's own entry below the entry that the context names.

- GIVEN a spoken question that is handed over (HAND-B25) and answered with no pending reply WHEN the turn's trace is read THEN it holds the run's entry, with all below it, below the entry of the call of `ask_smart_agent`
- GIVEN a pending reply, so that the turn's part was sent before the run ended WHEN the run's part arrives THEN it joins that trace below the same entry
- GIVEN a handed-over question that is cancelled, or whose run fails WHEN both parts have been sent, in either order, THEN the run lies below that entry, marked as an error (BREC-B9)

### TRACE-B7 A joined trace costs each call once

WHEN one trace holds the entries of a turn and those of a run (TRACE-B6) THE trace SHALL count each of its model calls in the cost on one own entry only, that of the turn or of the run that made the call.

- GIVEN a handed-over question for which the text agent made one model call and the run two WHEN the trace is read THEN the turn's entry holds the cost of the one and the run's entry that of the two

### TRACE-B8 A spoken conversation is one session

WHEN a spoken turn that is given earlier exchanges (TURN-B30) is traced THE trace SHALL give on the turn's own entry, as `session.id`, the session name of the turns that those exchanges come from.

- GIVEN a remembered turn a minute ago WHEN a question is asked, with the wake word or in a follow-up turn meant for the speaker (`follow-up-turn.spec.md`), THEN both traces are in one session
- GIVEN a conversation whose second turn fails WHEN that turn is traced THEN it is in the session of the first one

### TRACE-B9 A turn given nothing remembered begins a session

WHEN a spoken turn that is given no earlier exchange (TURN-B30) is traced THE trace SHALL give on the turn's own entry a `session.id` that no turn before it had.

- GIVEN a remembered turn 6 minutes ago and none since WHEN a question is asked THEN its trace is in another session than that turn's
- GIVEN a first question whose turn fails WHEN the same question is asked a minute later THEN the two traces are in two sessions
- GIVEN a gateway restarted a minute after a remembered turn WHEN a question is asked THEN its trace is in a new session

### TRACE-B10 A run is in the session that its message names

WHEN the brain traces the run of a message that came with a session name THE brain SHALL give that name on the run's own entry as `session.id`.

- GIVEN a spoken question that is handed over (HAND-B26) WHEN both parts have been sent THEN Phoenix shows their one trace in the conversation's session
- GIVEN a turn's part that Phoenix refuses WHEN the run's part arrives THEN Phoenix shows the run in the conversation's session

### TRACE-B11 Only a conversation has a session

WHEN a question of `homespeaker ask`, `think`, `voice-check` or `eval`, or a background task, is traced THE trace SHALL hold no `session.id`.

- GIVEN a question typed for `homespeaker ask` WHEN its trace is read THEN it is in no session

### TRACE-B12 A session name is drawn at random

WHEN the gateway or the bot makes a session name THE program SHALL make it at random, from no name, chat, account, device or time.

- GIVEN two gateways whose devices have the same name WHEN each begins a conversation in the same second THEN the two session names differ

### TRACE-B13 A session name stays out of the log

WHEN the gateway, the bot or the brain writes a log line above the DEBUG level THE program SHALL leave every session name out of that line, in the lines of its libraries too.

- GIVEN `SPEAKER_LOG_LEVEL=INFO` WHEN a spoken question is handed over and answered THEN no line of either program holds the session name

### TRACE-B20 A chat conversation is one session

WHEN a message of the Telegram bot that belongs to a chat conversation begun by an earlier message is traced THE trace SHALL give on the run's own entry, as `session.id`, the session name of that conversation.

- GIVEN a message answered at 9:00 WHEN the chat sends the next at 9:29 THEN both runs are in one session
- GIVEN `SPEAKER_CASE_DAYS=0` and two messages a minute apart WHEN they are traced THEN both runs are in one session

### TRACE-B21 A new chat conversation begins a session

WHEN a message of the Telegram bot that begins a chat conversation is traced THE trace SHALL give on the run's own entry a `session.id` that no trace before it had.

- GIVEN a message answered at 9:00 WHEN the chat sends the next at 9:30 THEN its run is in a new session
- GIVEN a message of 9:00 that fails, with its apology sent at 9:02, WHEN the chat sends the next at 9:30 THEN its run is in a new session
- GIVEN a bot restarted a minute after an answered message WHEN the chat sends the next THEN its run is in a new session

### TRACE-B14 A model call's entry names its prompts

WHEN a trace shows a model call whose request carried prompts or added lines (TRACE-B15) THE trace SHALL give on the call's entry their names as `prompt.id` and their versions as `llm.prompt_template.version`, each joined by commas in the order in which the request carries them.

- GIVEN a follow-up question to the speaker WHEN its trace is read THEN a call's `prompt.id` is `voice-agent,speech-recognition,hand-over,follow-up` and it holds four versions in that order
- GIVEN a chat message with research, of a chat that can start background tasks, WHEN its trace is read THEN the answering model's entries name `chat-agent,chat-tasks` and the researcher's name `researcher`
- GIVEN a request that got no reply WHEN its trace is read THEN its entry names what it carried as an answered one does

### TRACE-B15 A line that the program adds has a name of its own

WHEN a trace names a line that the program adds to a request beside the prompts THE trace SHALL use the line's own fixed name: `speech-recognition` for the line on speech recognition (TURN-B40), `hand-over` for the line on handing a question over (HAND-B5), `follow-up` for the follow-up instruction (AGT-B60), `closing-answer` for the closing line of a run and `closing-report` for that of a research task (BLIM-B9).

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

### TRACE-B22 A trace says how many earlier exchanges the assistant was given

WHEN a turn or a run is traced THE trace SHALL give on the turn's (AGT-B15) or the run's own entry (BREC-B28), in `metadata`, how many earlier exchanges (CONV-B1) the assistant was given with the question, as a number, 0 where it was given none, and with no word of them.

- GIVEN a handed-over spoken question that was given two earlier exchanges (TURN-B30) WHEN its trace is read THEN the turn's own entry and the run's own entry both say 2
- GIVEN a spoken question asked 6 minutes after the last remembered turn WHEN its trace is read THEN the turn's own entry says 0
- GIVEN the second message of a chat WHEN the trace of its run is read THEN the run's own entry says 1

## Acceptance criteria

- TRACE-AC1 (TRACE-B1): The traces of a spoken question, of a question asked of the bot and of questions of `homespeaker ask`, `homespeaker think`, `homespeaker voice-check` and `homespeaker eval` say voice, Telegram, terminal, terminal, terminal and evaluation
- TRACE-AC2 (TRACE-B2): The entry of a call with cache reads and with cache writes of both lifetimes carries the whole input as `llm.token_count.prompt`, the tokens read as `llm.token_count.prompt_details.cache_read` and those written as `llm.token_count.prompt_details.cache_write`, and the entry of a call without one of the two does not carry its name
- TRACE-AC3 (TRACE-B3): The entry of a model call with 2 web searches holds the number 2, and that of a call without one holds no number of searches
- TRACE-AC4 (TRACE-B4): The own entry of a traced turn and of a traced run holds the cost in US dollars that JRN-B9 gives for its model calls, with searches and cache writes of both lifetimes at the repository's prices, and a call without a reply and the tokens of a model with no held price add nothing
- TRACE-AC5 (TRACE-B5): With a trace that cannot be built, `homespeaker ask` prints the answer and exits 0, and a run of the brain gives the reply and the journal entry that it gives without a Phoenix key, save that the reply holds the run's trace id
- TRACE-AC6 (TRACE-B6): The trace of a handed-over question holds the run's own entry, with all below it, below the entry of the call of `ask_smart_agent`, for an answered, a pending, a failed and a cancelled run, whether the run's part or the turn's is sent first
- TRACE-AC7 (TRACE-B7): In a trace that holds a turn and a run, the cost on the turn's own entry is that of the turn's model calls and the cost on the run's own entry that of the run's
- TRACE-AC8 (TRACE-B8, TRACE-B9): The turns of one spoken conversation, the follow-ups meant for the speaker included, hold one `session.id`, and a turn after the quiet time, after a first turn that failed or after a restart of the gateway holds another
- TRACE-AC9 (TRACE-B10): The run's own entry of a handed-over question holds the `session.id` of the turn that asked, also when the turn's part is not stored
- TRACE-AC10 (TRACE-B11): The traces of `homespeaker ask`, `think`, `voice-check` and `eval` and of a background task hold no `session.id`
- TRACE-AC11 (TRACE-B12): Two conversations that begin at the same time on devices of the same name have different session names of 32 lower case hexadecimal digits, and no name of a spoken or chat conversation is made from a name, a chat, an account, a device or a time
- TRACE-AC12 (TRACE-B13): With `SPEAKER_LOG_LEVEL=INFO`, no log line of the gateway, the bot or the brain holds a session name, after answered and handed-over questions
- TRACE-AC21 (TRACE-B20, TRACE-B21): The messages of one chat conversation share one session name, and a message sent after its end (READ-B6) or after a restart of the bot begins another, also with `SPEAKER_CASE_DAYS=0`
- TRACE-AC13 (TRACE-B14): The entry of a model call holds the names of the prompts and added lines that its request carried as `prompt.id` and their versions as `llm.prompt_template.version`, comma-joined in the request's order
- TRACE-AC14 (TRACE-B14): Two calls whose requests carried different sets of prompts and added lines differ in `prompt.id` or `llm.prompt_template.version`
- TRACE-AC15 (TRACE-B15): The line on speech recognition, the line on handing a question over, the follow-up instruction and the two closing lines are named `speech-recognition`, `hand-over`, `follow-up`, `closing-answer` and `closing-report`
- TRACE-AC16 (TRACE-B16): The version of an added line is made from its words as a prompt's is from its text, and changes when the words change
- TRACE-AC17 (TRACE-B17): The entry of a summary request, and that of a call for which no prompt was read, hold neither `prompt.id` nor `llm.prompt_template.version`
- TRACE-AC18 (TRACE-B18): After a prompt's file is edited between a model call and the sending of the trace, the call's entry holds the version of the text that was sent
- TRACE-AC19 (TRACE-B19): The own entry of a traced turn and of a traced run holds in `metadata` under `prompts` the name and version of each prompt that a request carried, the researcher's included, and of no other
- TRACE-AC20 (TRACE-B19): A turn that sent two texts of one prompt holds both versions under that prompt's name
- TRACE-AC22 (TRACE-B22): The own entry of a traced turn and of a traced run holds the number of earlier exchanges that the assistant was given, 0 where it was given none, and no word of them
