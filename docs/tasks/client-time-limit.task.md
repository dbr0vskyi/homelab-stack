# The brain's client gives up on a service that hangs, and a reply names its tool calls

Two small, independent parts in `src/homespeaker/brain/`. `src/homespeaker/gateway/` and `src/homespeaker/telegram/` are being changed by others and stay untouched.

## Part 1: a limit of the client's own

`ask` in `brain/client.py` waits for the reply line for as long as the connection is open. The service answers after `wait_seconds` at the latest, but only while it works. When it hangs, with its socket still open, the caller waits for ever: a chat of the bot takes no further message, and a spoken question waits until its turn is over.

**Chosen:**

- With `wait_seconds`, the client gives up `wait_seconds` plus a margin of 15 seconds after it was called, the time to connect and to send included. The margin is a named constant. The client closes the connection and returns the failed reply of a brain that cannot be reached, with the stage `connection` and the kind `TimeoutError`.
- Without `wait_seconds`, and for `homespeaker think`, the client sets no limit, and the spec says why: a message waits for the earlier ones of its conversation, whose number has no bound, so no fixed time covers every good answer. A person at a terminal can stop the command. A program that must not wait for ever gives `wait_seconds`.

Starting points, to be verified and not decisions:

- After its wait the service may still need a moment: without an owner, `_too_late` in `brain/service.py` waits until the run has stopped.
- A slow service that is not dead sees the closed connection, stops the run and adds a journal entry for a caller that has gone (BREC-B4). The voice gateway takes the stage `connection` for an absent brain, asks the text agent and adds an entry of its own (JRN-B2, JRN-B14). The question then counts twice, which it must not. The client could tell the service that it records the question itself, or the entries could be told apart. A service that is really dead adds nothing, so the caller's entry must stay.
- If the service has answered `pending` just as the client gives up, the work goes on and its result is sent through the outbox. That is accepted: the person gets the answer late.
- The gateway hands over with a wait of at most 12 seconds, kept within the time of its turn (`gateway/hand_over.py`). With the margin, the client's limit can lie behind the end of the turn, which then ends the question as today.
- The health check has a limit of its own, `HEALTH_SECONDS`.

## Part 2: a reply holds the run's tool calls

The check of unanswered questions gives its model the name and the result of each tool call (CASE-B15 and its neighbours in `question-cases.spec.md`). The brain's `Reply` in `brain/messages.py` has no tool calls, so a caller that notes its own question knows nothing of what the brain looked up.

**Chosen:** `Reply` gets `tool_calls`, a tuple of `ToolCall` (`records.py`) that is empty by default. The service fills it for a reply that ends the question. A `pending` reply has none, as the brain notes that question itself (CASE-B33).

Starting points:

- The recorder has the calls (`all_tool_calls`), among them the searches and page reads of the researcher, whose output can be a whole page of 25,000 tokens or a PDF. A reply is one line of at most `LINE_BYTES`, 4 MiB. A longer line loses the whole answer at the client.
- The client and the service of one version run side by side only for the time of an update. Pydantic's dataclasses ignore a field that they do not know, which a test should pin.
- The outputs of tools can hold private text: reminders, chat content, pages. Today they are in the traces (BREC-B6) and in the check's request (CASE-B15). They may not come to anywhere else.

## Not part of this

- Using the new field in the gateway or in the bot.
- The comment above `_unreachable` in `gateway/hand_over.py`, which is out of date.

## Acceptance criteria

1. With `wait_seconds` and a service that accepts the connection and never answers, `ask` returns within `wait_seconds` plus the margin a failed reply with the stage `connection` and the kind `TimeoutError`, the text of a brain that cannot be reached and no text of an error, and the connection is closed. The same holds for a service that does not take the request or sends only a part of a line.
2. A reply that arrives after `wait_seconds` and within the margin is returned as it is.
3. Without `wait_seconds` and for `homespeaker think`, the client waits for as long as the connection is open, and `brain-client.spec.md` says why.
4. A caller that cancels `ask` while it waits still stops the run, as today.
5. A spoken question on which the client gave up has one journal entry in the end, both where the service is dead and where it notices the closed connection later. A question whose caller cancelled it or went away is journalled as today.
6. A reply that is not `pending` holds the run's tool calls in the order they began, with name, arguments, output and whether each failed, also where the run failed. A `pending` reply holds none.
7. A client that does not know the field reads the reply of a new service, and a new client reads the reply of a service that does not send it, with no tool calls.
8. Whatever the size of the tools' outputs, the caller gets the answer: outputs are cut or left out before a reply could be longer than the line allows.
9. No log line, journal entry or output of `homespeaker think` holds a tool's arguments or output that it did not hold before, also where a reply cannot be read.
