# Review: plain-text

## Findings

1. `src/homespeaker/brain/formatting_signs.py:79` blocking: wrong result and loss of words in an answer or report. Two asterisks beside brackets pair up as emphasis, so the sum `(2+3)*(4+5)*(1+1)` is given as `(2+3)(4+5)(1+1)`. The first `*` stands after `)` and before `(`, so it opens; the second closes it, because `)` is not a space and `(` is not a letter or digit. Criterion 3 says a sum with an asterisk is left as it is. A path pattern that is no address loses signs the same way: `home/*/logs/*.txt` becomes `home//logs/.txt`. The tests hold only sums with spaces or with digits on both sides (`5 * 6`, `2*3*4`), so none shows this.
2. `src/homespeaker/evaluation/checks.py:114` blocking: wrong result of `no_markdown`. The check's own pair rule also takes the two asterisks of `(2+3)*(4+5)*(1+1)` for a pair, so a correct answer with that sum fails the run. Criterion 6 says the check holds for a sum with an asterisk.
3. `src/homespeaker/brain/formatting_signs.py:17` blocking: missing result. The cleaner ends an address only at white space, `<`, `>` or `"`, so a dash and the words after it count as part of the address. In `**https://example.org/page**—open daily` the closing `**` then has letters of the "address" after it and cannot close, and both pairs of asterisks stay in the answer or report. This is a pair around the whole address, which BSIGN-B5 says is taken out, and paired emphasis, which criteria 1 and 2 say is removed. `web_addresses.py`, which implements the address the spec links, ends an address at a dash (`_END`). `checks.py` has the same limit (`_UNBROKEN`), so `no_markdown` passes this text too.
4. `src/homespeaker/evaluation/checks.py:58` not blocking: `no_markdown` fails for a list item that starts with `* `, which the cleaner leaves in place (BSIGN-B6). Criterion 6 says the check holds for a list item. EVAL-B45 and the test `("Times:\n* noon", None, "no_markdown")` read that as the `- ` item only, so an answer the brain rightly leaves unchanged can fail the check.
5. `src/homespeaker/brain/formatting_signs.py:13` not blocking: a heading sign is taken out only at the very start of a line. Markdown also reads `  ## Prices` and `> ## Prices` as headings; a report keeps those signs, while `no_markdown` fails for the indented one.

## Examined


1. `src/homespeaker/brain/limits.py:598` the researcher's replies are joined and then cleaned before the answering model gets the report; `tests/test_brain_formatting_signs.py:62` shows it for a paused turn (gaps: findings 1, 3 and 5)
2. `src/homespeaker/brain/assistant.py:313` a text answer is cleaned and a voice answer is not; the background task's answer is cleaned by the same function at line 334, and masking comes after both
3. `src/homespeaker/brain/formatting_signs.py:79` the closing rule, traced for addresses, list items, sums, hashtags and lone signs; a sum with two asterisks beside brackets loses them (finding 1)
4. `src/homespeaker/brain/researcher_instructions.md:15` asks for one or two sentences on what was not found, at most one other thing without its details, and no opening hours, general ones included; `tests/test_brain_agent.py:501` looks for those words
5. `src/homespeaker/brain/instructions.md:20` asks for exactly one question about one thing whenever the agent asks back; `tests/test_brain_manners.py:84` looks for those words
6. `src/homespeaker/evaluation/checks.py:92` the check has its own pair rule and imports nothing from the cleaning module; line 58 holds the line and link patterns (findings 2, 3 and 4)
