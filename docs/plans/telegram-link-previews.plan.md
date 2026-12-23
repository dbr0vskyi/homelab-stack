---
task: telegram-link-previews
complexity: simple
status: completed
specs: [docs/specs/telegram-bot.spec.md]
---

# Plan: no link previews in the bot's messages

## 0. Hand-off

- Triage note: `docs/tasks/telegram-link-previews.triage.md`
- Discovery hand-off: `docs/tasks/telegram-link-previews.handoff.md`
- Specs read: `docs/specs/telegram-bot.spec.md`
- Why this design: the preview setting is one application default, so every message of the bot gets it, one added later too (triage A4). It is set in `build`, not in `_builder`, because the tests replace `_builder` and would not see a default set there. `list_accounts` sends no message and needs none.
- Extra files opened beyond the reading list:
  - `src/homespeaker/telegram/watch.py`: to see how a test can give an alert a text with a link. No alert does so without cases and a set time of day, so the tests put a stand-in for `Watch` in the bot, which sends a chosen text through the bot's own alert sending.
  - The rest of `tests/test_telegram_bot.py`, and searches of `tests/`: for code that pins what changes. No test pins the signature of `build`, and no row changes a signature or a type.
  - The top of `tests/test_telegram_watch.py` and of `tests/test_outbox.py`, and lines 170-189 of `tests/test_brain_client.py`: for other tests tied to the spec or to the bot.
  - `tempergraph.commands.json` and `Makefile`: for the commands.
- The library is not installed in this worktree, so that the application's `Defaults` reach `send_message` and `reply_text` was not read in its code. Row 1.1 proves it on the request.
- Left to the plan, as the hand-off and triage list it:
  - U1, where the setting is made: R1, row 1.4.
  - A link on the cut of a long message is sent in two messages: no requirement. Splitting stays as TGB-B23 and TGB-B46 state it (triage A3).
  - That Telegram opens no link of a message sent without a preview: no requirement. It is Telegram's behaviour, taken from the task; the tests show what the request asks.
  - No setting turns previews on: no requirement. No spec states such a setting.
- Reach, as the hand-off lists it: the alerts of `watch.py` go through the function that `build` gives it, which sends with the application's bot (R1, no change of `watch.py`). `cli.py` calls `run` and `list_accounts`, whose signatures stay. The builder that the tests put in place of `_builder` stays as it is.
- Every test file runs in the first verification command, so none that carries an id of the bot's spec is left out.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | Every message that the bot sends asks Telegram for no link preview: an answer, each part of a long one, the greeting, the hint about messages that are not text, a message of the outbox and an alert to the owner | TGB-B47, TGB-AC50 |
| R2 | AC 2 | The text of a message reaches Telegram as plain text and unchanged, links included, save for the division into parts | TGB-B46, TGB-AC49, TGB-B23 |
| R3 | AC 3 | The bot's spec states in one behaviour of its own that no link preview is asked for, and why | TGB-B47 |

## 2. Phases

### Phase 1: Messages without link previews

Goal: every message that the bot sends asks Telegram for no link preview, with its text as it was.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_telegram_bot.py` | TGB-AC50 | Add a helper `alerting(monkeypatch, text)` that replaces `bot.Watch` with a class taking the same arguments (`settings`, `journal`, `send`, `now`) whose `run` awaits `send(text)` once. Add one test, commented `# TGB-AC50, AC 1`, of a single run that sends every kind: a question answered with a short text holding a link; a question answered with a text of two parts; `/start`; a photo; a service message (`new_chat_title`), for the other way to the hint; an outbox message of 4,096 characters followed by a link, so two parts with the link in the second; and an alert through `alerting`. Set `telegram.done` to wait until all nine messages are sent. Assert that the sent texts, compared sorted, are the expected nine, that the alert went to `OWNER`, and that every `sendMessage` call in `telegram.calls` has a `link_preview_options` whose JSON is `{"is_disabled": true}` | ✓ 2026-12-23 | |
| 1.2 | test | R2 | `tests/test_telegram_bot.py` | TGB-AC49 | Add one test, commented `# TGB-AC49, AC 2`, of a single run with an answer, an outbox message and an alert (through `alerting`), each with its own text holding a link with a query, `*now*` and `<b>`. Set `telegram.done` to wait for the three messages. Assert that the sent texts, compared sorted, are exactly those three, and that no `sendMessage` call holds `parse_mode` or `entities` | ✓ 2026-12-23 | an answer, an outbox message and an alert arrive as written, as plain text |
| 1.3 | test | R3 | `tests/test_telegram_bot.py` | AC 3 | Add one test, commented `# AC 3`, that reads `docs/specs/telegram-bot.spec.md` under `REPO_ROOT`, takes the part between `## Behaviours` and `## Acceptance criteria`, splits it at each `###` heading, and asserts that exactly one behaviour says `no link preview`, that it is TGB-B47, and that it gives the reason (it names the `words of a chat`) | ✓ 2026-12-23 | |
| 1.4 | code | R1, R2 | `src/homespeaker/telegram/bot.py` | | In `build`, add `.defaults(Defaults(link_preview_options=LinkPreviewOptions(is_disabled=True)))` to the chain on `_builder(settings)`, importing `Defaults` from `telegram.ext` and `LinkPreviewOptions` from `telegram`. Set no other default, in particular no `parse_mode`, so that texts stay plain. Comment why (a link could carry words of a chat to a page's owner, TGB-B47) and why in `build` (the tests replace `_builder`). `_builder`, `list_accounts`, every send call and every signature stay as they are | ✓ 2026-12-23 | |

## 3. Verification

- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_telegram_bot.py` | `uv run pytest` |
| AC 2 | `tests/test_telegram_bot.py` | `uv run pytest` |
| AC 3 | `tests/test_telegram_bot.py` | `uv run pytest` |

## 4. Docs to update

- None
