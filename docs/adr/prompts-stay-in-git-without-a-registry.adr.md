# Prompts are files in Git, versioned by their text, with no registry

## Context

A trace in Phoenix does not say which text of which prompt gave an answer, so two wordings cannot be compared in use (`docs/tasks/prompt-versions.task.md`). Giving each prompt a name and a version first needs a choice of where prompts are kept, because that decides how a version is made and how an edit reaches the running services. More prompts are to follow in other packages (`docs/tasks/prompt-versions.task.md`), and later work builds on the names and versions, so it is decided now.

## Current state

The home's seven prompts are Markdown files in the repository: `src/homespeaker/instructions.md`, five in `src/homespeaker/brain/` and `src/homespeaker/unanswered/instructions.md`. Each is read from its file when it is used (`src/homespeaker/agent.py`, `src/homespeaker/brain/assistant.py`, `src/homespeaker/unanswered/check.py`). The services take the files from their image, into which `src` is copied at build time (`config/gateway/Dockerfile`). No prompt has a version, and only the evaluation's report holds a hash of the voice agent's text (`src/homespeaker/evaluation/report.py`). The stack runs Arize Phoenix (`docs/adr/phoenix-replaces-langfuse.adr.md`), which only its Compose profile `tracing` starts (TRC-B1). Phoenix also offers prompt management: a program pulls a prompt by name, version or tag with the client `arize-phoenix-client`, and the prompt is kept outside the code base (https://arize.com/docs/phoenix/prompt-engineering/how-to-prompts/using-a-prompt). PyYAML is already a dependency (`pyproject.toml`).

## Forces

- C1 (constraint): the version that a trace names is that of the text that was sent. Source: TRACE-B10
- C2 (constraint): answering a question does not depend on the trace store, which is optional. Source: AGT-B18, AGT-B19, TRC-B1
- C3 (constraint): tests make no network call. Source: DEV-B7
- F1: one owner and one repository, where a prompt changes together with the code and the tests that depend on it
- F2: a change of wording should be tried and undone without building an image
- F3: little to run and to learn: no new service, dependency or account
- F4: two wordings should be comparable by the answers they gave in use
- F5: a version must not be forgotten when the text changes

## Options considered

### Files in Git, the version made from the text

How it works: each prompt stays one Markdown file with YAML front matter, one module reads it and makes its version from a hash of the text, and traces name it.
For: review, history and undo are Git's and a prompt changes with its code (F1), nothing new runs (F3), traces carry name and version (F4), nobody keeps a number (F5).
Against: an edit needs a commit and a new image (F2); a version is not a readable or ordered number.

### Files in Git, a version number kept by hand

How it works: the front matter also holds a number that the author raises with each change of the text.
For: the number is short and ordered (F4), with the gains of F1 and F3.
Against: a number that a person forgets to raise names two texts (F5), and then a trace can name a wrong one (C1).

### Phoenix's prompt management as a registry

How it works: the prompts live in Phoenix, the program [pulls them by tag](https://arize.com/docs/phoenix/prompt-engineering/how-to-prompts/using-a-prompt), and a copy of each stays in the repository for when Phoenix does not answer.
For: a tag moves a prompt without a build (F2), and Phoenix lists the versions beside its traces and a playground (F4).
Against: two places hold each text, a prompt changes apart from its code and tests (F1), and it needs the client, a cache, a fallback and test fakes (F3, C3). Without the copy it breaks C2.

## Decision

We will keep the prompts as files in Git, one file each, make each version from the prompt's text, and use no prompt registry.

## Decision rationale

C1 is met because the version is a hash of the text read for the request. C2 is met: nothing besides the files is needed to answer. C3 is met: a test reads the same files. F1 is met, and it is the main reason. F2 is given up: a change reaches the services with the next image, which the home already builds for any change of code. F3 is met. F4 is met by the traces, which carry names and versions that Phoenix can filter by; Phoenix's playground is given up. F5 is met.

## Consequences

What a prompt, its name and its version are is stated in `docs/specs/prompts.spec.md`. A prompt's history, review and undo are Git's, and no prompt differs from the code that was tested with it unless an image is old. A trace's version says which text was sent, but not where it is: its text is found in Git's history. A change of wording on the server needs an image build.

## Risks

- A version seen in a trace cannot be found in Git by eye, because it is a hash of the text and no commit holds it. Limited by: the guide's steps note a new version where Git's history finds it. Noticed by: a version in Phoenix that nobody can place.
- A service runs an older image than the repository, so its traces name a version that the repository's files no longer hold. Limited by: the guide's steps to change a prompt end with rebuilding the services. Noticed by: `homespeaker prompts` in the repository showing another version than the newest traces.

## Assumptions

- A1: Phoenix 23.2.0 filters traces by one key of an object in `metadata`, as its source reads (`docs/research/openinference-and-phoenix-prompt-attributes.rsrch.md`). Check: filter one trace on the running Phoenix. If wrong: two versions are compared by the attributes of the model calls instead, or the shape of `metadata` changes.

## Revisit when

- A person who does not commit to this repository is to change a prompt.
- A prompt has to change on the server with no image being built.
- A program outside this repository is to send one of these prompts to a model.
