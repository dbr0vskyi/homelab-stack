# Setup Guide

How to install the homelab stack on a Raspberry Pi 5 (or a Mac for development).

## Prerequisites

- Raspberry Pi 5 (Raspberry Pi OS or another Debian-based system), or an Apple Silicon Mac
- Docker with Compose v2
- [uv](https://docs.astral.sh/uv/) for the Python project

```bash
# Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER   # log out and back in

# uv
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Infrastructure

```bash
git clone https://github.com/dbr0vskyi/homelab-stack.git
cd homelab-stack

./scripts/setup.sh            # full setup: .env, volumes, services, monitoring

# or step by step
./scripts/setup.sh prereq     # check prerequisites
./scripts/setup.sh env        # create .env with generated passwords
./scripts/setup.sh volumes    # create the Docker volumes, write Phoenix's three values to .env
./scripts/setup.sh services   # start the services
./scripts/setup.sh position   # optional: store the home's position in .env, for the weather
./scripts/setup.sh ssl        # optional: TLS certificates (Tailscale or self-signed)
```

`setup.sh env` copies `.env.example` to `.env` and fills in a random Postgres password. `setup.sh volumes` writes the three Phoenix values (see [Traces](#traces)). Add the remaining keys by hand. `.env` is git-ignored: never commit it.

## The Python project

```bash
uv sync                       # installs Python 3.14 and the main dependencies, not the speech engines
uv run homespeaker config     # shows the settings it read, secrets masked
make check                    # lint, types, shell syntax, tests
make hooks                    # git hooks: secret scan, lint and the check for personal details
```

### Personal details

The repository is public, so git hooks and CI refuse personal details before they are published. A personal detail is a word of your private word list, or a value that is personal whatever it says: an email address, a Tailscale host name, a hardware (MAC) address or a home folder path. Made-up values such as addresses at `example.com` pass.

| When | What is checked |
| --- | --- |
| `git commit` and `git merge` | the added lines, the names of added and renamed files, the message, and the author's and committer's addresses |
| `git push` | the same of each commit the remote does not have, and the names of the pushed branches |
| CI, for a pull request | the added lines, file names and messages of its commits, for the four kinds of value only: CI has no word list |

`make hooks` installs the hooks. In an existing clone, run `make hooks` once: `pre-commit install` alone does not add the commit-message and push checks. It does not replace a `commit-msg` or `pre-push` hook of your own: rename yours to `commit-msg.local` or `pre-push.local` in the same folder, and it runs before the check. `pre-commit run --all-files` does not run this check. If a commit is refused for its address, turn on GitHub's private email address and set it, at `users.noreply.github.com`, with `git config user.email`.

**The word list** holds what only your household can know, such as names and places. It is `~/.config/homelab/private-words.txt`, outside every clone. To keep it elsewhere, set the environment variable `PRIVATE_WORDS_FILE` to its path; it is not read from `.env`. A list inside the repository is refused unless git ignores it. Without a list, only the four kinds of value are checked.

- Write one entry per line, a word or a phrase. Blank lines are left out.
- A `#` at the start of a line or after a space begins a comment.
- Case and diacritics do not matter, and a phrase is found across spaces, hyphens, underscores and line breaks.
- An entry is found as a whole word. Start it with `*` to find it inside a longer word too. A `*` at the end is refused.

**A false alarm** on one of the four kinds of value is allowed by a line in `.allowed-shapes` that holds the exact value, with the reason after a `#`. Add only values that are made up or belong to a tool. A word of the list cannot be allowed.

**Texts that do not go through git** are not checked by any hook. Check the text of a pull request, an issue or a comment with `make text-check` before posting it:

```bash
make text-check FILE=body.md      # a file
make text-check < body.md         # or standard input
```

It exits non-zero when it finds something, and names the kind and the line, never the value.

### Asking the text agent

```bash
uv run homespeaker ask "<question>"
```

`ask` needs `ANTHROPIC_API_KEY` in `.env`. These are optional:

- `PHOENIX_API_KEY`: with it set, each question is traced in [Phoenix](#traces) after the answer is printed, also when the model call failed.
- `SPEAKER_LLM_MODEL`: the Claude model the agent uses.
- `SPEAKER_HOME_POSITION`: the position whose weather is given when no place is named.

### Judging saved answers

A second model can score the answers of a saved evaluation report: [the page on evaluations](../evals/README.md) explains how, and how to check that its scores can be trusted.

| Variable | Value |
| --- | --- |
| `SPEAKER_JUDGE_MODEL` | the Claude model that is the judge, which scores saved answers and [real answers](#judging-real-answers), `claude-opus-5-6` by default |
| `ANTHROPIC_API_KEY` | as for `ask` |

## The voice gateway

`homespeaker gateway` connects to the speaker, turns speech into text, asks the text agent and speaks the answer. Speech-to-text and the voice run on the machine itself.

A question that needs current information the text agent does not surely have, such as news, opening hours, prices, results or who holds an office now, is handed over to [the smart agent](#the-smart-agent), the brain. The speaker says `Let me check.` and then speaks the brain's reply. Questions about the time, trams, the weather and general knowledge, and wishes to do something, such as setting a timer, stay with the quick text agent.

The text of a handed-over question goes to the brain and to web searches. The brain has to run for this: without it the speaker says `Let me check.` and asks the quick agent twice, the second time for the answer it speaks.

A hand-over with one search costs 3 to 4 cents, against 0.1 cent for a normal question. The sum added up from the journal leaves out the text agent's model calls of a question whose reply was pending, or that was cancelled while the brain worked on it.

### Settings

Add to `.env`:

| Variable | Value |
| --- | --- |
| `ENABLE_GATEWAY` | `true`, so that the scripts create its volume and socket folder and start it |
| `SPEAKER_HOST` | the speaker's address, such as its `.local` name or IP address |
| `SPEAKER_API_KEY` | the firmware's `api_encryption_key` |
| `SPEAKER_LANGUAGE` | `en`, the only language for now |
| `SPEAKER_PLACE_NAMES` | place names you often say, separated by commas, so that they are heard right; the list in the repository is public |
| `ANTHROPIC_API_KEY` | as for `ask` |
| `SPEAKER_FOLLOW_UP_SECONDS` | how long the speaker waits for speech when it listens again after an answer, without the wake word: 0 to 15, `5` by default; `0` turns listening again off |
| `SPEAKER_FOLLOW_UP_PAUSE_MS` | the pause after the answer before it listens again, in milliseconds, so that it does not hear its own echo: 0 to 5000, `300` by default; `0` is no pause |
| `SPEAKER_FOLLOW_UP_TURNS` | how many follow-up answers in a row before "Hey Jarvis" is needed again: 0 to 20, `8` by default; `0` turns listening again off |
| `SPEAKER_HOME_POSITION` | the position whose weather is given when no place is named: latitude and longitude with a comma between them; set it with `./scripts/setup.sh position` |

`./scripts/setup.sh position` is the way to set the home's position: it asks for it without showing what you type and stores it in `.env`. Open-Meteo gets the exact position, unrounded, with each request for the weather at home, and may keep coordinates in its server logs for up to 90 days. Then recreate the gateway, the bot and the smart agent, those that you run. To remove the position, empty its line in `.env` by hand and recreate them in the same way.

```bash
docker compose --profile gateway up -d --force-recreate gateway
docker compose --profile telegram up -d --force-recreate telegram
docker compose --profile brain up -d --force-recreate brain
```

The gateway does not start without `SPEAKER_HOST`, `SPEAKER_API_KEY` and `ANTHROPIC_API_KEY`. `SPEAKER_HOME_POSITION` may stay empty: then only weather questions that name a place are answered.

The weather comes from [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) and the place names from GeoNames (CC BY 4.0).

An older `.env` has no line for `SPEAKER_HOME_POSITION`. Run `./scripts/setup.sh volumes` before the gateway starts: it adds the line with an empty value.

### Starting it

```bash
./scripts/setup.sh volumes                       # the volumes, the socket folder, Phoenix's values
sudo cp config/systemd/speaker.slice /etc/systemd/system/   # once
sudo systemctl daemon-reload                                # once
docker compose --profile gateway build           # again after each update of the code
docker compose --profile gateway up -d gateway
docker compose logs -f gateway
```

The first start downloads the speech models into the volume `homelab_gateway_data`, so it takes longer; later starts download nothing. The gateway uses the host's network, listens on no TCP port and runs as user 1000. The account that starts it must be user 1000 too, the first user of Raspberry Pi OS, or the gateway cannot make its control socket and says so in its log.

The keys (`ANTHROPIC_API_KEY`, `SPEAKER_API_KEY` and `PHOENIX_API_KEY`) and `SPEAKER_HOME_POSITION` stay in `.env` and reach the container as files in `/run/secrets`. Compose does not start the gateway while one of these names has no line in `.env`; an empty value means not set. `setup.sh volumes` adds missing names. After changing a key or the position, run `docker compose --profile gateway up -d --force-recreate gateway`.

The two `sudo` lines give the gateway the first call on busy cores while it listens and answers. Without them it still runs, but slower beside other work.

The service declares a memory limit, but a Raspberry Pi that boots with `cgroup_disable=memory` does not enforce it. The program bounds its own memory: one copy of each model, one turn at a time and a recording of at most 15 seconds.

On a busy Pi 5 speech-to-text takes about a second for a question, and the gateway with its two speech programs uses about 510 MB (see the records in `docs/adr/`). A question that sounds like one about trams is transcribed a second time, with the busiest stops of the cached timetable as hints, which takes additional time.

### say and voice-check

```bash
uv run homespeaker say "Dinner is ready"
```

`say` needs `SPEAKER_HOST` and `SPEAKER_API_KEY`. It hands the text to a gateway running on the same machine, or connects to the speaker itself when none runs, which needs the speech extra. It is refused while a spoken turn is under way.

```bash
uv sync --extra speech
uv run homespeaker voice-check question.wav
```

`voice-check` takes a 16-bit PCM WAV file and needs `ANTHROPIC_API_KEY`. It prints the transcript, the answer and the time of each stage, with no speaker.

The test with the real models is left out of `make check`:

```bash
uv sync --extra speech
uv run python -m homespeaker.voice.models        # fetch the models
uv run pytest -m real_models
```

## The Telegram bot

`homespeaker telegram` answers text messages with [the smart agent](#the-smart-agent), which remembers the chat, sets reminders and researches on the web. An answer that takes longer than 60 seconds is announced, and sent when it is ready. The bot also tells the owner when the speaker is down, what failed yesterday and when the month's Claude cost passes a set amount. It asks Telegram for messages, so it needs no open port.

1. In Telegram, send `/newbot` to [@BotFather](https://t.me/BotFather) and pick a name. Put the token in `.env` as `TELEGRAM_BOT_TOKEN`, and nowhere else: whoever has it controls the bot.
2. Send your new bot any message, then print your account's number. Do this while the bot is not running.

   ```bash
   uv run homespeaker telegram --list-accounts
   ```

3. Put the number in `.env` as `TELEGRAM_ACCOUNTS`. More accounts follow after commas; each has to write to the bot first. The first account gets the alerts. Everybody else gets no answer.
4. The smart agent has to run for the bot to answer: set it up and start it as under [The smart agent](#the-smart-agent). The bot itself needs `ANTHROPIC_API_KEY` in `.env`, for its check of unanswered questions and its [reading of finished conversations](#reading-finished-conversations). Set `ENABLE_BRAIN=true` and `ENABLE_TELEGRAM=true` in `.env` and start the bot:

   ```bash
   ./scripts/setup.sh volumes
   docker compose --profile telegram build telegram    # again after each update of the code
   docker compose --profile telegram up -d telegram
   ```

`SPEAKER_SPEND_ALERTS` holds the amounts of the spending alerts in US dollars, `5,10,20` by default. The cost counts every model call in the journal: those of the speaker, the bot, the smart agent, the checks, the readings and the judge calls on [real answers](#judging-real-answers). It counts web searches, cached tokens at the prompt cache's prices and a long prompt at its higher prices. `homespeaker ask`, `eval`, `case-eval` and `reading-eval` are not counted, so the Claude Console has the exact figure. The bot runs on the Pi, so it cannot tell when the whole Pi or its internet connection is down.

After an update of the code, run `./scripts/setup.sh volumes`: it adds the names of new secrets to `.env`, and Compose does not start a service while one has no line there.

### Marking answers

Under each answer of [the smart agent](#the-smart-agent) the bot shows two buttons, so that you can keep the answers that were good or bad:

- 👍 marks the answer as good, 👎 marks it as bad. `↩ Take back` removes the mark and shows both buttons again.
- After 👎 you can say why: `Wrong facts`, `Didn't help`, `Wrong tone`, `Too long`. Tap a reason again to remove it.

Greetings, reminders, alerts and the other messages of the bot have no buttons.

**The words are kept.** So that a press can be kept, sent answers with their questions are stored for 2 days, and at least a day after you take a mark back. An answer whose sending ended with no word whether it arrived, such as after a time-out, is kept too, for the same 2 days unless someone marks it. A marked answer is stored until you delete it. An unmarked answer for which a [reading of its conversation](#reading-finished-conversations) kept a finding is stored for 30 days from that reading. Each file also holds what the answer rests on, such as the earlier question and answer and what the tools returned.

- **Where:** in the data folder, under `marked/`, one file for each answer, readable by the services' user only. In the containers that is the Docker volume `homelab_gateway_data`.
- **List, read and delete** the marked answers. The list shows no words:

  ```bash
  docker compose --profile telegram exec telegram homespeaker marked                      # list
  docker compose --profile telegram exec telegram homespeaker marked show <id>            # one in full
  docker compose --profile telegram exec telegram homespeaker marked show --all --json    # all, as JSON
  docker compose --profile telegram exec telegram homespeaker marked delete <id>          # one
  docker compose --profile telegram exec telegram homespeaker marked delete --all
  ```

  Where an answer also holds a finding, `marked delete` removes the mark only.

- **Turn the buttons off** with `SPEAKER_CASE_DAYS=0` in `.env`, then start the services you run again with their `up -d` commands. No new answer gets buttons or is kept, the unmarked ones are deleted when the bot starts, and the unmarked answers with a finding also when the gateway starts. Marked answers stay, and the buttons under them still work: taking a mark back then deletes the answer, or, where it holds a finding, removes the mark only.

### Reading finished conversations

A conversation at the speaker ends after 5 minutes without a further turn, and one in a Telegram chat after 30 minutes without a further message or answer. When it holds at least two answered questions, or one answered question and the thanks that ended a talk at the speaker as the person's last words, it is **sent to Claude once more as a whole**, with the model of `SPEAKER_LLM_MODEL`: **what people at home said, guests included**, and the answers, each marked as spoken or written and as interrupted or not. At most the latest 20 questions and thanks are sent together. The reading looks for signs in how the person went on, such as thanks or a correction, of whether an answer was good or bad. Background tasks, reminders, alerts and the late answer to a spoken question are not part of a conversation.

- **What is kept:** only answers that got a sign. Each keeps a finding: good or bad, the kind of sign, the reasons of a bad one, one sentence on how the conversation went and the time of the reading. The finding is stored with the kept answer, under `marked/` as for [marked answers](#marking-answers), with the words of the question and the answer and what the answer rests on. It is a hint and not your rating: a mark of yours stays as it is.
- **How long:** 30 days from the reading for an answer you have not marked. A marked answer stays until you delete it.
- **List, read and delete** the findings. The list shows no words:

  ```bash
  docker compose --profile telegram exec telegram homespeaker findings                    # list
  docker compose --profile telegram exec telegram homespeaker findings show <id>          # one in full
  docker compose --profile telegram exec telegram homespeaker findings delete <id>        # one
  docker compose --profile telegram exec telegram homespeaker findings delete --all
  ```

  Deleting the finding of an unmarked answer deletes the answer. A marked answer keeps its mark. In a home without the bot, run the same commands with `docker compose --profile gateway exec gateway`.

- **Turn it off** with `SPEAKER_CASE_DAYS=0` in `.env`, then start the services you run again with their `up -d` commands. No conversation is held or read, and the unmarked answers with a finding are deleted when the gateway or the bot starts. The same setting turns off the [buttons under answers](#marking-answers) and the keeping of [unanswered questions](#unanswered-questions).

After an update of the code, build and start the gateway and the bot together: an older one cannot read a kept answer that holds a finding.

### Unanswered questions

The speaker, the bot and [the smart agent](#the-smart-agent) keep each question that got no useful answer, so that you learn what the home is missing. **What people at home said is kept, guests included:** the words of the question and the answer. A voice message or a photo sent to the bot is kept as its kind only, never its content.

- **Where:** in the data folder, under `unanswered/`. In the containers the data folder is `/data`, the Docker volume `homelab_gateway_data`, and only the services' user can read the cases.
- **How long:** `SPEAKER_CASE_DAYS` days, 30 by default. Set it in `.env`; `0` turns the keeping off, makes no check and no issue for questions, and deletes the questions that are kept. It also turns the [buttons under answers](#marking-answers) off. [Feature requests](#feature-requests) and marked answers stay. After a change, start the services you run again, with the same `up -d` commands as above.
- **Read and delete**, where the data is:

  ```bash
  docker compose --profile telegram exec telegram homespeaker unanswered                  # list
  docker compose --profile telegram exec telegram homespeaker unanswered show weather     # one group in full
  docker compose --profile telegram exec telegram homespeaker unanswered delete <id>      # one case
  docker compose --profile telegram exec telegram homespeaker unanswered delete --all
  ```

  In a home without the bot, the same commands run in the voice gateway:

  ```bash
  docker compose --profile gateway exec gateway homespeaker unanswered                    # list
  docker compose --profile gateway exec gateway homespeaker unanswered show weather       # one group in full
  docker compose --profile gateway exec gateway homespeaker unanswered delete <id>        # one case
  docker compose --profile gateway exec gateway homespeaker unanswered delete --all
  ```

From 9:00, at most once a day, the bot tells the first account about new cases and new [feature requests](#feature-requests). With a GitHub token it also opens issues in this repository, and reopens one that was closed: one for each missing ability that a question or a feature request names, one for each repeated technical failure, one for misunderstood questions and one for answers that a tool contradicted. A misunderstood or contradicted question asks for no ability. After an update of the code, build and start the bot together with the gateway and the brain: an older bot cannot read a case with a new cause and leaves it out. The repository is public: an issue's title and text come from fixed words only, never from what anyone said. Without the token the cases are kept and you are told all the same.

To make a fine-grained token:

1. In GitHub, open Settings, Developer settings, Personal access tokens, Fine-grained tokens, and generate a new token.
2. Under Repository access, choose "Only select repositories" and pick `homelab-stack`, this repository only.
3. Under Permissions, Repository permissions, set Issues: Read and write. Give it nothing else; GitHub adds read access to metadata itself.
4. Put it in `.env` as `GITHUB_ISSUES_TOKEN`, and nowhere else. Then run `docker compose --profile telegram up -d --force-recreate telegram`.

A token expires on the date you chose. After that, the bot logs a warning at each day's run and opens nothing: make a new token the same way and replace the old one in `.env`.

### Feature requests

A feature request is something that a person asked the home to learn to do and agreed to have noted. It has a title and a text of what it should do, **in the words of what was asked**.

- **Where:** in the data folder, under `feature-requests/`, readable by the services' user only.
- **How long:** until you delete it. No number of days deletes feature requests.
- **With `SPEAKER_CASE_DAYS=0` they are still kept, told to you and given issues.**
- **Issues:** with a GitHub token, the issue names the missing ability only, never the title or the text.
- **Read and delete**, where the data is:

  ```bash
  docker compose --profile telegram exec telegram homespeaker unanswered requests                  # list
  docker compose --profile telegram exec telegram homespeaker unanswered requests delete <id>      # one
  docker compose --profile telegram exec telegram homespeaker unanswered requests delete --all
  ```

  In a home without the bot, the same commands run in the voice gateway:

  ```bash
  docker compose --profile gateway exec gateway homespeaker unanswered requests                    # list
  docker compose --profile gateway exec gateway homespeaker unanswered requests delete <id>        # one
  docker compose --profile gateway exec gateway homespeaker unanswered requests delete --all
  ```

A home without the bot is told of no feature request and gets no issue for one. After an update of the code, build and start the services you run together: an older bot neither tells of feature requests nor makes their issues.

## The smart agent

`homespeaker brain` is a larger agent, a service of its own. It remembers a conversation, sets reminders and researches on the web. Programs on the same machine ask it over a socket, so it opens no port. The voice gateway [hands some spoken questions to it](#the-voice-gateway). [The Telegram bot](#the-telegram-bot) asks it to answer each text message. You can also ask it with `homespeaker think`.

1. Set these in `.env`:

   | Variable | Value |
   | --- | --- |
   | `ENABLE_BRAIN` | `true`, so that the scripts create its volume and socket folder and start it |
   | `SPEAKER_BRAIN_MODEL` | the Claude model it plans, answers, summarizes and takes spoken questions with, `claude-sonnet-5-6` by default |
   | `SPEAKER_RESEARCHER_MODEL` | the Claude model that does its research on the web, `claude-haiku-5-5` by default. With a model without a price in the code in either of the two settings, no model is asked |
   | `TELEGRAM_ACCOUNTS` | your account's number first, as for the bot: the owner |
   | `ANTHROPIC_API_KEY` | as for `ask` |
   | `PHOENIX_API_KEY` | optional: with it set, each run is [traced](#traces) |
   | `SPEAKER_HOME_POSITION` | optional: the position whose weather is given when no place is named, as for the gateway |
   | `SPEAKER_CASE_DAYS` | optional: how long [unanswered questions](#unanswered-questions) are kept, 30 days by default; `0` keeps none |
   | `SPEAKER_LLM_MODEL` | optional: the Claude model that checks whether a late answer was useful, `claude-haiku-5-5` by default, the same setting as for the gateway and the bot |

2. Build and start it:

   ```bash
   ./scripts/setup.sh volumes                  # the volume and the socket folder
   docker compose --profile brain build brain  # again after each update of the code
   docker compose --profile brain up -d brain
   ```

3. Ask it, as user 1000, the account that owns the socket:

   ```bash
   uv run homespeaker think "Name three uses for a lemon."
   uv run homespeaker think "Say more about the second one."
   ```

   The second question works because the conversation is remembered.

`think` needs no key, keeps a conversation of its own and cannot set reminders. Reminders and late answers reach Telegram through the bot, so they are sent only while the bot runs.

The spending alerts count every model call in the journal: those of the speaker, the bot, this service, the checks, the readings and the judge calls on [real answers](#judging-real-answers). They count web searches, cached tokens at the prompt cache's prices and a long prompt at its higher prices. `homespeaker ask`, `eval`, `case-eval` and `reading-eval` are not counted, so the Claude Console has the exact figure.

## Judging real answers

The [smart agent](#the-smart-agent) has the judge, the model of `SPEAKER_JUDGE_MODEL`, score some real answers in the background: those that the bot or the speaker sent a person, and the results of background tasks. It scores whether an answer was helpful, grounded in what the tools returned, and right in tone. A score changes nothing: no answer is held back, changed or sent again.

### Which answers go to the judge's model

- 1 answer in 10, picked at random.
- Each answer with a bad sign: a 👎, a [finding](#reading-finished-conversations) that says it was bad, or a [case of its question](#unanswered-questions) (not one that only says that Telegram did not take the answer).
- The answers that you have the command `rejudge` judge, as below: every real answer of the chosen days whose trace Phoenix holds, except a handed-over answer whose trace holds no run of the brain. Such an answer is neither judged nor counted in what `rejudge` says it costs.

The judge gets the question, the answer, the earlier exchanges kept with it, when it was asked, whether it was spoken, and the tool calls with their tool results. That includes **what people at home said, guests' words too**. It is not told how the person reacted. An answer read back from its trace comes without earlier exchanges.

Until it is judged, a chosen answer waits in the data folder, under `waiting/`, in a file that only the services' user can read, until it is judged or left out. A file that is still there after 48 hours is deleted within the following day, also while the smart agent does not run, as long as the bot or the gateway does.

### Limits

The smart agent judges at most 10 answers a day. All judging of real answers stops for the calendar month once its calls cost 7.50 US dollars, those of `rejudge` included; its answers do not count towards the 10 a day. Days and months are those of `SPEAKER_TIMEZONE`. An answer that a limit leaves out is not judged later, unless a new bad sign reaches it, and the log counts how many were left out. A judge model without a price in the code judges nothing.

### What is recorded

- **On the answer's trace** in [Phoenix](#traces), with `PHOENIX_API_KEY` set: each score (`helpful`, `grounded`, `tone`) with its verdict, explanation, judge model, prompt version and why the answer was chosen; your mark as `thumb`, with its reasons; a finding as `reaction`, with its kind of sign and the sentence on the conversation. Each annotation is deleted with its trace, [after 30 to 37 days](#how-long-traces-are-kept). A mark that you take back or delete removes its `thumb`, and a finding that you delete removes its `reaction`.
- **In the history**, `feedback/history.jsonl` in the data folder, with or without Phoenix: a line for each score, mark and finding, with the time, way in, verdict, reasons or kind of sign, why it was chosen, the judge and the prompt versions and models of the answer. It holds no words. A line is kept for a year.

Marks and findings that were there before the smart agent first ran with this are neither judged nor recorded.

### The commands

Both run in the smart agent's container:

```bash
docker compose --profile brain exec brain homespeaker feedback                              # shares, thumbs and findings of the last 30 days
docker compose --profile brain exec brain homespeaker feedback --since YYYY-MM-DD --until YYYY-MM-DD
docker compose --profile brain exec brain homespeaker rejudge --since YYYY-MM-DD            # judge again, up to today or --until
```

`feedback` gives the share of passes of the answers picked at random only, and says `not enough yet` under 20. `rejudge` needs `PHOENIX_API_KEY` and `ANTHROPIC_API_KEY`. It first says how many answers it would judge and what they cost at most, and asks before it makes a call; `--yes` skips the question.

### Turning it off

Set `SPEAKER_CASE_DAYS=0` in `.env`, then start the services you run again with their `up -d` commands. No real answer is chosen or judged, `rejudge` makes no call, and what waits is deleted when the smart agent starts. Marks and findings that still exist are recorded all the same.

### Updating

After an update of the code, build and start the smart agent (the brain), the bot and the gateway together. Until both the brain and the bot are updated, an answer that reaches the bot through the outbox, such as a late answer, can arrive without buttons. An older gateway or `marked` command cannot read newly kept answers.

## Traces

A trace records one question to the agent: the question, the answer, each model call with its tokens and cost, each tool call and how long each step took. The traces are kept on the Pi by [Arize Phoenix](https://github.com/Arize-ai/phoenix), the Compose service `phoenix`. It is optional and no script starts it.

### Starting Phoenix

Check first that `docker version` shows a server version of 28.0.0 or newer. Older versions let other machines on your home network reach a port that is published on `127.0.0.1` only.

```bash
docker version
./scripts/setup.sh volumes                        # the volume, and Phoenix's three values in .env
docker compose --profile tracing up -d phoenix
```

Then recreate the gateway and the smart agent, those that you run, so that they get the key. After an update of the code, build their images first.

```bash
docker compose --profile gateway up -d --force-recreate gateway
docker compose --profile brain up -d --force-recreate brain
```

Compose does not start either of them while the line of one of its secrets is missing from `.env`; `setup.sh volumes` adds the missing lines.

`setup.sh volumes` writes a random value for `PHOENIX_API_KEY`, `PHOENIX_SECRET` and `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` where `.env` has none, and prints none of them. It needs a `.env`, so run `setup.sh env` first on a new machine. Leave `PHOENIX_URL` empty: each program then finds Phoenix by itself.

### Signing in the first time

Open `http://127.0.0.1:6006` in a browser on the Pi, or see below for your other devices. Sign in as `admin@localhost`. The first password is the value of `PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD` in `.env`. Phoenix then asks for a new password. From then on the value in `.env` no longer applies.

### Opening a trace

On the Projects page open `homespeaker`, which holds the questions you asked, or `homespeaker-evaluation`, which holds the runs of the text agent's suites of `homespeaker eval`. Runs of the smart agent's suites are not traced. Click a trace to see its entries, their times and the cost of each model call.

### How long traces are kept

- Once a week, on Sunday at 00:00 UTC, Phoenix deletes the traces that are more than 30 days old. So a trace can stay up to 37 days. A run that was missed because Phoenix was stopped is not made up. The age of 30 days is set when the store is new.
- When the stored data takes more than 2 GiB, Phoenix takes no new traces. It checks once a minute and deletes nothing to make room.
- Traces are in no backup. `manage.sh reset` keeps their volume.

### Deleting all traces

This also deletes Phoenix's users and passwords, so you sign in again as the first time.

```bash
docker compose --profile tracing rm -sf phoenix
docker volume rm homelab_phoenix_data
./scripts/setup.sh volumes
docker compose --profile tracing up -d phoenix
```

### After a reset

`./scripts/manage.sh reset` does not stop a running `phoenix` and keeps the volume with its traces. The kept store keeps its password, so the new first password in `.env` does not open it. Delete all traces, as above, for a store that takes the new one.

The store takes the new `PHOENIX_API_KEY` only once `phoenix` is recreated:

```bash
./scripts/setup.sh env
./scripts/setup.sh volumes
docker compose --profile tracing up -d --force-recreate phoenix
```

Then recreate the gateway and the smart agent as under [Starting Phoenix](#starting-phoenix).

### Changing, updating and stopping

After you change a `PHOENIX_*` value in `.env`, recreate the services that use it: Phoenix with the command below, and the gateway and the smart agent as above. A new `PHOENIX_SECRET` signs everyone out. If Phoenix rejects a value as too short, empty its line and run `./scripts/setup.sh volumes`, which writes a new one.

```bash
docker compose --profile tracing up -d --force-recreate phoenix
```

The version of Phoenix is fixed in `docker-compose.yml`. `manage.sh update` does not update Phoenix, and neither does Watchtower. After the version in that file changes, `docker compose --profile tracing up -d phoenix` applies it.

To stop Phoenix:

```bash
docker compose --profile tracing stop phoenix
```

The programs still try to send while `PHOENIX_API_KEY` is set; answers do not change. To stop sending, empty its line in `.env` and recreate the gateway and the smart agent. The next `./scripts/setup.sh volumes` fills it with a new value, which a running `phoenix` refuses until it is recreated. Phoenix itself does not start while the value is empty.

### Opening it from your own devices

Phoenix listens on the Pi's own loopback address only. [Tailscale Serve](tailscale-setup.md) can give the devices of your tailnet access to it, with one added entry on an HTTPS port of its own. MagicDNS and HTTPS certificates must be enabled. Never use Tailscale Funnel: it would publish the traces to the internet.

First check that port 8446 is free. If the list shows an entry on it, choose another port and use it in the commands below. Then add the entry:

```bash
tailscale serve status
sudo tailscale serve --bg --https=8446 http://127.0.0.1:6006
```

Open `https://<pi-name>.<tailnet-name>.ts.net:8446`, with the names of your Pi and your tailnet. To remove this entry and no other:

```bash
sudo tailscale serve --https=8446 off
```

Never use `tailscale serve reset`: it removes every entry, also those of other applications on the Pi.

If Tailscale runs in the container `homelab-tailscale` and not on the host, run the same commands inside it. Check the port and add the entry:

```bash
docker exec homelab-tailscale tailscale serve status
docker exec homelab-tailscale tailscale serve --bg --https=8446 http://127.0.0.1:6006
```

To remove this entry and no other:

```bash
docker exec homelab-tailscale tailscale serve --https=8446 off
```

## Monitoring

Prometheus, Grafana and the exporters run in the `monitoring` profile, enabled by `setup.sh`.

- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000` (credentials in `.env`)

See [monitoring.md](monitoring.md).

## Remote access

Remote access is through Tailscale only, from devices in your tailnet. Nothing is published to the internet with Tailscale Funnel. See [tailscale-setup.md](tailscale-setup.md).

## Management

```bash
./scripts/manage.sh status
./scripts/manage.sh logs postgres
./scripts/backup.sh
./scripts/restore.sh <backup-file>
```

Run any script without arguments to see all options.

## Troubleshooting

| Problem | Solution |
| --- | --- |
| Postgres unhealthy | `docker compose logs postgres` |
| Certificate warnings | `./scripts/setup.sh ssl` with MagicDNS enabled |
| `homespeaker config` exits 2 | The output names the invalid variable; fix it in `.env` |
| `homespeaker ask` exits 2 | The output names the missing key or the invalid variable; fix it in `.env`. It also exits 2 for an empty question |
| `homespeaker ask` exits 1 | The model call failed; the printed line names the cause, such as a rejected key or no connection. An API that stays silent for 15 seconds is tried once more, then counts as no connection |
