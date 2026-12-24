# Prompts Guide

A prompt is a text that one of the home's agents, its check of unanswered questions, its reading of finished conversations or its judge of answers gives a model as instructions. Each one is a Markdown file in `src/homespeaker/`. This guide says how to tell which text produced an answer, how to compare two texts and how to change one. The exact rules are in the [prompts spec](specs/prompts.spec.md).

## Why prompts are treated like code

A change of a few words can change what the assistant does, just as a change of code can. So prompts are treated like code: they live in Git, a change is reviewed and can be undone, `make check` checks them, and they reach the services with the next build.

## Name, version and front matter

Each file starts with [YAML](https://yaml.org/spec/1.2.2/) front matter, a short block between two `---` lines:

```yaml
---
name: voice-agent
purpose: Answers a question in words that can be read aloud
used_by: the text agent, for the speaker and homespeaker ask, voice-check and eval
model_setting: SPEAKER_LLM_MODEL
---
```

The model is sent only the text below the block.

The version is made from the text: the first 12 hexadecimal digits of its [SHA-256](https://csrc.nist.gov/pubs/fips/180-4/upd1/final), a fingerprint in which one changed character gives a different result. It is not a number that a person raises, because such a number is easy to forget, and then two texts would share it. The same text gives the same version on every computer. A change to the front matter alone keeps the version.

List the prompts and their versions:

```bash
uv run homespeaker prompts
```

It reads the files of the repository where you run it, and the model names from the settings of that process. A running service may have an older image or other settings.

## What a trace shows

With [tracing on](setup-guide.md#traces), Phoenix shows:

- On each model call, `prompt.id` (the names) and `llm.prompt_template.version` (the versions), in the same order and joined by commas. These two names come from the [OpenInference semantic conventions](https://openinf.dev/spec/attributes/semantic-conventions.html).
- A line that the code adds to a request has a name and a version too: `speech-recognition`, `hand-over`, `follow-up`, `closing-answer` and `closing-report`.
- On the first entry of each turn or run, `metadata.prompts`: each prompt that was sent, with its version. Added lines are not in it.

The check of unanswered questions is not traced, so `answer-check` shows in no trace. The reading of a finished conversation is not traced, so `conversation-reading` shows in no trace. The judge's calls are not traced either, so `judge-helpful`, `judge-grounded` and `judge-tone` show in no trace.

## Compare two versions in Phoenix

1. Note the two versions: the old one from before your change, the new one from `uv run homespeaker prompts`.
2. Open Phoenix and go to the project's traces.
3. Put this in the [filter field](https://arize.com/docs/phoenix/tracing/how-to-tracing/filter-expressions), with your prompt's name and the old version:

   ```text
   metadata['prompts']['voice-agent'] == '<version>'
   ```

4. Read some answers, their cost and how long they took. Then do the same with the new version.

A turn that was running while the prompt changed can hold two versions, joined by a comma. `==` does not find it; this does:

```text
'<version>' in metadata['prompts']['voice-agent']
```

## Change a prompt

1. Edit the text below the front matter.
2. Run `uv run homespeaker prompts` and note the new version.
3. Run `make check`. For a prompt that a suite measures (every one but `answer-check`, `conversation-reading` and the judge's three, see below), also run `homespeaker eval`, `eval-accept` and `eval-check` for each such suite, and commit the score file with the change. Once a suite has an accepted score, CI fails a change of its prompt that brings no new one. A suite with no score here and on the base branch passes, so the check guards a suite only from its first accepted score on. The [evaluation page](../evals/README.md#from-an-edited-prompt-to-a-merged-pull-request) gives the steps.
   Every prompt but `answer-check`, `conversation-reading` and the judge's three is measured by a suite of [`evals/`](../evals/README.md). `homespeaker reading-eval` measures `conversation-reading` on [made-up conversations](../evals/README.md#conversation-cases). `homespeaker judge-check` [measures `judge-helpful`, `judge-grounded` and `judge-tone`](../evals/README.md#how-far-can-the-judge-be-trusted). The suites are:

   | Prompt | Suite |
   | --- | --- |
   | `voice-agent` | `voice-agent`, `misheard` |
   | `chat-agent`, `chat-tasks` | `chat` |
   | `background-task` | `background` |
   | `researcher` | `researcher` |
   | `voice-research` | `voice-research` |

4. On a branch, commit with the new version in the message, so that you can find it later with `git log --grep <version>`:

   ```bash
   git commit -am "Shorten the voice agent's answers (voice-agent <version>)"
   ```

5. Open a pull request and merge it, then update the repository on the server.
6. On the server, rebuild and recreate the services that you run, as in the [Setup Guide](setup-guide.md):

   ```bash
   docker compose --profile gateway build gateway
   docker compose --profile telegram build telegram
   docker compose --profile brain build brain
   docker compose --profile gateway up -d --force-recreate gateway
   docker compose --profile telegram up -d --force-recreate telegram
   docker compose --profile brain up -d --force-recreate brain
   ```

## Add a prompt

1. Write a Markdown file in `src/homespeaker/` that starts with the four fields above. The name must be new and hold no comma. `model_setting` names the setting that chooses the model.
2. Add its name and path to `FILES` in [`src/homespeaker/prompts.py`](../src/homespeaker/prompts.py).
3. In the code that uses it, take the text from `prompts.load("<name>")`. If its model calls are traced, also put the prompt's `carried` on the record of each call, as `src/homespeaker/agent.py` does. Without it, the trace does not name the prompt.
4. Run `make check`.

## What a prompt registry is, and why there is none

A prompt registry is a service that keeps prompts outside the code: a program asks it for a prompt by name and version, or by a tag such as `production`. Phoenix has one, called [prompt management](https://arize.com/docs/phoenix/prompt-engineering/how-to-prompts/using-a-prompt). It can change a prompt without a build.

The home has none. Here one person changes a prompt together with its code and tests, so Git already does the job, and a registry would add a second place for each text and something more to run. The [decision record](adr/prompts-stay-in-git-without-a-registry.adr.md) says when to think again.
