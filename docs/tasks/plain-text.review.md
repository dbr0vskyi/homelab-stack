# Review: plain-text

## Findings

1. `src/homespeaker/brain/formatting_signs.py:93` not blocking: the pair rule keeps some ordinary emphasis and code, and `no_markdown` passes it too. This follows the rule as ruled and as BSIGN-B3 and EVAL-B51 state it, so it is a note for the owner on the reach of that rule. `**-5 °C**`, `` `.env` `` and `**#1**` stay because `-`, `.` and `#` may not follow an opening sign. `**C++**` stays because `+` may not stand before a closing sign. `**open**/**closed**` is cleaned only in part, to `open**/**closed`: the outer signs pair, the inner two stay, and the check does not fail on what is left.

## Examined


1. `src/homespeaker/brain/limits.py:604` `ReportWords` joins the replies of a paused turn, then takes out the signs and masks keys before the answering model gets the report; `tests/test_brain_formatting_signs.py:72` checks the words and the address for a chat, a background task and a researcher asked alone.
2. `src/homespeaker/brain/assistant.py:315` a text answer goes through `without_formatting_signs`, as a background task's answer does at line 334, while a voice answer is only masked; `tests/test_brain_formatting_signs.py:105` checks all of these.
3. `src/homespeaker/brain/formatting_signs.py:76` `_pairs` takes out only signs that pass the opening and closing places, holds no opening within an address and leaves underscores of a name of code; the cases from `tests/test_brain_formatting_signs.py:221` cover an address, a list item, a sum, a hashtag and a lone asterisk.
4. `src/homespeaker/brain/researcher_instructions.md:15` asks for one or two sentences on what was not found, at most one other thing with its link and none of its details, and no opening hours at all, general ones included; `tests/test_brain_agent.py:496` reads these rules from the researcher's system text.
5. `src/homespeaker/brain/instructions.md:20` asks for exactly one question about one thing whenever the agent asks back; `tests/test_brain_manners.py:84` reads that rule from the text message's instructions.
6. `src/homespeaker/evaluation/checks.py:107` the check has its own patterns and pair search and imports nothing of the removal, with the line signs and the link bracket at line 59; `tests/test_eval_run.py:333` covers what fails and what holds.

## Earlier review

1. `src/homespeaker/brain/assistant.py:315` blocking: a secret can be shown. Signs are now taken out before `redact`, which replaces exact values only, so a key whose own characters form a pair is changed first and no longer matched. For example, `tok-_ab_-end` becomes `tok-ab-end`, and a password `_word_` becomes `word`. The same happens in `run_task` (line 334) and to a researcher's report (`src/homespeaker/brain/limits.py:598`), which the recorder masks only afterwards for `tool_calls` and traces. Before the change the raw words were masked; this breaks BPRV-B3. Masking both before and after the removal would cover both directions; the test at `tests/test_brain_formatting_signs.py:138` covers only the key that the removal makes whole. Visit: built
2. `src/homespeaker/brain/formatting_signs.py:89` blocking: wrong result for a sum or a path with asterisks next to brackets or quotation marks, since only `)`, `(` and `/` are excepted. `[3+4]*[5+6]*[7]` becomes `[3+4][5+6][7]`, and `"*.py" or "*.txt"` (also between backticks) becomes `".py" or ".txt"`. Criterion 3 says a sum with an asterisk is left as it is. Visit: built
3. `src/homespeaker/evaluation/checks.py:119` blocking: `no_markdown` fails for the same texts, `[3+4]*[5+6]*[7]` and `"*.py" or "*.txt"`, because `_holds_a_pair` reads them as a pair. Criterion 6 says the check holds for a sum with an asterisk. Visit: built
4. `src/homespeaker/evaluation/checks.py:58` blocking: `no_markdown` fails for a list item that starts with `* `, such as `Times:` followed by `* noon`. Criterion 6 says the check holds for a list item and does not name this form among the leftovers. The spec line EVAL-B45 and the test at `tests/test_eval_run.py:257` ask for the failure, but the criterion ranks above them. Visit: built
5. `src/homespeaker/brain/formatting_signs.py:44` not blocking: a line that begins with `# ` inside a code fence, such as a shell comment, loses the sign too, so a commented-out command in an answer reads as one to run. BSIGN-B2 makes no exception for code.
6. `src/homespeaker/brain/researcher_instructions.md:15` not blocking: the researcher is told to give the link of the other thing's source, while BRAIN-B44 says it is named with no details and its example says nothing is said about it. The spec does not say whether a link counts.
