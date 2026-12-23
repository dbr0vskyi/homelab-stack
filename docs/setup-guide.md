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
./scripts/setup.sh volumes    # create the Docker volumes
./scripts/setup.sh services   # start the services
./scripts/setup.sh ssl        # optional: TLS certificates (Tailscale or self-signed)
```

`setup.sh env` copies `.env.example` to `.env` and fills in a random Postgres password. Add the remaining keys by hand. `.env` is git-ignored: never commit it.

## The Python project

```bash
uv sync                       # installs Python 3.14 and the main dependencies, not the speech engines
uv run homespeaker config     # shows the settings it read, secrets masked
make check                    # lint, types, shell syntax, tests
uv run pre-commit install     # secret scan and lint before each commit
```

### Asking the text agent

```bash
uv run homespeaker ask "<question>"
```

`ask` needs `ANTHROPIC_API_KEY` in `.env`. These are optional:

- `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY`: with both set, each question is traced in Langfuse after the answer is printed, also when the model call failed.
- `SPEAKER_LLM_MODEL`: the Claude model the agent uses.
- `SPEAKER_HOME_POSITION`: the position whose weather is given when no place is named.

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
| `SPEAKER_HOME_POSITION` | the position whose weather is given when no place is named: latitude and longitude with a comma between them |

The gateway does not start without `SPEAKER_HOST`, `SPEAKER_API_KEY` and `ANTHROPIC_API_KEY`. `SPEAKER_HOME_POSITION` may stay empty: then only weather questions that name a place are answered.

The weather comes from [Open-Meteo](https://open-meteo.com/) (CC BY 4.0) and the place names from GeoNames (CC BY 4.0).

An older `.env` has no line for `SPEAKER_HOME_POSITION`. Run `./scripts/setup.sh volumes` before the gateway starts: it adds the line with an empty value.

### Starting it

```bash
./scripts/setup.sh volumes                       # the volume and the socket folder
sudo cp config/systemd/speaker.slice /etc/systemd/system/   # once
sudo systemctl daemon-reload                                # once
docker compose --profile gateway build           # again after each update of the code
docker compose --profile gateway up -d gateway
docker compose logs -f gateway
```

The first start downloads the speech models into the volume `homelab_gateway_data`, so it takes longer; later starts download nothing. The gateway uses the host's network, listens on no TCP port and runs as user 1000. The account that starts it must be user 1000 too, the first user of Raspberry Pi OS, or the gateway cannot make its control socket and says so in its log.

The keys (`ANTHROPIC_API_KEY`, `SPEAKER_API_KEY` and the two Langfuse keys) and `SPEAKER_HOME_POSITION` stay in `.env` and reach the container as files in `/run/secrets`. Compose does not start the gateway while one of these names has no line in `.env`; an empty value means not set. `setup.sh volumes` adds missing names. After changing a key or the position, run `docker compose --profile gateway up -d --force-recreate gateway`.

The two `sudo` lines give the gateway the first call on busy cores while it listens and answers. Without them it still runs, but slower beside other work.

The service declares a memory limit, but a Raspberry Pi that boots with `cgroup_disable=memory` does not enforce it. The program bounds its own memory: one copy of each model, one turn at a time and a recording of at most 15 seconds.

On a busy Pi 5 speech-to-text takes about a second for a question, and the gateway with its two speech programs uses about 510 MB (see the records in `docs/adr/`).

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

`homespeaker telegram` answers text messages with the same agent as the speaker, and tells the owner when the speaker is down, what failed yesterday and when the month's Claude cost passes a set amount. It asks Telegram for messages, so it needs no open port.

1. In Telegram, send `/newbot` to [@BotFather](https://t.me/BotFather) and pick a name. Put the token in `.env` as `TELEGRAM_BOT_TOKEN`, and nowhere else: whoever has it controls the bot.
2. Send your new bot any message, then print your account's number. Do this while the bot is not running.

   ```bash
   uv run homespeaker telegram --list-accounts
   ```

3. Put the number in `.env` as `TELEGRAM_ACCOUNTS`. More accounts follow after commas; each has to write to the bot first. The first account gets the alerts. Everybody else gets no answer.
4. The bot also needs `ANTHROPIC_API_KEY` in `.env`, as `ask` does. With `SPEAKER_HOME_POSITION` it knows the weather at home too. Set `ENABLE_TELEGRAM=true` in `.env` and start it:

   ```bash
   ./scripts/setup.sh volumes
   docker compose --profile telegram build telegram    # again after each update of the code
   docker compose --profile telegram up -d telegram
   ```

`SPEAKER_SPEND_ALERTS` holds the amounts in US dollars, `5,10,20` by default. The cost is worked out from the tokens that the speaker and the bot used; `homespeaker ask`, `eval` and `case-eval` are not counted, so the Claude Console has the exact figure. The bot runs on the Pi, so it cannot tell when the whole Pi or its internet connection is down.

After an update of the code, run `./scripts/setup.sh volumes`: it adds the names of new secrets to `.env`, and Compose does not start a service while one has no line there.

### Unanswered questions

The speaker and the bot keep each question that got no useful answer, so that you learn what the home is missing. **What people at home said is kept, guests included:** the words of the question and the answer. A voice message or a photo sent to the bot is kept as its kind only, never its content.

- **Where:** in the data folder, under `unanswered/`. In the containers the data folder is `/data`, the Docker volume `homelab_gateway_data`, and only the services' user can read the cases.
- **How long:** `SPEAKER_CASE_DAYS` days, 30 by default. Set it in `.env`; `0` turns the keeping off, makes no check and no issue, and deletes what is kept. After a change, start the services you run again, with the same `up -d` commands as above.
- **Read and delete**, where the data is:

  ```bash
  docker compose --profile telegram exec telegram homespeaker unanswered                  # list
  docker compose --profile telegram exec telegram homespeaker unanswered show weather     # one group in full
  docker compose --profile telegram exec telegram homespeaker unanswered delete <id>      # one case
  docker compose --profile telegram exec telegram homespeaker unanswered delete --all
  ```

From 9:00, at most once a day, the bot tells the first account about new cases. With a GitHub token it also opens an issue in this repository for each missing ability, and reopens one that was closed. The repository is public: an issue's title and text come from fixed words only, never from what anyone said. Without the token the cases are kept and you are told all the same.

To make a fine-grained token:

1. In GitHub, open Settings, Developer settings, Personal access tokens, Fine-grained tokens, and generate a new token.
2. Under Repository access, choose "Only select repositories" and pick `homelab-stack`, this repository only.
3. Under Permissions, Repository permissions, set Issues: Read and write. Give it nothing else; GitHub adds read access to metadata itself.
4. Put it in `.env` as `GITHUB_ISSUES_TOKEN`, and nowhere else. Then run `docker compose --profile telegram up -d --force-recreate telegram`.

A token expires on the date you chose. After that, the bot logs a warning at each day's run and opens nothing: make a new token the same way and replace the old one in `.env`.

## The smart agent

`homespeaker brain` is a larger agent, a service of its own. It remembers a conversation, sets reminders and researches on the web. Programs on the same machine ask it over a socket, so it opens no port. The voice gateway [hands some spoken questions to it](#the-voice-gateway). The Telegram bot does not ask it yet. You can also ask it with `homespeaker think`.

1. Set these in `.env`:

   | Variable | Value |
   | --- | --- |
   | `ENABLE_BRAIN` | `true`, so that the scripts create its volume and socket folder and start it |
   | `SPEAKER_BRAIN_MODEL` | the Claude model it uses, `claude-sonnet-5-6` by default. A model without a price in the code is not asked |
   | `TELEGRAM_ACCOUNTS` | your account's number first, as for the bot: the owner |
   | `ANTHROPIC_API_KEY` | as for `ask` |
   | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | optional: with both set, each run is traced |
   | `SPEAKER_HOME_POSITION` | optional: the position whose weather is given when no place is named, as for the gateway |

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

The spending alerts price the input and output tokens of the runs the service records in the journal; they do not count web searches or the prompt cache's own prices yet, so the Claude Console has the exact figure.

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
