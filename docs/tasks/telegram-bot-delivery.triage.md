# Triage: telegram-bot-delivery

## Task

`docs/tasks/telegram-bot-delivery.task.md`: one outbox message that Telegram refuses for good must stop holding back the others, and the open points of `docs/tasks/telegram-bot.review.md` are settled.

## Acceptance criteria

1. A message of the outbox that Telegram refuses for good, for example because the person blocked the bot or because the text is not accepted, is removed from the outbox with one warning, and the messages left after it are sent.
2. A message that cannot be sent for the moment (no network, a rate limit, a server error) stays in the outbox and is tried again as before, and messages for other chats are sent meanwhile. The order within one chat is kept.
3. The warning of criterion 1 names the kind of the refusal and holds no word of the message and no account number.
4. The Compose service `telegram` has a stop grace period long enough for an answer in progress to finish, matched to the time limit that the bot's agent has for an answer, and a test holds the two together.
5. The first lines of `tests/test_journal.py`, `tests/test_outbox.py` and `tests/test_telegram_watch.py` name the specs that now own their behaviours: `question-journal.spec.md`, `outbox.spec.md` and `owner-alerts.spec.md`.
6. A test shows that a slow write of the journal in the voice gateway delays no answer: the next spoken turn is answered before the held write ends (JRN-B7).
7. `homespeaker telegram --list-accounts` still does what TGB-B15, TGB-B37 and TGB-B38 state: it reads at most the 100 oldest waiting messages, takes none away, and says when its list may miss accounts. No reviewer has checked this code yet, so the independent review covers it; correct it only where it does not hold.

The task also states, for all criteria: `homespeaker.outbox.send`, `Incoming` and `Reply` keep their names and shapes; behaviour changes go into the spec first; the repository is public, so no real token, account number, name, place or message text in any file or commit; tests never touch the network and replace Telegram at its boundary.

## Intent

- Goal: messages of the home keep reaching people although one of them can never be delivered, and the bot has no open review point left: a restart does not cut off an answer, the tests name the right specs and are complete for JRN-B7, and the account listing has been checked.
- In scope: how the bot treats a failed send of an outbox message; the stop grace period of the `telegram` service and its test; three test docstrings; a test of the gateway's journal write; a review of `--list-accounts`, with a fix only where it breaks TGB-B15, TGB-B37 or TGB-B38.
- Out of scope: smart-agent features, buttons and reminders; a change to `homespeaker.outbox.send`, `Incoming` or `Reply`; telling the writing program or the owner that a message was dropped, beyond the warning; keeping refused messages somewhere for later; how answers to questions (TGB-B30) and owner alerts (`owner-alerts.spec.md`) treat a refusal; splitting long alerts; reading more than 100 waiting messages.
- Assumptions:
  - A1: the chat of a message is the account it is sent to, so a message that names no conversation and one that names the owner's conversation are of one chat and keep their order. If wrong: the owner can get two messages out of order.
  - A2: the "kind of the refusal" is the type name of Telegram's error, as other warnings of the bot name it, and not Telegram's description of the cause. If wrong: the warning does not tell a blocked bot from another refusal of the same type, and its wording and test change.
  - A3: "an answer in progress" is a question the agent is already working on; questions waiting behind it in the same chat and a trace still being sent may be lost at a stop (TGB-B30 allows the lost answer). If wrong: the grace period and the stop behaviour must cover them too.
  - A4: refusal of a later part of a long outbox message removes the whole message; parts already sent stay in the chat and the rest is not sent. If wrong: OUT-B7's neighbour rule for refusals is rewritten.

## Existing documents

- `docs/specs/outbox.spec.md`: what the outbox keeps and how the bot sends it (TGB-B18, OUT-B1 to OUT-B9). OUT-B6 and OUT-AC6 state that any unsendable message holds back all later ones, which criteria 1 and 2 change.
- `docs/specs/telegram-bot.spec.md`: retrying what could not be sent (TGB-B11), no words or accounts in the log (TGB-B12), lost answers (TGB-B30), the listing (TGB-B15, TGB-B37, TGB-B38) and the service (TGB-B16, TGB-B17). Says nothing about a stop.
- `docs/specs/question-journal.spec.md`: JRN-B7 states the slow write; its second scenario (the next spoken turn) has no criterion, JRN-AC7 names another chat only.
- `docs/specs/owner-alerts.spec.md`: the alerts, which use the retry of TGB-B11 but are not outbox messages.
- `docs/specs/text-agent.spec.md`: the only limits on an answer: 15 seconds of silence per try (AGT-B21), two tries per model call (AGT-B22), 5 rounds of tool calls (AGT-B13). No limit for a whole answer.
- `docs/adr/telegram-bot-with-python-telegram-bot.adr.md`: long polling with python-telegram-bot; nothing on refusals or stopping. No criterion contradicts it.
- `docs/research/telegram-polling-across-restarts.rsrch.md`: a fetched message is not handed out again (F3); whether SIGTERM waits for an answer under way is an open question there.
- `docs/tasks/telegram-bot.review.md`: the four open points behind criteria 4 to 7.
- `docs/tasks/telegram-bot.handoff.md`: U2 there took "a refused outbox message is kept and holds back the later ones" as a default, which this task replaces.

## Uncertainties

- U1 terms: what is "the time limit that the bot's agent has for an answer"? Code and specs show no limit for a whole answer: `voice_agent` in `src/homespeaker/telegram/brain.py` sets none, the 20 seconds of `ANSWER_SECONDS` belong to the gateway's spoken turns, and the agent limits only silence per try, tries per call and tool rounds. Shapes whether the bot gets a new answer limit and what the grace period and its test are measured against. Route: owner
- U2 existing behaviour: at SIGTERM, do python-telegram-bot and `src/homespeaker/telegram/bot.py` wait for a handler that is working on an answer, and send it and add its journal entry before the program ends? Shapes whether a grace period alone satisfies criterion 4 or the stop behaviour must change. Route: source
- U3 failures: which of Telegram's errors mean a refusal for good of this message, which mean "for the moment", and what happens to one that is neither (for example a token revoked while running, or an unknown error)? Shapes which messages are deleted, which cannot be undone. Route: source
- U4 limits: when a rate limit names a wait, is it honoured for that chat or for all chats, given TGB-B11's "at most one minute apart"? Detail of the retry timing. Route: plan
- U5 failures: does an outbox file that cannot be read or removed (an operating system error) still stop the whole delivery pass? Detail of the delivery loop. Route: plan

## Gaps

- G1 spec update: an outbox message that Telegram refuses for good is removed and the later ones are sent. Owned by `docs/specs/outbox.spec.md`; OUT-B6 and OUT-AC6 state the opposite, and TGB-B11 in `docs/specs/telegram-bot.spec.md` says an unsent outbox message is tried for as long as it is due. Searched `docs/specs/` for "refus", "blocked": only OUT-B6 covers Telegram refusing a message. Findable
- G2 spec update: a message that cannot be sent for the moment holds back only the later ones of its own chat. Owned by `docs/specs/outbox.spec.md`; OUT-B6 holds back all, and OUT-B9 and TGB-AC16 state one order over all messages. Findable
- G3 spec update: the warning for a dropped, refused message names the kind of the refusal and no word or account number. Owned by `docs/specs/outbox.spec.md`; TGB-B12 and TGB-AC31 keep words and numbers out of the log but state no warning for a refusal. Findable
- G4 spec gap: a stop of the `telegram` service leaves time for an answer in progress to finish. Owned by `docs/specs/telegram-bot.spec.md`. Searched `docs/specs/` for "stop_grace", "grace", "SIGTERM": nothing; TGB-B17 states profile and memory limit only. Findable
- G5 existing behaviour: what a stop of the bot does with answers under way, their journal entry and the outbox delivery (`src/homespeaker/telegram/bot.py`, `build`: the background tasks are cancelled after polling stops). Owned by `docs/specs/telegram-bot.spec.md`; TGB-B30 only says a lost answer is not sent later. Findable
- G6 spec update: a slow journal write in the voice gateway does not delay the next spoken turn, as a criterion a test can carry. Owned by `docs/specs/question-journal.spec.md`; JRN-B7 states it, JRN-AC7 covers another chat only. The code writes in a thread (`src/homespeaker/gateway/turn.py`, `settle`), apart from the next turn (`src/homespeaker/gateway/service.py`, `_finished`). Findable
- G7 spec update: the listing reads at most the 100 oldest waiting messages. `docs/specs/telegram-bot.spec.md` states it. Covered by TGB-B15 and TGB-AC38
- G8 spec update: the listing says when accounts may be missing. `docs/specs/telegram-bot.spec.md` states it. Covered by TGB-B37 and TGB-AC39
- G9 spec update: the listing takes no message away. `docs/specs/telegram-bot.spec.md` states it. Covered by TGB-B38 and TGB-AC40

## Owner decisions

- U1: The bot's agent has no time limit for a whole answer, only limits on each model call and on the number of tool rounds. What should the stop grace period of the `telegram` service be matched to?
  - Options: a) no new limit: the grace period covers the longest answer the existing limits on model calls and tool rounds allow, and the test works it out from them (minutes, not seconds); b) give the bot's answers a new overall time limit, after which the account gets the apology, and match the grace period to it; c) match it to the gateway's existing 45 seconds and accept that a longer answer is cut off at a stop
  - Default: a
  - If wrong: a stop or update of the stack can wait several minutes for a slow answer, and since the 15 seconds limit silence and not a whole try, a rare answer may still be cut off; changing to a shorter limit later changes the service, its test and possibly the agent

## Route

- Deliver: code
- Route: discovery
