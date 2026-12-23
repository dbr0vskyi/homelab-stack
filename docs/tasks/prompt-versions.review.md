# Review: prompt-versions

## Findings

1. `tests/test_prompts_sent.py:80` not blocking: the lasting test looks only for `model_setting` and `used_by` to show that no front matter is sent, so a request that also held the `name` or `purpose` line, the purpose's words or a `---` line would pass; the `voice-agent` and `answer-check` system texts could be compared for equality with the file's body, and each prompt's `purpose` value could be checked as absent from the others
2. `src/homespeaker/agent.py:142` not blocking: a line in `lines` other than `INSTRUCTION_LINE` is added to the instructions but left out of `carried`, so a turn with it and a turn without it would look the same in a trace; no caller in `src` passes another line now, but nothing makes a future one get a name
3. `docs/prompts-guide.md:89` not blocking: the steps to add a prompt stop at `prompts.load("<name>")`, but a trace names a prompt only when its `carried` is also put on the record of the request (as `agent.py` and `LimitMiddleware` do), so a prompt added by these steps in a new traced caller would be sent and not named
4. `docs/prompts-guide.md:38` not blocking: the only link to the OpenInference standard goes to `openinf.dev`, a domain that no file from before this change uses (the earlier research note cites the GitHub source); I could not open it here, so check that the link resolves

## Examined


1. `src/homespeaker/prompts.py:93` `load` gives text, version, fingerprint and metadata; `problems` in the same file reports a missing, blank or unknown field and a repeated name, and `tests/test_prompts.py` asserts that the repository has none; the seven files each begin with the block
2. `tests/test_prompts_sent.py:87` the test sends all seven and checks that each file's body is in the request's system text; each of the seven prompt files only gains the six front matter lines in the diff; the note in the report was not checked, as the report is one of the run's own notes
3. `src/homespeaker/prompts.py:202` the version is the first 12 digits of the SHA-256 of the text alone, read with line endings made LF; `tests/test_prompts.py` changes the text and then only the metadata
4. `src/homespeaker/tracing.py:361` names and versions are joined by commas in request order; `agent.py` records the hand-over and follow-up lines and `brain/limits.py` the two closing lines; a summary request is sent outside the set context and names none
5. `src/homespeaker/tracing.py:304` `metadata.prompts` is built from what each model call carried, added lines left out, so the researcher's calls are included; `tests/test_prompt_traces.py` covers a turn, a run and a turn with two versions
6. `src/homespeaker/agent.py:137` the prompt is loaded once and both its text and version come from that object; the brain does the same for each graph; `tests/test_prompt_traces.py:360` edits the file before the trace is sent
7. `src/homespeaker/cli.py:173` the report is given the text of `voice-agent`, and `evaluation/report.py` hashes it with SHA-256, so it begins with the trace's version
8. `src/homespeaker/cli.py:55` the command prints name, version, purpose, `used_by` and the set model, checks no key and prints no other setting; `tests/test_prompts.py` covers it with and without keys
9. `src/homespeaker/prompts.py:185` unreadable YAML gives no facts and fails nothing; a missing file or an unclosed block raises `OSError`, which fails as a missing file did before; the researcher's and the voice prompt are loaded where their files were read before
10. `docs/prompts-guide.md:44` the guide covers why prompts are treated like code, the version made from the text, what a trace shows, the comparison in Phoenix, the steps to change a prompt and the registry, with links; the filter was not run
11. `Makefile:6` `check` runs ruff, the format check, mypy, shell syntax and pytest; it was not run here, as this step has no shell
