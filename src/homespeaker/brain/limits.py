"""What one message may use and spend (docs/specs/brain-limits.spec.md).

The library's own call limits count steps of the agent, not requests: they miss
continuations of a paused reply and summaries. So a middleware of our own sees
every request just before it is sent and decides one of three things: send it,
send it as a closing request (no tool may be called, answer from what you have),
or stop the run.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Literal

from langchain.agents.middleware import (
    AgentMiddleware,
    ExtendedModelResponse,
    ModelRequest,
    ModelResponse,
)
from langchain.tools.tool_node import ToolCallRequest
from langchain_core.exceptions import ModelRefusalError
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolCall,
    ToolMessage,
)
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.tools import BaseTool
from langgraph.types import Command

from homespeaker import prompts
from homespeaker.agent_evaluation import PRICES
from homespeaker.brain.formatting_signs import without_formatting_signs
from homespeaker.brain.recorder import CARRIED, RunRecorder
from homespeaker.brain.report_sentences import joined_blocks
from homespeaker.brain.web_addresses import OPEN, REFUSED, Reading, WebText, with_reading
from homespeaker.costs import calls_cost
from homespeaker.evaluation.report import DOLLARS_PER_SEARCH, Price
from homespeaker.records import Carried
from homespeaker.settings import Settings

TEXT_REQUESTS = 12  # outside research tasks (BLIM-B1)
RESEARCH_TASKS = 3
RESEARCH_REQUESTS = 6  # for one task
VOICE_REQUESTS = 5
TEXT_SECONDS = 300.0
VOICE_SECONDS = 120.0
TEXT_CLOSING_SECONDS = 60.0  # with less time left, only a closing request is sent
VOICE_CLOSING_SECONDS = 30.0
TEXT_DOLLARS = 1.06
VOICE_DOLLARS = 0.34
TEXT_INPUT_TOKENS = 50_000
VOICE_INPUT_TOKENS = 16_000  # for the first request of a voice question
TEXT_OUTPUT_TOKENS = 8_000
VOICE_OUTPUT_TOKENS = 4_000
TEXT_CLOSING_TOKENS = 4_000
VOICE_CLOSING_TOKENS = 2_000
RESEARCH_SEARCHES = 4
RESEARCH_PAGES = 3
VOICE_SEARCHES = 2
VOICE_PAGES = 2
TEXT_PAGE_TOKENS = 25_000
VOICE_PAGE_TOKENS = 2_500
TASK_SECONDS = 900.0  # the working time of a background task, without its wait
TASKS_AT_ONCE = 2  # background tasks, over all chats
TASKS_WAITING = 3
TASKS_PER_MESSAGE = 2

# What is assumed to work out the most a request can cost (the decision record).
SEARCH_TOKENS = 10_000  # what one search adds to a request
TOOL_RESULT_TOKENS = 2_000  # results of our own tools before the next request
REPORT_TOKENS = 8_000  # one research report that is still to come
RESEARCH_READ_AGAIN = 0.11  # dollars, read again between a request's own web uses
VOICE_READ_AGAIN = 0.03
SUMMARY_INPUT_TOKENS = 32_000  # what is summarized (30,000) and the instructions for it

# A memory too long is sent shortened (BLIM-B21).
SHORT_CHARS = 2_000
TOO_LONG = "\n[This message was too long to send whole.]"
SUMMARY_MESSAGE_TOKENS = 8_000

# Deep Agents gives every agent these. No agent of ours may have them (BRAIN-B17).
HIDDEN_TOOLS = frozenset(
    {"ls", "read_file", "write_file", "edit_file", "delete", "glob", "grep", "execute"}
)

_CLOSE = (
    "[The limits of this message are reached. No tool may be used now. Answer now from what "
    "you already have, and say what could not be checked.]"
)
_CLOSE_REPORT = (
    "[The limits of this task are reached. No tool may be used now. Give your report now from "
    "what you already have, with its links, and say what could not be checked.]"
)
_NOT_RUN = (
    "This research was not run: the limit of this message on research is reached. Answer from "
    "what you have and say what could not be checked."
)
NO_REPORT = "No report was made for this task."

Role = Literal["text", "voice", "research"]


class LimitReached(Exception):  # noqa: N818 (it says what happened, not a fault)
    """No request fits the run's limits any more: the run could not finish (BLIM-B10)."""


class _NoRoomForTaskError(Exception):
    """Not even a closing request of a new research task fits."""


@dataclass(frozen=True)
class Bounds:
    """What one kind of agent may send and use."""

    requests: int
    output_tokens: int
    closing_tokens: int
    searches: int = 0
    pages: int = 0
    page_tokens: int = 0
    read_again: float = 0.0


BOUNDS: dict[Role, Bounds] = {
    "text": Bounds(TEXT_REQUESTS, TEXT_OUTPUT_TOKENS, TEXT_CLOSING_TOKENS),
    "research": Bounds(
        RESEARCH_REQUESTS,
        TEXT_OUTPUT_TOKENS,
        TEXT_CLOSING_TOKENS,
        RESEARCH_SEARCHES,
        RESEARCH_PAGES,
        TEXT_PAGE_TOKENS,
        RESEARCH_READ_AGAIN,
    ),
    "voice": Bounds(
        VOICE_REQUESTS,
        VOICE_OUTPUT_TOKENS,
        VOICE_CLOSING_TOKENS,
        VOICE_SEARCHES,
        VOICE_PAGES,
        VOICE_PAGE_TOKENS,
        VOICE_READ_AGAIN,
    ),
}


def most_cost(
    price: Price,
    input_tokens: int,
    output_tokens: int,
    *,
    searches: int = 0,
    pages: int = 0,
    page_tokens: int = 0,
    read_again: float = 0.0,
) -> float:
    """The most a request can cost, in dollars, with all its input written to the cache."""
    tokens = input_tokens + searches * SEARCH_TOKENS + pages * page_tokens
    # A request that can be long is priced wholly as long (BLIM-B37).
    price = price.for_prompt(tokens)
    per_million = tokens * price.cache_write_5m + output_tokens * price.output
    return per_million / 1_000_000 + searches * DOLLARS_PER_SEARCH + read_again


def send_price(price: Price, *, web: bool) -> Price:
    """The prices at which to check whether a request still fits (BLIM-B38).

    The API's count of a web request adds up its passes, so the sum can take the
    long prices although the request is not estimated that long.
    """
    if web and price.long_prompt is not None:
        return price.long_prompt
    return price


def closing_after_cost(
    price: Price,
    input_tokens: int,
    bounds: Bounds,
    *,
    searches: int,
    pages: int,
    has_tools: bool,
) -> float:
    """The most the closing request after a request can cost.

    It sends the request's input again, and all the request may have added: what
    it searched and read, its output and the results of our own tools.
    """
    added = searches * SEARCH_TOKENS + pages * bounds.page_tokens + bounds.output_tokens
    added += TOOL_RESULT_TOKENS if has_tools else 0
    return most_cost(price, input_tokens + added, bounds.closing_tokens)


def answering_closing_after(
    price: Price, *, last_input: int, last_output: int, report_tokens: int, tasks_due: int
) -> float:
    """The most the answering model's closing request can cost, after a research task."""
    added = last_output + TOOL_RESULT_TOKENS + report_tokens + REPORT_TOKENS * tasks_due
    return most_cost(price, last_input + added, TEXT_CLOSING_TOKENS)


def count_input(
    system: SystemMessage | None,
    messages: Sequence[BaseMessage],
    tools: Sequence[BaseTool] = (),
) -> int:
    """About how many input tokens a request sends, without the web tools (F15)."""
    head = [system] if system is not None else []
    return count_tokens_approximately([*head, *messages], tools=list(tools))


def check_current_message(
    system: SystemMessage, asked: HumanMessage, tools: Sequence[BaseTool]
) -> None:
    """Refuse a text message that alone is too long, before any request (BLIM-B14).

    It is checked before the graph runs, so that not even a summary is asked for.
    """
    if count_input(system, [asked], tools) > TEXT_INPUT_TOKENS:
        raise LimitReached


def shortened(message: AnyMessage) -> AnyMessage:
    """The start of a message and a line that says the rest was left out."""
    text = message.text or str(message.content)
    return message.model_copy(update={"content": text[:SHORT_CHARS] + TOO_LONG})


def _fit_memory(
    system: SystemMessage | None, messages: list[AnyMessage], tools: Sequence[BaseTool]
) -> list[AnyMessage]:
    """Shorten the largest messages from before the current one until the request fits."""
    asked = [i for i, message in enumerate(messages) if isinstance(message, HumanMessage)]
    current = asked[-1] if asked else 0
    fitted = list(messages)
    while count_input(system, fitted, tools) > TEXT_INPUT_TOKENS:
        long = [
            (count_input(None, [message]), i)
            for i, message in enumerate(fitted[:current])
            if len(str(message.content)) > SHORT_CHARS + len(TOO_LONG)
        ]
        if not long:
            break
        _, largest = max(long)
        fitted[largest] = shortened(fitted[largest])
    return fitted


def _open_web_calls(messages: Sequence[BaseMessage]) -> tuple[int, int]:
    """Searches and page reads that a reply asked for and that have no result yet."""
    asked: dict[str, str] = {}
    answered: set[str] = set()
    for message in messages:
        if isinstance(message.content, str):
            continue
        for block in message.content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "server_tool_use":
                asked[block["id"]] = block["name"]
            elif "tool_use_id" in block:
                answered.add(block["tool_use_id"])
    names = [name for call, name in asked.items() if call not in answered]
    return names.count("web_search"), names.count("web_fetch")


@dataclass
class _ResearchTask:
    requests: int = 0
    closed: bool = False
    no_report: bool = False
    # What every request of this task declares about addresses. Closed unless said otherwise.
    reading: Reading = field(default_factory=lambda: dict(REFUSED))


# The research task that the running code works on. Each task sets its own.
_TASK: ContextVar[_ResearchTask | None] = ContextVar("research_task", default=None)


@contextmanager
def lone_research_task() -> Iterator[None]:
    """A research task that no answering model handed over, as an evaluation runs one.

    Its page reading is open: its words are the task's own, with no chat behind them.
    """
    token = _TASK.set(_ResearchTask(reading=dict(OPEN)))
    try:
        yield
    finally:
        _TASK.reset(token)


class RunLimits:
    """What one run has used, and what it still may. Every agent of the run shares it."""

    def __init__(
        self,
        *,
        voice: bool,
        model: str,
        researcher_model: str,
        recorder: RunRecorder,
        deadline: float,
        web: WebText | None = None,
    ) -> None:
        self.voice = voice
        # What the run knows of the web; without one, everything counts as web text.
        self.web = web or WebText()
        # A model without a price is never asked (the service sees to that).
        unpriced = Price(input=0, output=0)
        self.price = PRICES.get(model, unpriced)
        self.research_price = PRICES.get(researcher_model, unpriced)
        self.recorder = recorder
        self.deadline = deadline  # on the event loop's clock
        self.dollars = VOICE_DOLLARS if voice else TEXT_DOLLARS
        self.closing_seconds = VOICE_CLOSING_SECONDS if voice else TEXT_CLOSING_SECONDS
        self.lock = asyncio.Lock()  # one request of a run at a time (BLIM-B20)
        self.sent = 0  # every request of the run
        self.requests = 0  # those of the answering model, its summaries included
        self.tasks = 0
        self.must_close = False  # a research task was refused
        self.closed = False  # the answering model has had its closing request
        # Of the answering model's last request, for what its closing can cost.
        self.last_input = 0
        self.last_output = 0
        self.tasks_due = 0  # tasks of its last reply without a report
        self.report_tokens = 0  # reports of its last reply that it has not been sent

    def spent(self) -> float:
        return calls_cost(self.recorder.model_calls)

    def time_left(self) -> float:
        return self.deadline - asyncio.get_running_loop().time()

    def answering_closing_cost(self) -> float:
        """The most the answering model's closing request can cost, after a research task."""
        return answering_closing_after(
            self.price,
            last_input=self.last_input,
            last_output=self.last_output,
            report_tokens=self.report_tokens,
            tasks_due=self.tasks_due,
        )

    def summary_fits(self) -> bool:
        """Whether a summary leaves a request, its time and its money for after it."""
        cost = most_cost(self.price, SUMMARY_INPUT_TOKENS, TEXT_OUTPUT_TOKENS)
        after = most_cost(self.price, TEXT_INPUT_TOKENS, TEXT_CLOSING_TOKENS)
        return (
            not self.closed
            and self.requests + 1 < TEXT_REQUESTS
            and self.time_left() >= self.closing_seconds
            and self.spent() + cost + after <= self.dollars
        )


class LimitMiddleware(AgentMiddleware):
    """Holds one agent of a run to the run's limits."""

    def __init__(self, limits: RunLimits, role: Role, carried: tuple[Carried, ...]) -> None:
        super().__init__()
        self._limits = limits
        self._role = role
        self._carried = carried  # the prompts in this agent's system text
        self._bounds = BOUNDS[role]

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse | ExtendedModelResponse:
        async with self._limits.lock:
            return await self._send(request, handler)

    async def _send(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        limits, bounds, role = self._limits, self._bounds, self._role
        task = _TASK.get() if role == "research" else None
        if (task.closed if task else limits.closed) or limits.time_left() <= 0:
            raise LimitReached
        tools = [
            tool
            for tool in request.tools
            if isinstance(tool, BaseTool) and tool.name not in HIDDEN_TOOLS
        ]
        messages = list(request.messages)
        if role == "text":
            # What the model is sent, a summary included; the stored messages
            # still hold those that a summary stands for.
            limits.web.read(request.messages, request.state["messages"])
            messages = _fit_memory(request.system_message, messages, tools)
        count = count_input(request.system_message, messages, tools)
        first = limits.sent == 0
        if first and count > (VOICE_INPUT_TOKENS if limits.voice else TEXT_INPUT_TOKENS):
            raise LimitReached
        searches, pages = _open_web_calls(messages)
        # Each request is priced at the model it goes to (BLIM-B36).
        price = limits.research_price if role == "research" else limits.price

        number = (task.requests if task else limits.requests) + 1
        closing = (
            number >= bounds.requests
            or (task is None and limits.must_close)
            or limits.time_left() < limits.closing_seconds
            or (not limits.voice and not first and count > TEXT_INPUT_TOKENS)
        )
        if not closing:
            all_searches, all_pages = bounds.searches + searches, bounds.pages + pages
            # The closing request after it too: it may run a use that was left open.
            checked = send_price(price, web=all_searches > 0 or all_pages > 0)
            this = most_cost(
                checked,
                count,
                bounds.output_tokens,
                searches=all_searches,
                pages=all_pages,
                page_tokens=bounds.page_tokens,
                read_again=bounds.read_again,
            )
            after = closing_after_cost(
                checked,
                count,
                bounds,
                searches=all_searches,
                pages=all_pages,
                has_tools=bool(tools),
            )
            if task:
                after += limits.answering_closing_cost()
            closing = limits.spent() + this + after > limits.dollars

        settings: dict[str, Any] = {**request.model_settings}
        settings["max_tokens"] = bounds.closing_tokens if closing else bounds.output_tokens
        # The largest cost assumes a cache write of 5 minutes (no `ttl`). The
        # library marks its own requests; this covers one that it did not.
        settings.setdefault("cache_control", {"type": "ephemeral"})
        carried = self._carried
        # Voice and research requests declare page reading; a text request has none.
        changes: dict[str, Any] = {
            "tools": with_reading(request.tools, task.reading if task else REFUSED)
        }
        if closing:
            # A web use that a reply left open still runs, and until its result
            # has come the API takes no message of ours behind it (BLIM-B9).
            if not searches and not pages:
                words = _CLOSE_REPORT if task else _CLOSE
                name = prompts.CLOSING_REPORT if task else prompts.CLOSING_ANSWER
                messages = [*messages, HumanMessage(words)]
                carried = (*carried, prompts.added_line(name, words))
            own = most_cost(
                send_price(price, web=searches > 0 or pages > 0),
                count_input(request.system_message, messages, tools),
                bounds.closing_tokens,
                searches=searches,
                pages=pages,
                page_tokens=bounds.page_tokens,
            )
            if task:
                own += limits.answering_closing_cost()
            if limits.spent() + own > limits.dollars:
                if task and task.requests == 0:
                    raise _NoRoomForTaskError
                raise LimitReached
            # The dictionary: the string "none" is dropped without an error (F19).
            changes["tool_choice"] = {"type": "none"}

        limits.sent += 1
        if task:
            task.requests += 1
            task.closed = closing
        else:
            limits.requests += 1
            limits.closed = closing
        # Set only while this request is sent: a summary is sent outside and names none.
        token = CARRIED.set(carried)
        try:
            response = await handler(
                request.override(messages=messages, model_settings=settings, **changes)
            )
        except ModelRefusalError as error:
            if closing and task is None:
                raise LimitReached from error
            raise
        finally:
            CARRIED.reset(token)

        reply = response.result[-1]
        assert isinstance(reply, AIMessage)  # noqa: S101 (a model replies with one)
        if task is None:
            limits.last_input = count
            usage = reply.usage_metadata
            limits.last_output = usage["output_tokens"] if usage else 0
            limits.tasks_due = sum(call["name"] == "task" for call in reply.tool_calls)
            limits.report_tokens = 0
        if closing:
            self._check_closing_reply(reply, task)
            if task is None:  # the answer of the run, not a researcher's report
                limits.recorder.answered_at_limit = True
        return response

    def _check_closing_reply(self, reply: AIMessage, task: _ResearchTask | None) -> None:
        reason = reply.response_metadata.get("stop_reason")
        words = reply.text.strip()
        if task is None:
            if reason != "end_turn" or not words:
                raise LimitReached
            return
        task.no_report = not words
        if reason == "pause_turn":  # so that the pause middleware does not continue it
            reply.response_metadata.update(stop_reason="end_turn", finish_state="complete")

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command[Any]]],
    ) -> ToolMessage | Command[Any]:
        """Count research tasks, and refuse one that the limits have no room for.

        A call that is answered without running a tool is recorded from here,
        so that the trace holds it as well.
        """
        limits = self._limits
        name, arguments = request.tool_call["name"], request.tool_call["args"]
        if name != "task":
            # The library answers these two kinds itself: a tool that does not
            # exist, and one of the tools that no agent of ours may have.
            if request.tool is None or name in HIDDEN_TOOLS:
                limits.recorder.refused_call(name, arguments)
            return await handler(request)
        if limits.tasks < RESEARCH_TASKS:
            limits.tasks += 1
            research = _ResearchTask()
            words = arguments.get("description")
            if isinstance(words, str):  # a call without words fails in the tool
                # Judged by what the model had been sent when it wrote the call.
                words, research.reading = limits.web.research_task(words)
                call: ToolCall = {**request.tool_call, "args": {**arguments, "description": words}}
                request = request.override(tool_call=call)
            token = _TASK.set(research)
            try:
                result = await handler(request)
            except _NoRoomForTaskError:
                pass
            else:
                limits.tasks_due -= 1
                limits.report_tokens += _result_tokens(result)
                return result
            finally:
                _TASK.reset(token)
        else:
            # A task with no room above did start and fail, so it is recorded already.
            limits.recorder.refused_call(name, arguments)
        limits.must_close = True
        limits.tasks_due -= 1
        return ToolMessage(
            _NOT_RUN, tool_call_id=request.tool_call["id"], name="task", status="error"
        )


def _result_tokens(result: ToolMessage | Command[Any]) -> int:
    if isinstance(result, ToolMessage):
        return count_input(None, [result])
    update = result.update
    messages = update.get("messages", []) if isinstance(update, dict) else []
    return count_tokens_approximately(messages)


def _text_blocks(message: AIMessage) -> list[str]:
    """The words of a reply block by block, without its searches, pages and thinking."""
    if isinstance(message.content, str):
        return [message.content]
    blocks = []
    for item in message.content:
        if isinstance(item, str):
            blocks.append(item)
        elif item.get("type") == "text":
            blocks.append(item["text"])
    return blocks


class ReportWords(AgentMiddleware):
    """Keeps of the researcher's final reply its words only (BRAIN-B11).

    A paused turn arrives here as several replies. Their searches, pages and
    thinking are dropped, so that none of them goes back to the answering model.
    """

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings  # whose keys the report may not hold

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        response = await handler(request)
        replies = [message for message in response.result if isinstance(message, AIMessage)]
        last = replies[-1]
        if last.tool_calls:
            return response
        # Joined first: a pair of signs can be split over the replies of a paused turn.
        # A sentence that is set inside another one is kept apart (BRES-B2).
        whole = joined_blocks([block for message in replies for block in _text_blocks(message)])
        words = without_formatting_signs(whole, self._settings)
        task = _TASK.get()
        if task and task.no_report:
            words = NO_REPORT
        report = AIMessage(
            content=words,
            id=last.id,
            response_metadata=last.response_metadata,
            usage_metadata=last.usage_metadata,
        )
        return ModelResponse(result=[report], structured_response=response.structured_response)
