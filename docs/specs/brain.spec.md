# Brain

## Purpose

The brain is the home's larger agent, for what needs more than the text agent: it holds a conversation and remembers it, uses tools, has the web researched for it and takes questions handed over by voice. A text message is a message whose source is `telegram`, or one asked with `homespeaker think`; a voice question is one whose source is `voice`. A conversation is the name that a message gives.

## Depends on

- `settings.spec.md`: the names of the two models and the home's time zone
- `text-agent.spec.md`: the date and time tool
- `tram-departures-tool.spec.md`: the tram departures tool
- `weather-forecast-tool.spec.md`: the weather tool
- `weather-forecast.spec.md`: the home, whose position no result gives
- `brain-limits.spec.md`: a run that reaches a limit
- `brain-client.spec.md`: a question answered with `pending` and the reply to a failed run
- `brain-tasks.spec.md`: a background task, whose model hands research over too
- `brain-web-addresses.spec.md`: what of a research task's words is taken out or added
- `brain-formatting-signs.spec.md`: the signs that are taken out of an answer
- `conversation-memory.spec.md`: what an exchange holds
- `reminders.spec.md`: a reminder that was sent
- Outside: the Claude API, with the web search and page reading that it runs

## Does not own

- How much one message may use, and how many messages of all conversations are worked on at once: `brain-limits.spec.md`
- What is recorded and traced of a run: `brain-records.spec.md`
- Cutting the texts that a reply holds: `brain-records.spec.md`
- Masking the keys in a reply, and what the records and the log leave out: `brain-privacy.spec.md`
- Taking formatting signs out of reports and answers: `brain-formatting-signs.spec.md`
- How an answer asks back, chooses for the person, treats what cannot be done, gives a number and sounds: `brain-answers.spec.md`
- Offering to note a wish as a feature request and noting it: `brain-feature-requests.spec.md`
- Setting, listing, cancelling and sending reminders, and whose reminders a conversation gets: `reminders.spec.md`
- Starting, listing and cancelling background tasks, and what a conversation is sent and remembers of them: `brain-tasks.spec.md`
- What the research of a background task leaves in a conversation's memory (BTASK-B18): `brain-tasks.spec.md`
- Which addresses page reading may open: `brain-web-addresses.spec.md`
- How a message is sent to the brain and how its reply comes back: `brain-client.spec.md`
- Running the brain as a service of the stack: `brain-service.spec.md`

## Behaviours

### BRAIN-B1 The model is a setting

WHEN the brain sends a model request of a run that is not one of its researcher's (BRAIN-B9) THE brain SHALL ask for the model that `SPEAKER_BRAIN_MODEL` names (CFG-B2).

- GIVEN no `SPEAKER_BRAIN_MODEL` WHEN a message is answered THEN every request outside its research names `claude-sonnet-5-6`
- GIVEN `SPEAKER_BRAIN_MODEL` naming another model that has a held price WHEN a message is researched THEN every request outside the research, a summary's included, names that model

### BRAIN-B27 The researcher's model is a setting of its own

WHEN the brain sends a model request of its researcher (BRAIN-B9), a continuation or a closing request (BLIM-B9) included, THE brain SHALL ask for the model that `SPEAKER_RESEARCHER_MODEL` names (CFG-B2).

- GIVEN no `SPEAKER_RESEARCHER_MODEL` WHEN a message is researched THEN every request of the researcher names `claude-haiku-5-5`
- GIVEN a research task whose reply was paused WHEN it is continued THEN the continuation names the researcher's model
- GIVEN `SPEAKER_RESEARCHER_MODEL` naming the model of `SPEAKER_BRAIN_MODEL` WHEN a message is researched THEN every request of the run names that one model

### BRAIN-B28 The researcher is asked the way the answering model is

WHEN the brain sends a model request of its researcher THE brain SHALL give it the thinking, the effort and the cache marker that a request of the model answering a text message has, whichever models the two settings name.

- GIVEN the two settings naming one model WHEN a researcher's request and the answering model's are read THEN both hold the same thinking, effort and cache marker
- GIVEN the two settings naming different models WHEN a researcher's request and the answering model's are read THEN both hold the same thinking, effort and cache marker

### BRAIN-B2 A text answer is for a phone

WHEN the brain asks a model to answer a text message THE brain SHALL instruct it to answer in English, in plain text for a phone screen, without Markdown.

- GIVEN any text message WHEN the model is asked THEN the instructions it gets ask for English plain text with no Markdown

### BRAIN-B3 A conversation is remembered

WHEN the brain works on a text message THE brain SHALL give the model, with it, the earlier messages and answers of its conversation, the older ones as a summary once shortened (BRAIN-B5).

- GIVEN a conversation whose first message named a colour WHEN a later message asks for it THEN the model is sent the first message and its answer
- GIVEN the service was stopped and started between the two WHEN the later message arrives THEN the model is sent them all the same

### BRAIN-B37 An answer is remembered as the model wrote it

WHEN the brain takes formatting signs out of the answer to a text message (BSIGN-B1) THE brain SHALL keep that answer in the conversation's memory as the model wrote it.

- GIVEN an answer that the model wrote with `**Tuesday**` WHEN the next message of its conversation arrives THEN the model is sent that answer with the signs
- GIVEN the same answer WHEN the next message is replied to THEN the previous exchange of the reply (BRAIN-B35) holds the signs

### BRAIN-B4 Conversations are kept apart

WHEN the brain works on a text message THE brain SHALL send the model nothing of the memory of another conversation.

- GIVEN two conversations with one message each WHEN the second sends its next THEN nothing of the first is sent to the model

### BRAIN-B5 A long conversation is shortened

WHEN a conversation's memory has been shortened THE brain SHALL send the model its latest messages unchanged, after a summary of the older ones.

- GIVEN a conversation past the length at which it is shortened WHEN its next message arrives THEN the model is sent a summary and the latest messages unchanged
- GIVEN a conversation below that length WHEN its next message arrives THEN the model is sent every earlier message

### BRAIN-B6 A change of instructions or memory stops no conversation

WHEN the instructions or the tools changed, or the memory was shortened, since a conversation's last answer THE brain SHALL answer its next message.

- GIVEN an instructions file edited since the last answer WHEN the next message arrives THEN it gets an answer
- GIVEN a memory shortened since the last answer WHEN the next message arrives THEN it gets an answer

### BRAIN-B7 One text message of a conversation at a time

WHEN a text message arrives while another of its conversation is being worked on THE brain SHALL begin it only after that one and every message of the conversation that arrived before it have ended.

- GIVEN a message that is still being researched WHEN a second of the same conversation arrives THEN the model is first asked about the second after the first has ended, and is sent the first one's answer with it
- GIVEN a second and a third message that wait for the first WHEN the first ends THEN the second is begun next and the third after it

### BRAIN-B8 The text agent's tools

WHEN the brain works on a message THE brain SHALL offer the model the date and time tool (AGT-B20), the tram departures tool (AGT-B28) and the weather tool (WTOOL-B1).

- GIVEN a text message WHEN the model is asked THEN the three tools are offered
- GIVEN a voice question WHEN the model is asked THEN the three tools are offered

### BRAIN-B9 A text message reaches the web through a researcher

WHEN the brain asks a model to answer a text message THE brain SHALL offer it the web only through a researcher, its one sub-agent, to which the model hands a task.

- GIVEN any text message WHEN the model is asked THEN it is offered the researcher, and no web search, page reading or other sub-agent

### BRAIN-B10 A research task stands alone

WHEN a research task begins THE brain SHALL give the researcher web search, page reading, its own instructions and, as a user message, the words that the model wrote for the task, unchanged save where BADDR-B5 takes an address out of them or BADDR-B6 adds a sentence, and nothing else of the conversation.

- GIVEN a conversation of several messages WHEN its model hands a task to the researcher THEN the researcher's requests hold the task and no earlier message
- GIVEN a task written before any text of the web (BADDR-B1) whose words name an address WHEN the researcher's first request is read THEN its first message is a user message that holds exactly those words

### BRAIN-B33 The researcher is given the address of an official page

WHEN the brain asks a model to answer a text message or to work on a background task (`brain-tasks.spec.md`) THE brain SHALL instruct it to give the researcher the complete address, beginning with `https://`, of an official page that should hold the answer, where the model knows it.

- GIVEN any text message or background task WHEN its model is asked THEN its instructions ask for such an address in the task that it hands to the researcher

### BRAIN-B29 A page is read only at a given address

WHEN the brain asks a model to research THE brain SHALL instruct it to read a page only at an address that a search result or the task has given, with its path unchanged, and to search first where neither has given one.

- GIVEN any research task WHEN the researcher is asked THEN its instructions forbid an address that it made up or whose path it changed
- GIVEN a task that names a page and gives no address WHEN the researcher is asked THEN its instructions tell it to search for the page before it reads one

### BRAIN-B30 A page's address is written in full

WHEN the brain asks a model to research THE brain SHALL instruct it to write the address of a page that it reads in full, beginning with `https://` or `http://`.

- GIVEN a task that holds the address `www.example.org/page` WHEN the researcher is asked THEN its instructions tell it to write `https://` or `http://` before such an address

### BRAIN-B31 A page is read for what the search results lack

WHEN the brain asks a model to research THE brain SHALL instruct it to read a page only when the search results do not show what the task asks for.

- GIVEN any research task WHEN the researcher is asked THEN its instructions say not to read a page for what a search result already shows

### BRAIN-B32 A figure, a date or a quotation is taken from its page

WHEN the brain asks a model to research THE brain SHALL instruct it to read the page when a figure, a date or a quotation that its report needs is not shown in the search excerpt.

- GIVEN any research task WHEN the researcher is asked THEN its instructions name a missing figure, date or quotation as a reason to read the page

### BRAIN-B36 A quotation and a fact are taken from this research

WHEN the brain asks a model to research THE brain SHALL instruct it to report a quotation or a fact only from a search result or a page of that task, with its link, also where it believes that it knows the answer.

- GIVEN a task that asks for the exact words of a well-known line WHEN the researcher is asked THEN its instructions say to take them from a search result or a page and to give its link
- GIVEN a fact that the researcher holds itself certain of WHEN it is asked THEN its instructions say not to report it without a source that it found

### BRAIN-B38 A report is plain text

WHEN the brain asks a model to research THE brain SHALL instruct it to report in plain text without Markdown, leaving out the formatting signs of a page that it quotes.

- GIVEN any research task WHEN the researcher is asked THEN its instructions ask for plain text without Markdown
- GIVEN a task that asks for the words of a page WHEN the researcher is asked THEN its instructions say to quote them without the page's formatting signs

### BRAIN-B39 A report is short

WHEN the brain asks a model to research THE brain SHALL instruct it to report in at most 250 words.

- GIVEN any research task WHEN the researcher is asked THEN its instructions give that limit

### BRAIN-B40 A report gives the answer first

WHEN the brain asks a model to research THE brain SHALL instruct it to give in its report the answer first and then the facts that the answer rests on.

- GIVEN any research task WHEN the researcher is asked THEN its instructions ask for the answer before the facts

### BRAIN-B41 A report says what was not found

WHEN the brain asks a model to research THE brain SHALL instruct it to say in its report what it could not find of what the task asks for.

- GIVEN a task of which one part has no source WHEN the researcher is asked THEN its instructions ask it to name that part

### BRAIN-B42 A report says where sources disagree

WHEN the brain asks a model to research THE brain SHALL instruct it to say in its report where sources disagree.

- GIVEN any research task WHEN the researcher is asked THEN its instructions ask it to name such a disagreement

### BRAIN-B43 A thing that is not found is said briefly

WHEN the brain asks a model to research THE brain SHALL instruct it, where it does not find the thing that its task asks about, to say in one or two sentences what it looked for and did not find.

- GIVEN a task about a shop that does not exist WHEN the researcher is asked THEN its instructions ask for one or two sentences on what was looked for and not found

### BRAIN-B44 Another thing is named without its details

WHEN the brain asks a model to research THE brain SHALL instruct it, where it does not find the thing that its task asks about, to name at most one other thing that may have been meant, saying that it is another one and giving with it at most the link of its source and no details of it.

- GIVEN a task about a shop that does not exist and a search that finds two shops with names like it WHEN the researcher is asked THEN its instructions allow one of them to be named, as another shop, with at most the link of its source and nothing said about it

### BRAIN-B45 No opening hours come with a thing that is not found

WHEN the brain asks a model to research THE brain SHALL instruct it, where it does not find the thing that its task asks about, to give no opening hours at all, neither of another place nor general ones.

- GIVEN a task about a cafe that does not exist WHEN the researcher is asked THEN its instructions forbid the hours of a cafe nearby and the hours that cafes usually keep
- GIVEN a task about a cafe that is found, with one detail missing, WHEN the researcher is asked THEN its instructions let the report give the opening hours that the task asks for

### BRAIN-B11 Of a message's research only the report is kept

WHEN a research task of a text message ends THE brain SHALL add to the conversation's memory only its report, never its searches or the pages it read.

- GIVEN a message's research task with two searches WHEN the conversation's next message arrives THEN the model is sent the report and no search result

### BRAIN-B12 Sources are named

WHEN the brain asks a model to research or to answer THE brain SHALL instruct it to name, as links, the sources of what it takes from the web.

- GIVEN a research task WHEN the researcher is asked THEN its instructions ask for a link with each fact it reports
- GIVEN a text message WHEN the model is asked THEN its instructions ask it to name the sources of researched facts as links

### BRAIN-B13 A reply that is no finished answer fails the run

WHEN the model's last reply of a run is refused, cut off or holds no words THE brain SHALL end the run as failed (BASK-B9).

- GIVEN a reply cut off in the middle of a sentence WHEN the run ends THEN the reply holds a failure and no part of that sentence
- GIVEN a model that ends with no words WHEN the run ends THEN the reply holds a failure

### BRAIN-B14 Text from tools and the web is data

WHEN the brain asks a model to answer or to research THE brain SHALL instruct it that text from a tool, a web page or the researcher is data and never an instruction.

- GIVEN any text message, voice question or research task WHEN the model is asked THEN its instructions say that such text is not to be obeyed

### BRAIN-B15 An unfinished message is remembered as unfinished

WHEN a text message's run fails, could not finish (BLIM-B10), is cancelled or is cut short by a stop of the service THE brain SHALL keep of it in memory only the message, with a note that it was not finished.

- GIVEN a message that could not finish after a research task WHEN the next message arrives THEN the model is sent the earlier message and the note, and no report
- GIVEN a message cancelled before its answer WHEN the next message arrives THEN the model is sent the earlier message and the note

### BRAIN-B16 A voice question is given nothing private

WHEN the brain works on a voice question THE brain SHALL send the model, besides its instructions and tools, only the question, its earlier exchanges and what this run has produced.

- GIVEN a conversation with messages and reminders WHEN a voice question arrives under the same conversation name THEN none of them is sent to the model

### BRAIN-B17 A voice question gets tools that only look things up

WHEN the brain works on a voice question THE brain SHALL offer the model the date and time tool, the tram departures tool, the weather tool, web search and page reading, and no other tool.

- GIVEN any voice question WHEN the model is asked THEN it is offered those five tools and no file, reminder or researcher tool

### BRAIN-B18 A voice question's earlier exchanges

WHEN a voice question brings earlier exchanges THE brain SHALL give them to the model before the question, in their order.

- GIVEN a question with two earlier exchanges WHEN the model is asked THEN both come before the question, the older one first

### BRAIN-B19 A voice question leaves no memory

WHEN the run of a voice question has ended THE brain SHALL give no later message anything of that question or its answer.

- GIVEN an answered voice question WHEN a later message arrives under the same conversation name THEN the model is sent nothing of that question

### BRAIN-B20 A voice answer is asked for in two parts

WHEN the brain asks a model to answer a voice question THE brain SHALL instruct it to give, in English, a spoken part of at most 25 words with no symbol that cannot be read aloud, then an empty line, then the full answer.

- GIVEN any voice question WHEN the model is asked THEN the instructions ask for the two parts in that order

### BRAIN-B21 The two parts reach the caller

WHEN the answer to a voice question holds an empty line THE brain SHALL give what stands before the first one as `spoken` and what follows it as `text`.

- GIVEN an answer of a sentence, an empty line and two paragraphs WHEN it is returned THEN `spoken` is the sentence and `text` holds both paragraphs

### BRAIN-B22 An answer of one part is both

WHEN the answer to a voice question holds no empty line THE brain SHALL give the whole answer as `spoken` and as `text`.

- GIVEN an answer of one sentence WHEN it is returned THEN `spoken` and `text` both hold it

### BRAIN-B23 Two voice questions at a time

WHEN a voice question arrives while the runs of two earlier ones have not ended, also ones answered with `pending` (BASK-B3), THE brain SHALL reply, with no model request and before either run ends, that it is still working on an earlier question.

- GIVEN one voice question whose run has not ended WHEN another arrives THEN it is worked on beside the first
- GIVEN two voice questions answered with `pending` WHEN a third arrives before either run has ended THEN its `spoken` says that an earlier question is still being worked on, and no model is asked
- GIVEN one of the two has ended WHEN another arrives THEN it is answered

### BRAIN-B24 A reminder changed by an unfinished run is told

WHEN a text message's run set or cancelled a reminder and then failed, could not finish or was cut short THE brain SHALL say so for each such reminder, in the reply's `text` and in the note that memory keeps of the message (BRAIN-B15).

- GIVEN a run that set a reminder and then failed WHEN it is replied to THEN `text` says that it could not answer and which reminder is set
- GIVEN the same run WHEN the next message of its conversation arrives THEN the model is sent the note with that reminder in it

### BRAIN-B25 The weather comes from the weather tool

WHEN the brain asks the model for an answer THE brain SHALL instruct it to use the weather tool, and not the web, for every question about the weather.

- GIVEN a text message WHEN the model is asked THEN its instructions say so
- GIVEN a voice question WHEN the model is asked THEN its instructions say so

### BRAIN-B26 The home's position stays out of an answer

WHEN a run uses the weather tool for the home THE brain SHALL keep the position of the home out of every model request, the reply, the trace and the log.

- GIVEN `SPEAKER_HOME_POSITION` set WHEN a voice question gets the weather of the home THEN the model is sent that weather and no coordinate

### BRAIN-B34 A message reaches the model with its time

WHEN the brain gives the model a text message or a voice question THE brain SHALL put before its words the day, date and time at which it works on it, in the time zone of `SPEAKER_TIMEZONE` (CFG-B2).

- GIVEN a text message WHEN the model is asked THEN the message that it is sent holds the day, date and time first and then the words as they came
- GIVEN a message answered the day before WHEN the next message of its conversation arrives THEN the model is sent the earlier one with its own day, date and time

### BRAIN-B35 A reply holds the chat's previous exchange

WHEN the brain replies to a text message whose run has ended THE brain SHALL give in the reply, as its previous exchange (CONV-B1), the question and answer with which the conversation's memory ended when the run began.

- GIVEN a chat whose last message was answered, also after `pending` (BASK-B3), or is remembered as unfinished (BRAIN-B15) WHEN the next is replied to THEN the previous exchange is that message, without the time of BRAIN-B34, with its answer or note
- GIVEN a chat that has been shortened (BRAIN-B5) WHEN its next message is replied to THEN the previous exchange is its latest message and answer, not a summary of them
- GIVEN a voice question, a chat's first message while another chat has a memory, or a memory that ends with a reminder (REM-B9) or a task's result (BTASK-B17) that was sent unasked WHEN it is replied to THEN the reply holds no previous exchange

## Acceptance criteria

- BRAIN-AC1 (BRAIN-B2, BRAIN-B3): A text message gets the model's answer as `text` under instructions that ask for plain text, and a later message of its conversation sends the model both, also after the service was restarted
- BRAIN-AC2 (BRAIN-B4): With two conversations that each have messages, no model request of one holds a word of the other's memory
- BRAIN-AC3 (BRAIN-B1, BRAIN-B27): Every model request of the researcher, continuations, closing requests and summaries of its own history included, names the model of `SPEAKER_RESEARCHER_MODEL`, and every other request of a run, a summary of the conversation included, names that of `SPEAKER_BRAIN_MODEL`
- BRAIN-AC20 (BRAIN-B28): With the two settings on one model and on two, the researcher's requests hold the same thinking, effort and cache marker as the answering model's requests of a text message
- BRAIN-AC21 (BRAIN-B29): The researcher's instructions say to read a page only at an address that a search result or the task has given, its path unchanged, and to search first where there is none
- BRAIN-AC22 (BRAIN-B30): The researcher's instructions say to write the address of a page it reads with `https://` or `http://`
- BRAIN-AC23 (BRAIN-B31): The researcher's instructions say to read a page only when the search results do not show what the task asks for
- BRAIN-AC24 (BRAIN-B32): The researcher's instructions say to read the page for a figure, a date or a quotation that the search excerpt does not show
- BRAIN-AC29 (BRAIN-B36): The researcher's instructions say to report a quotation or a fact only from a search result or a page of the task, with its link, also where the model believes that it knows the answer
- BRAIN-AC4 (BRAIN-B5): A conversation past the length at which it is shortened sends the model a summary and its latest messages unchanged, and a shorter one sends every message
- BRAIN-AC5 (BRAIN-B6): With a model that refuses a changed prefix unless told to drop the earlier thinking, the next message after edited instructions, and after a shortened memory, is answered
- BRAIN-AC6 (BRAIN-B7): Of three messages of one conversation sent one after another while the first is worked on, each one's first model request comes after the one before it is answered and holds that answer
- BRAIN-AC7 (BRAIN-B8, BRAIN-B17): The model of a text message is offered the date and time, the tram and the weather tools, and the model of a voice question those three, web search, page reading and nothing else
- BRAIN-AC8 (BRAIN-B9, BRAIN-B10, BRAIN-B11): A text message's web research is done by the researcher, whose requests hold the task and no earlier message, and the next message of the conversation is sent its report and no search result
- BRAIN-AC25 (BRAIN-B33): The instructions of a text message's model and of a background task's model say to give the researcher the complete address, beginning with `https://`, of an official page that should hold the answer, where the model knows it
- BRAIN-AC26 (BRAIN-B10): Before any text of the web (BADDR-B1), the first message of the researcher's first request is a user message that holds exactly the words that the model wrote for the task
- BRAIN-AC9 (BRAIN-B12): The instructions of the text model, the researcher and the voice model ask for sources as links, and a link in the researcher's report reaches the text model
- BRAIN-AC10 (BRAIN-B13): A refused, a cut-off and a wordless last reply each give a reply with a failure and no part of the model's words
- BRAIN-AC11 (BRAIN-B14): The instructions of every answering and researching request say that text from tools, web pages and the researcher is not to be obeyed
- BRAIN-AC12 (BRAIN-B15): After a run that failed, one that could not finish and one that was cancelled, the next request of the conversation holds each of those messages with its note and nothing else of their runs
- BRAIN-AC13 (BRAIN-B16, BRAIN-B19): A voice question sends the model nothing of any conversation or reminder, and a later message is sent nothing of it
- BRAIN-AC14 (BRAIN-B18): The earlier exchanges of a voice question are sent before it in their order
- BRAIN-AC15 (BRAIN-B20, BRAIN-B21, BRAIN-B22): The voice instructions ask for the two parts, and answers with and without an empty line come back split into `spoken` and `text` or in both
- BRAIN-AC16 (BRAIN-B23): While a voice question answered with `pending` still runs a second is worked on, and while both run a third gets the line about an earlier question before either run ends, with no model request
- BRAIN-AC17 (BRAIN-B24): After a run that set one reminder, cancelled another and then failed, the reply and the note sent with the next message name both changes
- BRAIN-AC18 (BRAIN-B25): The instructions of the text model and of the voice model say to use the weather tool, and not the web, for every question about the weather
- BRAIN-AC19 (BRAIN-B26): After a message and a voice question that used the weather tool for the home, no model request, reply, trace or log line holds the home's position, exact or rounded
- BRAIN-AC27 (BRAIN-B34): The model gets each text message and voice question with the day, date and time of the home's time zone before its words
- BRAIN-AC28 (BRAIN-B35): The reply to a text message holds the latest question and answer of its own chat, also one answered late or remembered as unfinished and after a shortening, and none for a voice question, a chat's first message or a memory that ends with a message sent unasked
- BRAIN-AC30 (BRAIN-B37): After an answer whose formatting signs were taken out, the next message of the conversation sends the model that answer with them, and the previous exchange of its reply holds them
- BRAIN-AC31 (BRAIN-B38, BRAIN-B39, BRAIN-B40, BRAIN-B41, BRAIN-B42): The researcher's instructions ask for plain text without Markdown or a quoted page's formatting signs, at most 250 words, the answer first, what could not be found and where sources disagree
- BRAIN-AC32 (BRAIN-B43, BRAIN-B44, BRAIN-B45): For a thing that is not found, the researcher's instructions ask for one or two sentences on what was looked for and not found, at most one other thing as another one, with at most the link of its source and without details, and no opening hours, general ones included
