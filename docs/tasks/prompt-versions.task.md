# Every prompt has a name, a version and metadata, and every trace says which version answered

The home has seven prompts, each a Markdown file in Git: `src/homespeaker/instructions.md` (voice agent), five in `src/homespeaker/brain/` (`instructions.md`, `chat_tasks_instructions.md`, `background_instructions.md`, `researcher_instructions.md`, `voice_instructions.md`) and `src/homespeaker/unanswered/instructions.md` (the check for unanswered questions). Git shows how each changed, but a trace in Phoenix does not say which text gave an answer, so the quality of two versions cannot be compared in use. Give each prompt a name, a version and metadata, and put name and version in every trace. Change the specs first; one spec should own what a prompt, its name and its version are.

Decided:

- The prompts stay in Git, one file each. No prompt registry and no new dependency. One owner, one repository and prompts that change together with code and tests make Git enough; write a decision record that says when this would change.
- **The version is made from the text**, not kept by hand, because a number that a person must raise is forgotten: the first 12 hex digits of the SHA-256 of the text that the model is sent from this file, in UTF-8. The evaluation report's `instructions_fingerprint` is the whole SHA-256 of the same text, so the two name the same thing.
- **The metadata is YAML front matter** at the top of the prompt's file: `name`, `purpose`, `used_by` and `model_setting` (the name of the setting that chooses the model). Front matter is no part of the text: it is not sent and does not change the version. PyYAML is a dependency already.
- The last score is not written into a prompt's file, where it would be out of date after the next edit. A score belongs to a version and is in the evaluation's report. Another task owns the report and the merge check.
- One module, `homespeaker.prompts`, is the only code that reads a prompt file: `load(name)` gives the prompt with its `text`, `version`, `fingerprint` and metadata. Other tasks build on `load`, `text`, `version` and `fingerprint`, so keep these names.
- More prompts follow soon in other packages of `homespeaker`, three for judges in `src/homespeaker/evaluation/` first. So `load` finds a prompt's file in any package of `homespeaker`, by its front matter or by one obvious place to register it, and adding a prompt needs no change to a test that counts or lists the prompts. The seven are those of today.
- Names: `voice-agent`, `chat-agent`, `chat-tasks`, `background-task`, `researcher`, `voice-research`, `answer-check`.

Facts:

- OpenInference, which Phoenix reads, has `llm.prompt_template.version` ("the version of the prompt template") for a model call, and `prompt.id` ("a vendor-specific id used to identify the prompt"). `llm.prompt_template.template` would hold the text; it is not needed, as Git has it. The trace's own entry has the JSON attribute `metadata`, by which Phoenix filters.
- A request can carry more than one prompt: `chat-tasks` is added to `chat-agent`, and the voice agent gets lines from code for a hand-over (`hand_over_tool.INSTRUCTION_LINE`) and for a follow-up turn (`agent.FOLLOW_UP_INSTRUCTIONS`).
- Prompts are read for every run, so an edit takes effect without a restart: the trace must name the version that was read for that run, not the one on disk when the trace is sent.
- Deep Agents adds a prompt of its own, and tools have descriptions. These are not versioned here; the spec says so.

Other work changes the same files at the same time: `joined-traces` (tracing.py, gateway/turn.py, hand_over.py) and work on the brain. Do not change a word of any prompt, and keep changes outside `homespeaker.prompts` small. Changes to the wording of the brain's prompts and `assistant.py`, an instruction for spoken questions in `agent.py` or `instructions.md`, and new fields on `Reply` come to `main` soon; their wording is taken in when `main` is merged. An instruction added as a line in code counts as such a line in criterion 4.

The repository is public: no real question, name, place or account number in any file. Tests never touch the network.

Acceptance criteria:

1. Each of the seven prompts has the metadata above in its own file, and `load` gives its text, version, fingerprint and metadata. A file without a needed field, with an unknown one, or with a name that another prompt has, is found by `make check`.
2. The text that each model is sent is, character for character, what it was before this task. A lasting test compares, for all seven, the system text of each request with the body of the prompt's file, so that no request holds a word of the front matter, which would also spoil the prompt cache. It pins neither today's wording nor a hash of it, because prompts are edited often. That this task changed no word is shown once, by comparing with the base commit, and noted in the report.
3. A prompt's version changes when its text changes, and does not when only its metadata changes. The same text gives the same version on every machine.
4. Each model call in a trace names the prompt it was asked with and its version, by the standard attributes above. Where a request carries more than one prompt, or a line added by code, the entry says all of them, and two different sets never look the same.
5. The own entry of every traced turn and run holds, in `metadata`, the name and version of each prompt that it used, the researcher's included, so that Phoenix can filter traces by the version of a prompt.
6. The version in a trace is that of the text which was sent, also when the file is edited while the run goes on.
7. The report of `homespeaker eval` still holds the fingerprint of the voice agent's prompt. A report and a trace of the same text name the same version.
8. `homespeaker prompts` lists each prompt with its name, version, purpose, who uses it and the model that is set now. It needs no key and prints no secret.
9. A prompt that cannot be read fails as today; a missing version or metadata never fails an answer or a trace.
10. A short guide in `docs/` for the owner, who is learning, explains in plain words: why prompts are treated like code, why the version is made from the text, what a trace shows of it, how to compare two versions in Phoenix, how to change a prompt step by step, and what a prompt registry is and why there is none. It links the standards it follows.
11. `make check` passes.
