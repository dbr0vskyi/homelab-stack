# No chat content leaves through an address, and the brain's client gives up on a service that hangs

Three independent parts. Part 1 comes first: the brain is not put into use before it. `src/homespeaker/gateway/` stays untouched, and of `src/homespeaker/telegram/` only the sending of messages changes (part 1).

## Part 1: addresses

Since the answering model gives the researcher complete addresses (BRAIN-B33), text from a web page could steer it into writing chat content into an address of a site of the page's owner. Opening that address hands the content over. Web fetch opens an address that stands in a user message, and the task text is the researcher's user message. An instruction (BRAIN-B14) is no protection against this.

Two ideas do not hold. A "plain" address, https with a short path of ordinary words, can carry chat content in those words and in the name of the host. An address in an earlier research report is no better: the researcher wrote the report after it had read both the page and the task.

What was found out, partly by a trial with public pages on `claude-haiku-5-5` and the tool version in use:

- Web fetch has the parameter `url_sources` (Anthropic's documentation of the web fetch tool). With `{"user_input": {"type": "none"}}` the API refuses an address that stands only in the task text (`url_not_in_prior_context`), and still opens one that a search in the same request returned.
- With the default, the API opened an address that the text gives without `https://`. It refused one whose host and path stood apart in the text, and one with a query added to it. So a filter of our own would have to know every form that the API recognizes, which it cannot; the parameter does not depend on that.
- With that parameter for every research task, the Django/PostgreSQL and the ECB question were both answered correctly from official sources, for $0.039 and $0.031, but the researcher first tried the refused addresses and used up its page reads, so no page was read.

**Chosen:**

1. **A chat into which nothing from the web has come** may use addresses of the model, as now: no page can have steered it.
2. **From the first text of the web on**, the researcher's web fetch refuses the addresses of the task text, by `url_sources`. Text of the web is in a chat when what the answering model is sent holds a research report, a result of a background task, an answer that rests on one, or a summary, which may hold any of them. In doubt it is. This is decided anew for each research task, so that the second task of one message counts the report of the first.
3. **An address that the person wrote** stays usable then. Where the task text names a host that stands in an address of one of the person's own messages, its web fetch takes the task's addresses but opens pages of those hosts only (`allowed_domains`). The person's message is what they typed, not what the model repeats of it.
4. Where addresses are refused, they are also taken out of the task text and a fixed sentence says to search first, so that no page read is wasted. This is for the use of the reads and not the protection: a form that is missed is refused by the API.
5. A background task is given with its text whether its chat held text of the web when it was started, and its own reports count from then on. No task is begun again after a restart, so this needs no new column.
6. A spoken question never opens an address of its user message: nobody dictates one, and the text comes from another model.
7. **Link previews.** Telegram opens the first link of a message by itself to show a preview, so an address in an answer would hand its content over without a click. The bot sends every message with link previews turned off.

Starting points, to be verified and not decisions:

- `web_tools` in `brain/assistant.py` makes the tool definitions once for a graph, but the decision falls for each research task. `LimitMiddleware` in `brain/limits.py` already changes the tools of a request and is shared by the agents of a run.
- `langchain_anthropic` must pass `url_sources` and `allowed_domains` on; in the trial `url_sources` got through.
- `allowed_domains` counts subdomains in. Look at the documentation of the server tools for its forms, and for hosts under which anybody can have a site.
- An address can have a user part, a port, capitals, or a name in another script. What is not clearly the person's host is not the person's host.
- The researcher cannot make an address up itself: the API refuses one that stands only in the model's own words.

What stays open, for the decision record on the harness: a hostile page can offer many links, and which of them the researcher opens tells its owner a little, within 3 page reads; a link in an answer that the person opens; text that the person pastes from elsewhere; a search query, which goes to the search provider; what the weather and tram services answer.

## Part 2: a limit of the client's own

`ask` in `brain/client.py` waits for the reply line for as long as the connection is open. The service answers after `wait_seconds` at the latest, but only while it works. When it hangs, with its socket still open, the caller waits for ever: a chat of the bot takes no further message, and a spoken question waits until its turn is over.

**Chosen:**

- With `wait_seconds`, the client gives up `wait_seconds` plus a margin of 15 seconds after it was called, the time to connect and to send included. The margin is a named constant. The client closes the connection and returns the failed reply of a brain that cannot be reached, with the stage `connection` and the kind `TimeoutError`.
- Without `wait_seconds`, and for `homespeaker think`, the client sets no limit, and the spec says why: a message waits for the earlier ones of its conversation, whose number has no bound, so no fixed time covers every good answer. A person at a terminal can stop the command. A program that must not wait for ever gives `wait_seconds`.

Starting points, to be verified and not decisions:

- After its wait the service may still need a moment: without an owner, `_too_late` in `brain/service.py` waits until the run has stopped.
- A slow service that is not dead sees the closed connection, stops the run and adds a journal entry for a caller that has gone (BREC-B4). The voice gateway takes the stage `connection` for an absent brain, asks the text agent and adds an entry of its own (JRN-B2, JRN-B14), and the bot adds one too (JRN-B3). The question then counts twice, which it must not. The client could tell the service that it records the question itself, or the entries could be told apart. A service that is really dead adds nothing, so the caller's entry must stay.
- If the service has answered `pending` just as the client gives up, the work goes on and its result is sent through the outbox. That is accepted: the person gets the answer late.
- The gateway hands over with a wait of at most 12 seconds, kept within the time of its turn (`gateway/hand_over.py`). With the margin, the client's limit can lie behind the end of the turn, which then ends the question as today.
- The health check has a limit of its own, `HEALTH_SECONDS`.

## Part 3: a reply holds the run's tool calls

The check of unanswered questions gives its model the name and the result of each tool call (CASE-B7 in `question-cases.spec.md`). The brain's `Reply` in `brain/messages.py` has no tool calls, so a caller that notes its own question knows nothing of what the brain looked up.

**Chosen:** `Reply` gets `tool_calls`, a tuple of `ToolCall` (`records.py`) that is empty by default. The service fills it for a reply that ends the question. A `pending` reply has none, as the brain notes that question itself (CASE-B33).

Starting points:

- The recorder has the calls (`all_tool_calls`), among them the searches and page reads of the researcher, whose output can be a whole page of 25,000 tokens or a PDF. A reply is one line of at most `LINE_BYTES`, 4 MiB. A longer line loses the whole answer at the client.
- The client and the service of one version run side by side only for the time of an update. Pydantic's dataclasses ignore a field that they do not know, which a test should pin.
- The outputs of tools can hold private text: reminders, chat content, pages. Today they are in the traces (BREC-B6) and in the check's request (CASE-B7). They may not come to anywhere else.

## Not part of this

- Using the new field of part 3 in the gateway or in the bot.
- The comment above `_unreachable` in `gateway/hand_over.py`, which is out of date.

## Acceptance criteria

1. In a chat that holds no text of the web, a research task's web fetch may open the addresses of its text, and the text reaches the researcher unchanged.
2. As soon as the chat holds a research report, a background task's result, an answer that rests on one or a summary, a research task's web fetch is sent with the addresses of user messages refused, whatever form they have in the text. The same holds for a second research task of the same message, after a restart of the service, and for a chat kept from before this change.
3. In such a chat, a task that names a host of an address in one of the person's own messages opens pages of that host only. A host that stands only in an answer, a report or a tool's result does not count, nor does one that merely looks like the person's.
4. Where addresses are refused, none of the usual form is left in the task text, and the text says to search first. The rest of the text is unchanged.
5. A background task that is started from a chat with text of the web refuses the addresses of its research tasks from its first one on; another one does so after its first report.
6. A spoken question's web fetch is sent with the addresses of user messages refused.
7. Every message that the bot sends, answers, late results, reminders and alerts alike, is sent with link previews turned off.
8. With the real models, the Django/PostgreSQL question and the ECB question, asked in a new chat, are answered from official pages that were read, and asked in a chat with an earlier report they are answered correctly from an official source. The operator checks this after the run; no test of the repository does.
9. The decision record on the harness names the protection and what stays open.
10. With `wait_seconds` and a service that accepts the connection and never answers, `ask` returns within `wait_seconds` plus the margin a failed reply with the stage `connection` and the kind `TimeoutError`, the text of a brain that cannot be reached and no text of an error, and the connection is closed. The same holds for a service that does not take the request or sends only a part of a line.
11. A reply that arrives after `wait_seconds` and within the margin is returned as it is.
12. Without `wait_seconds` and for `homespeaker think`, the client waits for as long as the connection is open, and `brain-client.spec.md` says why.
13. A caller that cancels `ask` while it waits still stops the run, as today.
14. A question, spoken or written to the bot, on which the client gave up has one journal entry in the end, both where the service is dead and where it notices the closed connection later. A question whose caller cancelled it or went away is journalled as today.
15. A reply that is not `pending` holds the run's tool calls in the order they began, with name, arguments, output and whether each failed, also where the run failed. A `pending` reply holds none.
16. A client that does not know the field reads the reply of a new service, and a new client reads the reply of a service that does not send it, with no tool calls.
17. Whatever the size of the tools' outputs, the caller gets the answer: outputs are cut or left out before a reply could be longer than the line allows.
18. No log line, journal entry or output of `homespeaker think` holds a tool's arguments or output that it did not hold before, also where a reply cannot be read.
