---
task: safe-addresses
complexity: complex
status: planned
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

### Phase 2: Page reading of a run

Goal: every request of the researcher and of the voice model declares page reading by the rule, and the researcher gets the words that the rule gives.
Weight: heavy (many-tests)

### Phase 3: Background tasks

Goal: a background task keeps what its chat held and what the person wrote when it was started.
Weight: light

### Phase 4: The client gives up

Goal: `ask` with `wait_seconds` returns from a service that hangs, and such a question is journalled once.
Weight: light

## 3. Verification

- `uv run pytest tests/test_brain_web_addresses.py`
- `uv run pytest tests/test_brain_client.py tests/test_brain_service.py`
- `make check`

## 4. Docs to update

- None: discovery has written the specs, the research note and the new decision record for this change, and no other document states what it alters.
