# Read a finished conversation for signs of a good or a bad answer

The owner wants feedback to come from the course of a whole conversation, with a thumb as only the most direct sign (`docs/tasks/telegram-thumbs.task.md`). People correct the assistant, ask again in other words or say that something helped, and the check of today (`docs/specs/case-check.spec.md`) sees only one answer with the exchange before it. This task reads each conversation once after it has ended and keeps, for each answer that got a sign, whether it was good or bad and why. Change the specs first; the reading gets a spec of its own.

## Builds on

- The store of marked answers from the thumbs task, whose records have `verdict`, `reasons` and `signal`. **Start only when that task is merged.**
- `src/homespeaker/unanswered/check.py`: one model call with a time limit, a closed list of results and a queue that delays no answer.
- `src/homespeaker/conversation.py`: the speaker's exchanges, at most 4, held in memory only.
- `evals/case-checks.yaml` and `homespeaker case-eval`: how a check is measured on made-up questions.

## Decided

- **A conversation has ended after a quiet time**: 5 minutes at the speaker (TURN-B30) and 30 minutes in a Telegram chat.
- **A person's sign is needed.** The model judges how the person reacted, not whether the answer was right; the check of today does that. Silence and a new topic are no sign.
- **A thumb wins.** An answer that has a thumb keeps its verdict and reasons, and the reading changes nothing about it.
- **A finding is a hint.** It is never handed on as the owner's rating and changes no prompt. Confirming it with a thumb makes it a marked answer like any other.
- **Nothing is written for the speaker before the reading.** Its conversation stays in the memory of the gateway, in a list apart from the 4 exchanges that the agent is given, and is lost with a restart.
- **`SPEAKER_CASE_DAYS=0` turns the reading off**, because that setting says that no words of a question are kept.
- The model is that of `SPEAKER_LLM_MODEL`; the prompt is a file of its own, listed in `homespeaker/prompts.py`.
- Sending findings to a chat for confirmation, and the way from a confirmed answer to a test case, are later tasks.

The repository is public: every conversation in tests, examples and evaluation cases is made up, without real names, places or account numbers. Tests never touch the network. The owner is learning Python, so keep the code plain. `make check` has to pass at the end.

## Acceptance criteria

1. A conversation at the speaker is read once after 5 minutes without a further turn, and one in a Telegram chat once after 30 minutes without a further message or answer. A message that comes later begins a new conversation.
2. A conversation of a single question is not read. A background task, a reminder and an alert are not part of a conversation.
3. The reading is one model call that gets the exchanges in order, each with whether it was spoken and whether the person interrupted the answer. At most the latest 20 exchanges are given.
4. The result names, for each answer that got a sign, `good` or `bad`, the kind of sign from a closed list (`corrected`, `asked_again`, `interrupted`, `praised`, `complained`, `thanked`), the reasons of the thumbs task for a bad one, and the number of the exchange that holds the sign; and for the conversation one sentence on how it went.
5. A finding is dropped when it names an exchange that does not exist or does not come after the answer it judges, or a kind or reason on no list. `interrupted` is the exception to the order: it names the answer's own exchange, and is dropped where that answer was not interrupted.
6. A finding is kept as a record of the store with `signal` set to `conversation` and with its kind of sign. An answer that a person marked with a thumb, before or after the reading, holds the thumb's verdict and reasons only.
7. A finding is deleted within a day after 30 days, unless a thumb has confirmed it. `homespeaker marked` lists it as unconfirmed, and shows and deletes it like a marked answer.
8. A reading delays no answer and no turn, and a stop of the program does not wait for it. One that fails or exceeds its time limit keeps nothing and logs one warning without words. It is not tried again.
9. The model call of a reading adds one entry to the journal, marked as a reading's, with its tokens and without a word of anybody, so that its cost counts.
10. No word of a conversation or a finding is in a log line above DEBUG, an issue or the daily message. Putting a finding on the trace of its answer is `docs/tasks/background-judges.task.md`.
11. With `SPEAKER_CASE_DAYS=0` nothing is read, no conversation is held for reading, and unconfirmed findings are deleted when the program starts.
12. `homespeaker case-eval` or a command like it measures the reading on at least 40 made-up conversations of the repository. They include polite thanks after a bad answer, a change of topic, a joke, a complaint that is not about the answer, and a question that builds on a good answer. It reports the wrong `bad` verdicts and the missed ones apart, and calls the model only when a person starts it.
13. The setup guide says that a finished conversation is sent to Claude once more as a whole, guests' words included, what is kept of it and for how long, and how to turn it off.
