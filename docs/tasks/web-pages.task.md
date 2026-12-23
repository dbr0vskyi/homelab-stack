# Web pages are really read, and two faults at a full disk and at a stop

Three independent parts, all in the smart agent (`src/homespeaker/brain/`).

## Part 1: page reading

The researcher often gives its report without having read a page. Two causes were found in kept runs and in Anthropic's documentation of the web fetch tool:

- **Refused addresses.** The API opens only an address that has appeared before in a user message, in a result of our own tools, or in a search or page result. The model calls the tool with an address from memory, before any search has returned it, and gets `url_not_in_prior_context`. Haiku 5.5 and Sonnet 5.6 both do it, also with the present instructions. The task text that the answering model writes is a user message for the researcher, but it named addresses without `https://` (`postgresql.org/docs/18/release-18.html`), and the full address was then refused.
- **Menus.** `max_content_tokens` cuts a page from its end, and the menu stands first. On two pages of the European Central Bank the figures stand about 16,000 tokens down, so with today's 5,000 only the menu was read.

What a comparison showed (Haiku 5.5 as the researcher; one run each, so it shows what works and is no measure of how often). Both questions went through the whole agent, except in the first row, which are the runs before this task with the same questions:

| Way | Django 6.0 and PostgreSQL 18 | ECB deposit rate |
|---|---|---|
| Today | $0.052, no page read | $0.069, 2 pages read, only their menus |
| Complete addresses, 20,000 tokens a page | $0.071, both official pages read | $0.063, official page read |
| Complete addresses, 25,000 tokens a page | $0.016, both official pages read | $0.076, official page read |
| Complete addresses, reads filtered by code the model writes | $0.023, both official pages read | $0.032, no page read: 3 malformed calls |

In the third row both ways of calling the tool were allowed, and the model used direct calls only. With 20,000 tokens a page the ECB press release was still cut before its figures. Given the addresses, the researcher alone needed no search for the first question.

**Chosen:** the answering model gives the researcher complete addresses, and a page is read up to 25,000 tokens, with `allowed_callers` `["direct"]` as now. Filtering by code is cheaper, but it failed on one of the two questions, its page reads of earlier requests do not count against `max_uses`, and it adds a container to keep between requests. Fetching pages ourselves is not needed, and would need protection against requests into the home network.

Starting points, to be verified and not decisions:

- The sentence that was tried in `instructions.md`, after the line on the researcher: "When you know the address of an official page that should hold the answer, give it to the researcher in full, beginning with https://. It can open an address that your task gives, and searches when the page is not there." `background_instructions.md` has the same line on the researcher.
- With 25,000 tokens a page, 3 pages and 4 searches, a research request can send more than 100,000 input tokens. On Haiku 5.5 it is then counted at the prices for a long prompt (BLIM-B37, BLIM-B38). By the brain's own formula, with 20,000 tokens a page the most a first research request can cost rises from 0.18 to 0.20 dollars on Haiku 5.5 and from 0.35 to 0.46 on Sonnet 5.6, and its closing request from 0.05 to 0.08 and from 0.21 to 0.32; 25,000 adds a little more. Fewer research tasks of a message may then fit, above all with Sonnet as the researcher. The bounds of 1.06 dollars stay.
- A later request of a research task that would send more than 50,000 input tokens is a closing request (BLIM-B14). After two long pages that is what happens; in every trial the researcher had finished within one request.
- BLIM-B18, BLIM-AC12 and the decision record on the harness state 5,000 tokens.

## Part 2: a background task whose store fails

`TaskStore` (`brain/tasks.py`) raises when the disk is full. `_carry_task` in `brain/service.py` then ends with a warning in the log. The task's row stays `waiting` or `running`, so it counts among the open tasks, its chat hears nothing, and only a restart settles it. A failure of the journal or of the store later on, in `_settle`, leaves an ended task unsent in the same way.

Starting points: the outbox is files in the same data folder, so it cannot be written either while the disk is full, and BASK-B16 today drops what it cannot keep. The service can hold the end of such a task in its own memory and try again at an interval, as it does for reminders. A restart meanwhile is covered by BTASK-B19 to BTASK-B21.

## Part 3: a stop while a caller waits for a spoken question

When the service is stopped and cuts short a voice question whose caller still waits, the brain adds a journal entry (BREC-B4) and closes the connection without a reply. The voice gateway takes that for an absent brain and adds an entry of its own (JRN-B2, JRN-B14), so one question counts twice.

Starting point: the gateway cannot tell a stop from a crash, where the brain adds nothing. If the brain instead gives the caller that still waits a failed reply with the model calls, the caller journals it once, with its cost, and the brain adds nothing. The service already lets waiting callers get their replies before it ends. A caller that was told `pending` or that is gone stays the brain's to record.

## Out of scope

The page limits of a spoken question, the numbers of searches, page reads and requests, the models, fetching pages with our own code, and any change in `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/` or `telegram/`. If part 3 cannot be solved without `gateway/`, say so and do not change it there.

In a test, an overlap or an order that is asserted is forced, never left to timing. A criterion's mark stands in the comment line directly above `def test_`. Tests never touch the network. The repository is public, so tests and examples hold no real name, account number, place of the home or message.

## Acceptance criteria

1. The instructions of a chat message's model and of a background task's model say to give the researcher the complete address, beginning with `https://`, of an official page that should hold the answer, where the model knows it. The text that the model writes for a research task reaches the researcher's request as a user message, unchanged.
2. The researcher's page reading is limited to 25,000 tokens a page, and is still called directly. That of a spoken question stays at 2,500.
3. With every request billed at the most it can cost, a text message and a background task each stay at most at 1.06 dollars and are still answered, with the researcher on either model that has a held price. With Haiku 5.5 as the researcher, a message's first research request is sent as an ordinary request, not as a closing one.
4. With the real models, the answers to the Django/PostgreSQL question and to the ECB question each rest on an official page that was read and that holds the fact. The operator checks this after the run; no test of the repository does.
5. When the store fails at the beginning, during or at the end of a background task's run, the place of the task is free for another task as soon as its run has ended, without a restart: it counts neither among the running nor among the waiting tasks.
6. The chat of such a task gets one message about it as soon as the disk takes files again, while the service still runs: the answer if the run had one, else that the task could not be done. No failure of the store or the journal leaves the end of a task unsent until a restart.
7. The journal holds one entry of such a task once it can be written, with those of its model calls that are known.
8. When a stop of the service cuts short a spoken question whose caller still waits, the journal ends up with one entry of the question, with the brain's model calls in it. The same holds for a text message whose caller waits.
9. A crash, a cancelled question, a pending one and one whose caller has gone are journalled as they are today.
