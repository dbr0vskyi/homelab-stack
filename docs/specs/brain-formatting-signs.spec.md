# Brain formatting signs

## Purpose

What the brain takes out of the words of its models before a person or another model reads them: the signs of Markdown that a chat would show as they are. A text message and a voice question are as `brain.spec.md` defines them, a background task as `brain-tasks.spec.md` does and an address as `brain-web-addresses.spec.md` does. A report is what a research task (BRAIN-B9) ends with.

## Depends on

- `brain.spec.md`: a text message, a voice question and the researcher's task
- `brain-tasks.spec.md`: a background task and its answer
- `brain-web-addresses.spec.md`: what an address is
- Outside: Markdown, whose signs of headings, emphasis and code these are

## Does not own

- What the brain asks of its models about writing without Markdown (BRAIN-B2): `brain.spec.md`
- What the researcher is told about writing without Markdown (BRAIN-B38): `brain-research.spec.md`
- What a background task is told about the form of its answer (BTASK-B9): `brain-tasks.spec.md`
- What a conversation remembers of an answer (BRAIN-B37): `brain.spec.md`
- Masking the secret values in an answer (BPRV-B3): `brain-privacy.spec.md`
- The report that the stand-in researcher of an evaluation gives (BEV-B8): `brain-evaluation.spec.md`
- The check for such signs in an evaluation (EVAL-B45, EVAL-B51, EVAL-B52): `evaluation.spec.md`

## Behaviours

### BSIGN-B1 Reports and answers lose their formatting signs

WHEN a research task (BRAIN-B9) ends with a report, or the brain gives the answer to a text message or of a background task (`brain-tasks.spec.md`), THE brain SHALL take out of it the heading signs of BSIGN-B2 and the pairs of signs of BSIGN-B3.

- GIVEN a report with the line `## Prices` and the word `*free*` WHEN the model that handed over the task is given it THEN it reads `Prices` and `free`
- GIVEN a text message or a background task whose answer holds `**Tuesday**` WHEN the answer is given THEN it reads `Tuesday`
- GIVEN a voice question whose answer holds `**Tuesday**` WHEN it is replied to THEN the signs stay

### BSIGN-B2 A heading sign is taken out

WHEN a line of a text that BSIGN-B1 covers begins with one or more `#` signs followed by a space, or holds two or more of them after white space and before a space, THE brain SHALL take those signs and that space out of the line.

- GIVEN the line `#### Prices` WHEN the text is given THEN the line reads `Prices`
- GIVEN `see the page, #### Prices` WHEN the text is given THEN it reads `see the page, Prices`
- GIVEN a line that begins `#garden`, or that holds `room # four` in its middle, WHEN the text is given THEN it stays as written

### BSIGN-B3 Signs of emphasis and of code are taken out in pairs

WHEN a line of a text that BSIGN-B1 covers holds words between an opening sign and a later closing sign like it, each one to three `*`, one to three `_` or one backtick, THE brain SHALL take out both signs, save as BSIGN-B4 and BSIGN-B5 say.

An opening sign stands at the start of the line or after white space, an opening bracket, an opening or straight quotation mark, a dash or hyphen, a slash, or another opening sign, and is followed directly by a letter, a digit, an opening bracket, a quotation mark, a currency sign, a plus or minus sign, a `#` or another opening sign. A closing sign follows directly a letter, a digit, a closing bracket, a quotation mark, a percent, degree or currency sign, a plus sign, a `#`, one of `. , ; : ! ? …` or another closing sign, or ends an address; it stands at the end of the line or before white space, a closing bracket, a quotation mark, a dash or hyphen, a slash, one of `. , ; : ! ? …` or another closing sign.

- GIVEN `**open:**`, `(*today*)`, `**adults (18+)**` and a `note` between backticks WHEN the text is given THEN it reads `open:`, `(today)`, `adults (18+)` and `note`
- GIVEN `**-5 °C**` or `**open**/**closed**` WHEN the text is given THEN it reads `-5 °C` or `open/closed`
- GIVEN `2*3*4`, `(2+3)*(4+5)*(1+1)`, `[3+4]*[5+6]*[7]`, `"*.py" or "*.txt"` or `home/*/logs/*.txt` WHEN the text is given THEN it stays as written
- GIVEN `**very` on one line and `cold**` on the next WHEN the text is given THEN both lines stay as written

### BSIGN-B4 Underscores of a name of code stay

WHEN underscores stand inside a word, or two stand on each side of one word, as in `__main__`, THE brain SHALL leave them in the text.

- GIVEN `max_words` or `__main__` WHEN the text is given THEN each stays as written
- GIVEN `_soon_` or `__very soon__` WHEN the text is given THEN it reads `soon` or `very soon`

### BSIGN-B5 An address keeps its signs

WHEN a `*`, a `_` or a backtick stands within an address (`brain-web-addresses.spec.md`), not as one of a pair around the whole of it, THE brain SHALL leave it in the address.

- GIVEN `https://example.org/a_b/_c_` or `https://example.org/s?q=*new*` WHEN the text is given THEN the address stays letter for letter
- GIVEN `**https://example.org/page**` WHEN the text is given THEN it reads `https://example.org/page`

### BSIGN-B6 Nothing else is taken out

WHEN the brain takes out of a text what BSIGN-B2 and BSIGN-B3 name THE brain SHALL leave every other character of it in its place.

- GIVEN a line that begins with `- ` and holds `5 * 6`, or a line that begins with `* `, WHEN the text is given THEN it stays as written
- GIVEN `#home` and a lone `*` WHEN the text is given THEN both stay
- GIVEN a link in Markdown, a table row, a line that begins with `> ` and a code fence WHEN the text is given THEN their brackets, bars, quotation sign and fence stay

## Acceptance criteria

- BSIGN-AC1 (BSIGN-B1, BSIGN-B2, BSIGN-B3): A research report with heading signs and paired emphasis reaches the model that handed over the task without them, its words and addresses unchanged
- BSIGN-AC2 (BSIGN-B1): The answer to a text message and that of a background task are given without those signs, and the answer to a voice question with them
- BSIGN-AC3 (BSIGN-B3, BSIGN-B5, BSIGN-B6): An address with underscores or asterisks, a list item, a sum with an asterisk, a path with asterisks, a hashtag and a lone asterisk are left as written
- BSIGN-AC4 (BSIGN-B4): A name with an underscore inside it and a word with two underscores on each side keep them, and a word between single underscores loses them
