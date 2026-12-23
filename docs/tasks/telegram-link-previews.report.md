# Code report: telegram-link-previews

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_telegram_bot.py::test_every_message_asks_for_no_link_preview` |
| AC 2 | done | `tests/test_telegram_bot.py::test_a_message_is_sent_as_it_is_written` |
| AC 3 | done | The criterion is about the spec's own text, which no command or caller of the program shows, so `tests/test_telegram_bot.py` holds a test that reads the spec instead. |

## Verification

The phase's test runs were of `tests/test_telegram_bot.py` only:

- Before the code change (`uv run pytest tests/test_telegram_bot.py`): 71 passed, 1 failed. The failure was `test_every_message_asks_for_no_link_preview`, because no send held `link_preview_options`.
- After the code change (the same command): 72 passed.

The plan's commands, `uv run pytest` and `make check`, were not run by the code step. The engine's preview (`tempergraph self-check`) exited 127 with "the engine is not installed", so the gate's run is the first run of both.

After a formatting fix in the test file, on the two changed files:

- `uv run ruff check`: passed.
- `uv run ruff format --check`: passed.
- `uv run mypy`: passed.
- `uv run pytest tests/test_telegram_bot.py`: 72 passed.

## Deviations

- None from the plan.
- Two new tests passed before the code change. `test_a_message_is_sent_as_it_is_written` is the plan's guard. `test_the_spec_says_why_no_link_preview_is_asked_for` passed because discovery had already written TGB-B47.
- `test_the_spec_says_why_no_link_preview_is_asked_for` only searches a document's text. Row 1.3 asks for it, and AC 3 is about that document; it breaks if the behaviour is reworded.

## Specs read outside the plan's front matter

Searched `docs/specs/` for what the changed file gives to someone outside (its command, settings and sends):

- `outbox.spec.md`: the behaviours on sending a message of the outbox, its order and its failures
- `owner-alerts.spec.md`: ALR-B6 (the message links the issues) and the other alerts
- `brain.spec.md`: the behaviours that ask for sources as links (BRAIN-B12)

None is made false by the change.
