---
task: safe-addresses
complexity: complex
status: completed
specs: [docs/specs/brain-web-addresses.spec.md, docs/specs/brain.spec.md, docs/specs/brain-tasks.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain-records.spec.md, docs/specs/question-journal.spec.md]
---

# Plan: keep chat content out of addresses, and give up on a brain that hangs

## 0. Hand-off

- Triage note: `docs/tasks/safe-addresses.triage.md`. Discovery hand-off: `docs/tasks/safe-addresses.handoff.md`
- Specs read: the six of the front matter, and the decision record `docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md`
- Why this design: the API is the protection (`url_sources`, `allowed_domains`), so the code only decides which of the two a request carries. The rule for what counts is one pure function in a module of its own, and the declaration is changed in one place, where every model request already passes (`LimitMiddleware`). The client's give-up is one byte, so `Request`, `messages.py`, `BrainService._reply`, the gateway and the bot stay untouched.
- Files opened beyond the reading list: `brain/tasks.py`, `brain/messages.py`, `tests/fake_claude_brain.py` (what starts a task, what a test can fake); `tempergraph.commands.json`, `Makefile`, `pyproject.toml` (commands; mypy checks `tests` too); greps of `tests/test_brain_{limits,records,memory,tasks}.py` (what pins task words and signatures); `tests/test_gateway_compose.py`, TGB-B40 and `docker-compose.yml` (grace period)
- Part 1 (phases 1 to 3) is built before Part 2 (phase 4)

### Design: the rule (`src/homespeaker/brain/web_addresses.py`, new; imports nothing of the brain, as `limits.py` imports it)

- Holds `UNFINISHED` (moved from `assistant.py`), `TASK_FAILED` and `NOT_FINISHED` (moved from `service.py`, which keeps both names as `TASK_FAILED = web_addresses.TASK_FAILED` and likewise, since `test_brain_tasks.py` imports one), and `OWN_TOOLS`: `current_date_and_time`, `tram_departures`, `weather`, `set_reminder`, `list_reminders`, `cancel_reminder`, `start_background_task`, `list_background_tasks`, `cancel_background_task`
- A message of the person's: a `HumanMessage` without `lc_source` whose `.text` begins with the time mark that `Assistant._asked` writes (`\[\w+, \d{2} \w+ \d{4}, \d{2}:\d{2}\] `). It holds for a memory kept before this change; nothing new is stored
- `holds_web_text(sent, *, task_text=None) -> bool` is true when any message is none of: a message of the person's; a `HumanMessage` equal to `task_text`; a `ToolMessage` whose call (found by `tool_call_id` among the `tool_calls` of the `AIMessage`s) is in `OWN_TOOLS`; an `AIMessage` that is neither a remembered task result (id begins `task-` and what follows the first empty line is not exactly `TASK_FAILED` or `NOT_FINISHED`) nor a note that begins with `UNFINISHED` and goes on (it names changes). So a summary, an earlier exchange that a text message brings, any result of `task` (a refused one too) and every unknown kind count
- `persons_hosts(messages) -> frozenset[str]`: the hosts of the addresses in the person's messages. A host counts when the authority holds only ASCII letters, digits, hyphens and dots (checked before lower-casing, so no look-alike turns into ASCII), has no empty label (a final dot gives none) and its last label begins with a letter (no IP address in any notation). A user part, a port or any other sign gives none
- An address: `http://` or `https://` followed by the start of a host, or `www.` followed by a name and not preceded by a letter, digit, dot or hyphen (any case); or `name.letters/` with whatever non-blank follows. It ends at blank space, `<`, `>`, `"` or a backtick; trailing `.,;:!?'”’»` and unbalanced closing brackets are not part of it
- `research_task(words, *, web_text, hosts) -> tuple[str, Reading]`, a `Reading` being the keys to add to the `web_fetch` declaration. Without text of the web: the words and `OPEN = {}`. With it: the hosts that the words name as a whole name (not preceded by a letter, digit, dot or hyphen, not followed by a letter, digit, hyphen or by a dot and a letter or digit; any case). Every address whose host (user part and port dropped) is not in `hosts` is cut out, nothing else changed. With a named host: `{"allowed_domains": sorted(named)}`. With none: `REFUSED = {"url_sources": {"user_input": {"type": "none"}}}` and `f"{words}\n\n{SEARCH_FIRST}"`
- `SEARCH_FIRST = "Search first, and read a page only at an address that your search returns."` (U9)
- `with_reading(tools, reading)`: the request's tools, with `reading` added to a dictionary named `web_fetch`
- `WebText`, a dataclass: `task_text: str | None = None`, `held: bool = False`, `hosts: frozenset[str]`, `web: bool = True` (closed until a request is read). `read(sent, kept)` sets `web = held or holds_web_text(sent, task_text=task_text)` and, for a chat (`task_text is None`), `hosts = persons_hosts(kept)`. `research_task(words)` applies the function above. `for_task(text)` returns `WebText(task_text=text, held=self.web, hosts=self.hosts)`

### Design: the run

- `limits.py`: `RunLimits` takes `web: WebText | None = None`. In `LimitMiddleware._send`, role `text` (background too) calls `limits.web.read(request.messages, request.state["messages"])`: `sent` is what the model gets, a summary included; `kept` is the stored state, which keeps summarized messages. In `awrap_tool_call` for `task`, the description is judged with what was read at the request that wrote the call (two calls of one reply alike), the call is passed on with `request.override(tool_call=...)` and the new words, and `_ResearchTask` keeps the reading (default `REFUSED`). `_send` overrides `tools` with `with_reading(request.tools, task.reading if task else REFUSED)`: this one line gives research tasks their reading in every request (continuation and closing too), refuses for voice and leaves a text request, which has no `web_fetch`, as it was. `web_tools` stays
- `assistant.py`: `run` makes one `WebText` per text run, passes it to `_limits` and to `tasks.tools(web)`; `run_task(text, recorder, *, deadline, web)` requires it
- `tasks.py`: `ChatTasks.tools(web)`; `start_background_task` passes `web.for_task(task)` as a fifth argument of `begin`. `service.py`: `_begin_task` keeps it in a new `_Run.web`, `_work` passes it to `run_task`. In memory only
- `instructions.md`, `background_instructions.md`: "It can open an address that your task gives, and searches when the page is not there." becomes "It opens that address where it can, and searches where it cannot or the page is not there." `test_brain_agent.py` pins the line

### Design: the client's limit (U10)

- `client.py`: `MARGIN_SECONDS = 15.0` (read at call time) and `GIVEN_UP = b"\0"`. `_send` runs connect, write, drain and read inside `asyncio.timeout(None if wait_seconds is None else wait_seconds + MARGIN_SECONDS)`. `TimeoutError` is an `OSError`, so the existing handler makes the reply. In the inner `finally`, when the timeout `expired()`: if the write buffer is not empty, the service never had the whole request, so `writer.transport.abort()`; else write `GIVEN_UP` and `close()`, neither awaited. A caller's cancel sends no byte
- `server.py`: a line that does not end in a newline is no request. When the watching read has ended with `GIVEN_UP`, the work is cancelled with `work.cancel(CLIENT_GAVE_UP)`, else with no message. The byte may already wait there when a late service first reads
- `service.py`: `handle` sets `run.left_to_caller = server.CLIENT_GAVE_UP in error.args` before `give_up()`; `_finish` journals `pending or run.terminal or (run.lost and not run.left_to_caller)`. A reply already `pending` keeps the brain's entry (U7, accepted); the abandoned run's model calls are in no entry (U8)
- `docker-compose.yml`: a wait on a hung brain now ends at 75 s, so the bot's `stop_grace_period` becomes `360s` (four waits of 75 s and 60 s to send and journal) and its comment says so. TGB-B40 and its test hold unchanged

### For the rows

- New tests go into `tests/test_brain_web_addresses.py` (BADDR and BTASK criteria; unit tests of the rule in phase 1, runs against `FakeClaude` in phases 2 and 3), `tests/test_brain_client.py` (BASK) and `tests/test_brain_service.py` (BREC-AC26, AC 12, AC 13)
- Guards, which pass at the base commit: AC 1 (open, words unchanged), AC 10, AC 11, AC 12
- AC 7 is the operator's check with real models and no test proves the answers. Its proof row names a test of what the repository can see: in a new chat the research request's page reading is open to the official address that the task gives; after a report it is refused and the words say to search first
- AC 8 is met by the record that discovery wrote. Its test reads that record and finds `url_sources`, `allowed_domains` and, under Risks, the link that the person opens
- BADDR-AC6 is proven by what a voice request's `web_fetch` declares
- AC 9's "does not take the request" needs a request of a few MB to a server that never reads. AC 13 must not depend on luck: with `moving_clock`, a long `wait_seconds` and a patched negative `MARGIN_SECONDS`, the client's limit passes after the model request is under way and before the service's wait does. A second case has request, byte and end of connection all waiting when the service first reads

### Lines left to the plan

- Search-first wording and place: R4. Give-up and close: R9, R13. Instructions line: R4
- Punctuation, final dot, user part or port: R3, R4. In a task, an address with a user part or port on a host of the person's stays: its host is the person's (BADDR-B5), and `allowed_domains` holds either way
- Forms that `allowed_domains` may refuse with 400: only hosts that the task names are sent and never an empty list. A one-label or unknown-ending host is a host by the spec; a request the API refuses fails like any research request, which opens nothing. No requirement
- Summaries, task texts, results and notices reaching a model as user messages: R3 (no time mark). Earlier exchanges of a text message and kept memory: R2. Same tools in all requests: R5
- Two cases of one question in the U7 race: no requirement, part of the race the owner accepted. Grace period: R13. Spoken turn ending first: A3, the gateway is untouched (R12). Margin constant: R9. Operator's check: R7. One function and one place: the design above

### For the pull request to tell the owner

- AC 7 is not checked by the run
- The replaced harness record carries no mark of it, and its "Not limited" line is no longer true; an accepted record is not edited
- The new record says that link previews are prevented in the bot by a change of its own. Discovery's review found no such change in this worktree

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | Before any text of the web, a research task's page reading is declared as today and the researcher gets the words unchanged, also both tasks of one reply | BADDR-B1, BADDR-AC1, BRAIN-B10, BRAIN-AC26 |
| R2 | AC 2 | Once the answering model was sent anything BADDR-B1 does not list, a research task's page reading refuses the addresses of user messages, also for a second task of the message, after a restart and with a kept memory | BADDR-B2, BADDR-AC2 |
| R3 | AC 3 | After that, a task that names a host of an address in the person's own messages opens pages of that host only; a name from elsewhere, a longer or shorter one and a host that is not plain do not | BADDR-B3, BADDR-B4, BADDR-AC3 |
| R4 | AC 4 | Where user messages are refused or kept to hosts, other addresses are cut from the words; with no host of the person's the search-first sentence is added; the answering models' instructions stay true | BADDR-B5, BADDR-B6, BADDR-AC4, BRAIN-B10, BRAIN-B33 |
| R5 | AC 2, AC 3 | Every request of a research task, continuations and the closing one included, declares page reading as its first does | BADDR-B7, BADDR-AC5 |
| R6 | AC 5 | A background task takes over whether its chat held text of the web and the person's hosts at the call that started it, and counts its own reports | BTASK-B28, BTASK-B29, BTASK-AC19, BTASK-AC20 |
| R7 | AC 7 | A new chat's research may open the official address it is given, and a chat with a report has it search first; the answers of the real models are the operator's check | BADDR-B1, BADDR-B2, BADDR-B6, BRAIN-B33 |
| R8 | AC 6 | A voice question's page reading refuses the addresses of user messages | BADDR-B8, BADDR-AC6 |
| R9 | AC 9 | With `wait_seconds`, the client gives up 15 seconds after the wait, closes the connection and returns the reply of an unreachable brain with `TimeoutError` | BASK-B19, BASK-AC16 |
| R10 | AC 10 | A reply within the margin is returned as it is | BASK-B19, BASK-AC17 |
| R11 | AC 11 | Without `wait_seconds` and for `think` the client sets no limit; the spec says why | BASK-B20, BASK-AC18 |
| R12 | AC 12 | A caller that cancels `ask` still stops the run | BASK-B6, BASK-AC5 |
| R13 | AC 13 | A question the client gave up on has the caller's one journal entry; a cancelled or lost one is journalled as today | BREC-B4, BREC-B33, BREC-AC3, BREC-AC26, JRN-B14, JRN-B18, JRN-AC15 |
| R14 | AC 8 | The decision record on the harness names the protection and what stays open | BADDR-B2, BADDR-B3 |

## 2. Phases

### Phase 1: The rule

Goal: one module says from messages whether they hold text of the web and which hosts are the person's, and from that what a research task's words and page reading become.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_brain_web_addresses.py` | BADDR-AC1 | New file, unit tests on lists of messages: `holds_web_text` is false for an empty chat and for one of the person's messages (with the time mark), a task text equal to `task_text`, results of every tool of `OWN_TOOLS`, a sent reminder, `TASK_FAILED` and `NOT_FINISHED` notices remembered under a `task-` id, the bare unfinished note and plain answers, also one that holds a task call not yet answered; `research_task` with `web_text=False` returns the words unchanged and `OPEN` | ✓ 2026-12-23 |
| 1.2 | test | R2 | `tests/test_brain_web_addresses.py` | BADDR-AC2 | Unit tests: `holds_web_text` is true for each of a result of `task` (a refused one too), a result whose call is unknown, a remembered background result (also one whose answer quotes a notice further down), a summary (`lc_source`), a `HumanMessage` without the time mark (an earlier exchange), an unfinished note that names a reminder or a task, a system message, and for a chat of an earlier exchange followed by the person's messages | ✓ 2026-12-23 |
| 1.3 | test | R3 | `tests/test_brain_web_addresses.py` | BADDR-AC3 | Unit tests: `persons_hosts` reads each address form of the person's messages in lower case, `www.` kept, and takes nothing from answers, reports, tool results, task texts or summaries, nor from an address with a user part, a port, an IP address in any notation, a sign outside ASCII letters, digits, hyphens and dots or a final dot; `research_task` gives `allowed_domains`, sorted, for hosts that the words name whole (also in an address and in capitals) and `REFUSED` for a longer or shorter name | ✓ 2026-12-23 |
| 1.4 | test | R4 | `tests/test_brain_web_addresses.py` | BADDR-AC4 | Unit tests: `research_task` with `web_text=True` cuts out `https://`, `http://`, `www.` and `name.ending/path` addresses in any case, leaves trailing punctuation, brackets and the rest of the words as written, keeps `and/or`, `24/7` and `km/h`, appends the empty line and `SEARCH_FIRST` where no host of the person's is named, and where one is named keeps that host's addresses, cuts the others and appends nothing | ✓ 2026-12-23 |
| 1.5 | code | R1, R2 | `src/homespeaker/brain/web_addresses.py` | | New module that imports nothing of the brain, with a docstring that says what it decides: `UNFINISHED`, `TASK_FAILED`, `NOT_FINISHED` (the exact strings that `assistant.py` and `service.py` hold), `OWN_TOOLS`, the time mark pattern of a person's message and `holds_web_text(sent, *, task_text=None)` as the design states: everything that the rule does not know counts | ✓ 2026-12-23 |
| 1.6 | code | R3, R4, R5, R6 | `src/homespeaker/brain/web_addresses.py` | | Add the address pattern and the host check, `persons_hosts`, `SEARCH_FIRST`, `Reading`, `OPEN`, `REFUSED`, `research_task`, `with_reading(tools, reading)` (copies, never changes the declaration passed in) and the `WebText` dataclass with `read`, `research_task` and `for_task`, closed until a request is read, all as the design states | ✓ 2026-12-23 |
| 1.7 | code | R2 | `src/homespeaker/brain/assistant.py` | | Remove the `UNFINISHED` constant and its comment and import it from `web_addresses`, so the note that is written and the note that is recognised are one string; no test imports it from `assistant.py` | ✓ 2026-12-23 |
| 1.8 | code | R2 | `src/homespeaker/brain/service.py` | | Define `NOT_FINISHED = web_addresses.NOT_FINISHED` and `TASK_FAILED = web_addresses.TASK_FAILED` in place of the two literals; `tests/test_brain_tasks.py` imports `NOT_FINISHED` from the service and keeps working | ✓ 2026-12-23 |

### Phase 2: Page reading of a run

Goal: every request of the researcher and of the voice model declares page reading by the rule, and the researcher gets the words that the rule gives.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R1 | `tests/test_brain_web_addresses.py` | BADDR-AC1 | Runs against `FakeClaude` (comment `BADDR-AC1, AC 1`): in a new chat, in one with answers, a result of an own tool, a sent reminder and a bare unfinished note, and for two tasks of one reply, the researcher's `web_fetch` has neither `url_sources` nor `allowed_domains` and its first message is exactly the model's words | ✓ 2026-12-23 | research in a chat without text of the web is sent as before |
| 2.2 | test | R2 | `tests/test_brain_web_addresses.py` | BADDR-AC2 | Runs (`BADDR-AC2, AC 2`): `url_sources` is `{"user_input": {"type": "none"}}` for a message after a report (also after the memory is opened anew), a second task of the same message, a chat with a remembered background result, one that was summarized, and a memory whose report was written by a run without anything newly stored | ✓ 2026-12-23 | |
| 2.3 | test | R3 | `tests/test_brain_web_addresses.py` | BADDR-AC3 | Runs (`BADDR-AC3, AC 3`): after a report, a task that names a host of an address the person wrote, also in a message that a summary stands for, sends `allowed_domains` with that host and no `url_sources`; a host found only in an answer or a report, a longer or shorter name and one the person wrote with a port send the refusal | ✓ 2026-12-23 | |
| 2.4 | test | R4 | `tests/test_brain_web_addresses.py` | BADDR-AC4 | Runs (`BADDR-AC4, AC 4`): after a report the researcher's first message holds the task's words without their addresses and ends with `SEARCH_FIRST`; with a named host of the person's only other hosts' addresses are gone and no sentence is added; the answering model's memory keeps its own task call as it wrote it, and the next request of the chat is accepted | ✓ 2026-12-23 | |
| 2.5 | test | R5 | `tests/test_brain_web_addresses.py` | BADDR-AC5 | Runs (`BADDR-AC5`): the continuation of a paused research reply and a closing request of a research task declare `web_fetch` with the same `url_sources` or `allowed_domains` as the task's first request, for a refused task and for one kept to a host | ✓ 2026-12-23 | |
| 2.6 | test | R8 | `tests/test_brain_web_addresses.py` | BADDR-AC6 | Runs (`BADDR-AC6, AC 6`): every request of a voice question, one with an earlier exchange that holds an address and a continuation included, declares `web_fetch` with the addresses of user messages refused and its other keys as before | ✓ 2026-12-23 | |
| 2.7 | test | R7 | `tests/test_brain_web_addresses.py` | AC 7 | Runs (`AC 7`): for a task that gives an official address, in a new chat the page reading is open and the words are unchanged; in a chat with an earlier report it is refused and the words say to search first. A comment says that the answers of the real models are the operator's check | ✓ 2026-12-23 | |
| 2.8 | test | R14 | `tests/test_brain_web_addresses.py` | AC 8 | Read `docs/adr/brain-harness-narrowed-and-page-reading-restricted.adr.md` under `REPO_ROOT` (`AC 8`): it names `url_sources` and `allowed_domains`, and its `## Risks` section names a link in an answer that the person opens | ✓ 2026-12-23 | |
| 2.9 | test | R4 | `tests/test_brain_agent.py` | BRAIN-AC25 | In `test_both_answering_models_are_told_to_give_the_complete_address_of_a_page` the pinned line ends "It opens that address where it can, and searches where it cannot or the page is not there." | ✓ 2026-12-23 | |
| 2.10 | code | R1, R2, R3, R5, R8 | `src/homespeaker/brain/limits.py` | | `RunLimits` takes `web: WebText \| None = None` and keeps a `WebText()` where none is given; in `LimitMiddleware._send` the role `text` calls `limits.web.read(request.messages, request.state["messages"])`, `_ResearchTask` gets `reading` (default `REFUSED`, as a copy per task by `default_factory`), and the request is sent with `tools=with_reading(request.tools, task.reading if task else REFUSED)`, continuations and closing requests included | ✓ 2026-12-23 | |
| 2.11 | code | R1, R3, R4 | `src/homespeaker/brain/limits.py` | | In `awrap_tool_call` for `task`, ask `limits.web.research_task` for the words and the reading of the call's `description`, pass the call on with `request.override(tool_call=...)` holding the new words, and set the reading on the task's `_ResearchTask`; nothing is read anew between the calls of one reply, so both are judged alike | ✓ 2026-12-23 | |
| 2.12 | code | R1, R2, R3 | `src/homespeaker/brain/assistant.py` | | `run` makes one `WebText()` for a text message and passes it through `_limits` to `RunLimits` (`_limits` takes it as an optional argument); `web_tools` stays as it is | ✓ 2026-12-23 | |
| 2.13 | code | R4, R7 | `src/homespeaker/brain/instructions.md` | | Replace "It can open an address that your task gives, and searches when the page is not there." with "It opens that address where it can, and searches where it cannot or the page is not there." | ✓ 2026-12-23 | |
| 2.14 | code | R4, R7 | `src/homespeaker/brain/background_instructions.md` | | The same replacement of that sentence | ✓ 2026-12-23 | |

### Phase 3: Background tasks

Goal: a background task keeps what its chat held and what the person wrote when it was started.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R6 | `tests/test_brain_web_addresses.py` | BTASK-AC19 | Runs through `BrainService` (`BTASK-AC19, AC 5`): a task started from a chat with a report, or by a message whose own research has reported, refuses the addresses of user messages from its first research task; one started from a chat without text of the web is open for its first research task, words unchanged, and refuses them for one handed over after that report | ✓ 2026-12-23 |
| 3.2 | test | R6 | `tests/test_brain_web_addresses.py` | BTASK-AC20 | Runs (`BTASK-AC20`): after text of the web a task's research keeps `allowed_domains` for a host whose address the person wrote in the chat before the start, and refuses for one written only after the start (the task is held at its first request while the further message is answered) and for one that only the task text names | ✓ 2026-12-23 |
| 3.3 | code | R6 | `src/homespeaker/brain/tasks.py` | | `ChatTasks.tools(web: WebText)`; `begin` is `Callable[[int, str, str, str, WebText], None]` and `start_background_task` passes `web.for_task(task)` as its fifth argument; no test builds `ChatTasks` or calls `tools`, so none changes | ✓ 2026-12-23 |
| 3.4 | code | R6 | `src/homespeaker/brain/service.py` | | `_Run` gets `web: WebText` (`field(default_factory=WebText, repr=False)`, so closed where nothing was read), `_begin_task` takes the `WebText` and keeps it there, and `_work` passes `run.web` to `run_task`; held in memory only, and no test calls `_begin_task` or `run_task` | ✓ 2026-12-23 |
| 3.5 | code | R6 | `src/homespeaker/brain/assistant.py` | | `run` passes its `WebText` to `tasks.tools(web)`; `run_task(text, recorder, *, deadline, web)` requires it and gives it to `_limits` | ✓ 2026-12-23 |

### Phase 4: The client gives up

Goal: `ask` with `wait_seconds` returns from a service that hangs, and such a question is journalled once.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R9 | `tests/test_brain_client.py` | BASK-AC16 | (`BASK-AC16, AC 9`) With `wait_seconds` and a short patched `client.MARGIN_SECONDS`, against a server that reads and never answers, one that never reads (a request of a few MB) and one that sends part of a line: the reply is that of an absent service with stage `connection` and kind `TimeoutError`, and the server sees the connection closed; pin the margin's value of 15 seconds; each wait in the test has a generous outer timeout and no assert depends on how fast the machine is | ✓ 2026-12-23 | |
| 4.2 | test | R10 | `tests/test_brain_client.py` | BASK-AC17 | (`BASK-AC17, AC 10`) With `moving_clock`, a reply that the handler gives after `wait_seconds` has passed and before the margin has is returned as it is | ✓ 2026-12-23 | a reply within the margin reaches the caller unchanged |
| 4.3 | test | R11 | `tests/test_brain_client.py` | BASK-AC18 | (`BASK-AC18, AC 11`) Without `wait_seconds`, and for `homespeaker think`'s `ask_from_terminal`, with the clock moved forward by hours the client still waits and then returns the reply | ✓ 2026-12-23 | a call without a wait has no limit of the client |
| 4.4 | test | R12 | `tests/test_brain_service.py` | BASK-AC5 | (`BASK-AC5, AC 12`) A caller that cancels `ask` with `wait_seconds` over the socket, before `pending`, stops the run: no further model request, and the brain journals it once | ✓ 2026-12-23 | a caller's cancel still stops the run |
| 4.5 | test | R13 | `tests/test_brain_service.py` | BREC-AC26 | (`BREC-AC26, AC 13`) A spoken and a chat question with a long `wait_seconds`, `moving_clock` and a patched negative `client.MARGIN_SECONDS`, the clock moved only once the model request is under way: the run stops and the brain adds no entry, so the reply's `TimeoutError` leaves the caller's entry alone; a line, the client's byte and the end of the connection all waiting when the service first reads give no entry either; a line without a newline is no request; a run already `pending` when the byte comes keeps the brain's entry; a cancelled caller and a closed connection with no byte are journalled as before | ✓ 2026-12-23 | |
| 4.6 | code | R9, R10, R11, R12 | `src/homespeaker/brain/client.py` | | Add `MARGIN_SECONDS = 15.0` (read at call time) and `GIVEN_UP = b"\0"`; `_send` connects, writes, drains and reads inside `asyncio.timeout(None if wait_seconds is None else wait_seconds + MARGIN_SECONDS)`, taking the wait from the request; in the inner `finally`, when the timeout `expired()`, abort the transport if the write buffer is not empty, else write `GIVEN_UP` and close, neither awaited; a caller's cancel sends no byte; the docstring of `ask` says so | ✓ 2026-12-23 | |
| 4.7 | code | R13 | `src/homespeaker/brain/server.py` | | A line that does not end in a newline is no request; add `CLIENT_GAVE_UP`, and when the watching read ended with `client.GIVEN_UP`, also one that was waiting from the start, cancel the work with `work.cancel(CLIENT_GAVE_UP)`, else with no message; correct the comment that says a client sends nothing after its request | ✓ 2026-12-23 | |
| 4.8 | code | R13 | `src/homespeaker/brain/service.py` | | `_Run` gets `left_to_caller: bool = False`; `handle` sets it to `server.CLIENT_GAVE_UP in error.args` before `give_up()`, and `_finish` journals `pending or run.terminal or (run.lost and not run.left_to_caller)` | ✓ 2026-12-23 | |
| 4.9 | chore | R9, R13 | `docker-compose.yml` | | The `telegram` service's `stop_grace_period` becomes `360s`, and its comment says that the bot waits for the smart agent at most 75 seconds, four such waits in one chat are 300 seconds, and 60 seconds are left to send and journal | ✓ 2026-12-23 | |

## 3. Verification

- `uv run pytest tests/test_brain_web_addresses.py`
- `uv run pytest tests/test_brain_client.py tests/test_brain_service.py`
- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_brain_web_addresses.py` | `uv run pytest tests/test_brain_web_addresses.py` |
| AC 2 | `tests/test_brain_web_addresses.py` | `uv run pytest tests/test_brain_web_addresses.py` |
| AC 3 | `tests/test_brain_web_addresses.py` | `uv run pytest tests/test_brain_web_addresses.py` |
| AC 4 | `tests/test_brain_web_addresses.py` | `uv run pytest tests/test_brain_web_addresses.py` |
| AC 5 | `tests/test_brain_web_addresses.py` | `uv run pytest tests/test_brain_web_addresses.py` |
| AC 6 | `tests/test_brain_web_addresses.py` | `uv run pytest tests/test_brain_web_addresses.py` |
| AC 7 | `tests/test_brain_web_addresses.py` | `uv run pytest tests/test_brain_web_addresses.py` |
| AC 8 | `tests/test_brain_web_addresses.py` | `uv run pytest tests/test_brain_web_addresses.py` |
| AC 9 | `tests/test_brain_client.py` | `uv run pytest tests/test_brain_client.py tests/test_brain_service.py` |
| AC 10 | `tests/test_brain_client.py` | `uv run pytest tests/test_brain_client.py tests/test_brain_service.py` |
| AC 11 | `tests/test_brain_client.py` | `uv run pytest tests/test_brain_client.py tests/test_brain_service.py` |
| AC 12 | `tests/test_brain_service.py` | `uv run pytest tests/test_brain_client.py tests/test_brain_service.py` |
| AC 13 | `tests/test_brain_service.py` | `uv run pytest tests/test_brain_client.py tests/test_brain_service.py` |

## 4. Docs to update

- None: discovery has written the specs, the research note and the new decision record for this change, and no other document states what it alters.
