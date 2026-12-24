# Brain research

## Purpose

The researcher is the part of the brain that looks a research task up on the web (BRAIN-B9). This capability settles what it is told about reading pages and writing its report, and how the report, which is what a research task ends with, is made of its words. Those words arrive in blocks, one or several to a reply, and a reply that the Claude API pauses is continued, so one turn of the researcher can be several replies. A search, a page and thinking are no blocks of words.

## Depends on

- `brain.spec.md`: the researcher and the research task that a model hands to it
- `brain-limits.spec.md`: the closing request of a research task
- `brain-formatting-signs.spec.md`: the signs that are taken out of a report
- Outside: the Claude API, with the web search and page reading that it runs

## Does not own

- The researcher's model and how it is asked (BRAIN-B27, BRAIN-B28): `brain.spec.md`
- That a text message reaches the web only through the researcher, and what a research task is given (BRAIN-B9, BRAIN-B10): `brain.spec.md`
- What a conversation keeps of a research task (BRAIN-B11): `brain.spec.md`
- Naming sources as links (BRAIN-B12) and treating what the web says as data (BRAIN-B14): `brain.spec.md`
- What an answering model is told to give the researcher (BRAIN-B33): `brain.spec.md`
- Taking formatting signs out of a report: `brain-formatting-signs.spec.md`
- How many model requests, searches and page reads a research task gets: `brain-limits.spec.md`
- Which addresses page reading may open: `brain-web-addresses.spec.md`
- The report that the stand-in researcher of an evaluation gives (BEV-B8): `brain-evaluation.spec.md`

## Behaviours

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

### BRES-B1 A report holds the words of the researcher's last turn

WHEN a research task (`brain.spec.md`) ends with a reply that holds words THE brain SHALL make its report of the words of that reply and of the paused replies that it continues, block after block as written, with nothing put between them and nothing else of those replies, save as BRES-B2 says.

- GIVEN a turn that was paused in the middle of a sentence and continued WHEN the report is made THEN the two parts of the sentence stand together as written
- GIVEN a turn that searched the web and then wrote what it found WHEN the report is made THEN it holds the words and no search result
- GIVEN a turn paused between the two signs of a pair of formatting signs WHEN the report is made THEN both signs are taken out (BSIGN-B1)

### BRES-B2 A sentence set inside another is kept apart

WHEN a block of at least five words that begins with a capital letter or a digit and ends with a full stop follows words of the report that end with a letter or a digit, and the next block begins with a full stop, THE brain SHALL move the full stop of that next block to the end of those words.

What a block or the words begin and end with is told without the white space around them. One space stands between the moved full stop and the sentence, or, where the white space there holds a line break, that white space as written. The blocks are read as the researcher wrote them, those of the replies of a paused turn one after the other, before the formatting signs are taken out (BSIGN-B1). Every other character of the report stays.

- GIVEN the blocks `The pool opens early`, ` Towels are not lent to guests.` and `. Lockers are free.` WHEN the report is made THEN it reads `The pool opens early. Towels are not lent to guests. Lockers are free.`
- GIVEN the blocks `The hall is run by `, `Acme Holdings plc.` and `, a map firm.` WHEN the report is made THEN they are joined as written
- GIVEN the blocks `The sign says, `, `Towels are not lent to guests.` and `.` WHEN the report is made THEN they are joined as written

### BRES-B3 A task without words says that no report was made

WHEN the closing request of a research task (BLIM-B9) is answered and no reply of the turn that it ends holds words THE brain SHALL give as the task's report `No report was made for this task.`

- GIVEN a turn whose replies hold searches and no words, the reply to the closing request included, WHEN the report is made THEN it reads `No report was made for this task.`
- GIVEN a closing request answered with words WHEN the report is made THEN it holds those words (BRES-B1)

### BRES-B4 A page's words stand in quotation marks within a sentence

WHEN the brain asks a model to research THE brain SHALL instruct it to put the words that it takes from a page in quotation marks, as a part of a sentence of its own.

- GIVEN any research task WHEN the researcher is asked THEN its instructions ask that words taken from a page stand between quotation marks within one of the report's sentences

## Acceptance criteria

- BRAIN-AC21 (BRAIN-B29): The researcher's instructions say to read a page only at an address that a search result or the task has given, its path unchanged, and to search first where there is none
- BRAIN-AC22 (BRAIN-B30): The researcher's instructions say to write the address of a page it reads with `https://` or `http://`
- BRAIN-AC23 (BRAIN-B31): The researcher's instructions say to read a page only when the search results do not show what the task asks for
- BRAIN-AC24 (BRAIN-B32): The researcher's instructions say to read the page for a figure, a date or a quotation that the search excerpt does not show
- BRAIN-AC29 (BRAIN-B36): The researcher's instructions say to report a quotation or a fact only from a search result or a page of the task, with its link, also where the model believes that it knows the answer
- BRAIN-AC31 (BRAIN-B38, BRAIN-B39, BRAIN-B40, BRAIN-B41, BRAIN-B42): The researcher's instructions ask for plain text without Markdown or a quoted page's formatting signs, at most 250 words, the answer first, what could not be found and where sources disagree
- BRAIN-AC32 (BRAIN-B43, BRAIN-B44, BRAIN-B45): For a thing that is not found, the researcher's instructions ask for one or two sentences on what was looked for and not found, at most one other thing as another one, with at most the link of its source and without details, and no opening hours, general ones included
- BRES-AC1 (BRES-B1): The report of a turn that was paused and continued holds the words of all its replies in their order, with nothing between them and no search result, page or thinking
- BRES-AC2 (BRES-B2): A block of five words or more that ends with a full stop, between words that end with a letter or a digit and a block that begins with a full stop, gives a report with that full stop at the end of those words, with every word, and with a line break before the sentence kept
- BRES-AC3 (BRES-B2): All other blocks give a report that holds them joined and unchanged: a block of fewer than five words such as a name, an amount or a motto, one followed by a comma, a semicolon, a colon or white space, one that begins with a small letter, and one after words that end with another sign
- BRES-AC4 (BRES-B3): A research task whose turn holds no words, the reply to its closing request included, has the report `No report was made for this task.`
- BRES-AC5 (BRES-B4): The researcher's instructions ask to put the words of a page in quotation marks as a part of a sentence of the report
