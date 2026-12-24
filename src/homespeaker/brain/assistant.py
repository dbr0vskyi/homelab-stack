"""The smart agent itself, built with Deep Agents.

`create_deep_agent` returns a LangGraph graph: a loop that calls the model and
the tools it asks for, with middleware around each call. This module chooses
the model, the tools and the middleware, and turns the end of a run into an
answer. What a run may use and spend is in `limits.py`.

Text and voice get different agents (BRAIN-B9, BRAIN-B17). Text has a memory,
reminders and a researcher, which is a sub-agent: it does its searches in a
conversation of its own, so that only its report stays in the chat's memory.
Voice has neither memory nor reminders and searches by itself, which is faster.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from deepagents import HarnessProfile, create_deep_agent, register_harness_profile
from deepagents.backends import StateBackend
from deepagents.middleware.filesystem import FilesystemMiddleware
from deepagents.middleware.subagents import CompiledSubAgent, SubAgent
from deepagents.middleware.summarization import SummarizationMiddleware
from deepagents.profiles import GeneralPurposeSubagentProfile
from langchain.agents.middleware import AgentMiddleware
from langchain_anthropic import ChatAnthropic
from langchain_anthropic.middleware import AnthropicPauseTurnMiddleware
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig, RunnableLambda
from langchain_core.tools import BaseTool, StructuredTool, ToolException
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import StateSnapshot

from homespeaker import prompts
from homespeaker.agent import default_tools
from homespeaker.brain import limits
from homespeaker.brain.feature_requests import feature_request_tool
from homespeaker.brain.formatting_signs import without_formatting_signs
from homespeaker.brain.messages import Incoming, Source
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.reminders import ReminderStore, reminder_tools
from homespeaker.brain.tasks import ChatTasks
from homespeaker.brain.web_addresses import UNFINISHED, WebText
from homespeaker.clock import utc_now
from homespeaker.redaction import redact
from homespeaker.settings import Settings
from homespeaker.tools import ToolRegistry
from homespeaker.trams.board import DepartureBoard, next_departures
from homespeaker.weather.forecast import WeatherSource

# The longest silence from the API. A search on the web can take a while.
SILENCE_SECONDS = 90.0
MAX_RETRIES = 2

# A long chat is shortened: the older part becomes a summary (BRAIN-B5).
SUMMARY_FROM_TOKENS = 30_000
MESSAGES_KEPT = 10

MAX_ERROR_LENGTH = 200

# Libraries whose DEBUG lines quote what was said: each request to the model with
# its messages, and each query of the memory with its values (BPRV-B2).
QUOTING_LIBRARIES = ("anthropic", "aiosqlite")

# How the answering model knows the researcher, a stand-in for it included.
RESEARCHER_NAME = "researcher"
RESEARCHER_DESCRIPTION = (
    "Searches the web and reads pages, and reports what it found with "
    "links. Give it one complete task, with today's date."
)

# A LangGraph graph, whose four type parameters say nothing we rely on.
Graph = CompiledStateGraph[Any, Any, Any, Any]

# Deep Agents would add file tools to every agent, and a second sub-agent with
# the tools of the main one.
register_harness_profile(
    "anthropic",
    HarnessProfile(
        excluded_tools=limits.HIDDEN_TOOLS,
        general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False),
    ),
)


class NoAnswerError(Exception):
    """The run ended without an answer in words. The message is the kind of failure."""


def thread_id(conversation: str, *, terminal: bool = False) -> str:
    """The name of a conversation's memory: a hash, so that the name is written nowhere."""
    name = "terminal" if terminal else f"chat:{conversation}"
    return hashlib.sha256(name.encode()).hexdigest()


def _thread(thread: str) -> RunnableConfig:
    return {"configurable": {"thread_id": thread}}


def make_model(
    settings: Settings, model_class: type[ChatAnthropic] = ChatAnthropic
) -> ChatAnthropic:
    """The model as a text message and research use it. See `voice_model` for voice.

    An evaluation passes a class of its own to read a request without sending it.
    """
    key = settings.anthropic_api_key
    if key is None:
        msg = "ANTHROPIC_API_KEY is not set"
        raise ValueError(msg)
    return model_class(
        model=settings.brain_model,
        anthropic_api_key=key,
        max_tokens=limits.TEXT_OUTPUT_TOKENS,
        default_request_timeout=SILENCE_SECONDS,
        max_retries=MAX_RETRIES,
        reasoning_effort="medium",
        # Claude binds its thinking to everything before it. After a chat was summarized
        # or an instructions file edited, the API should drop the old thinking, not fail.
        thinking={
            "type": "adaptive",
            "block_binding": {"prefix_mismatch_behavior": "drop_block"},
        },
        betas=["thinking-binding-controls-2026-08-01"],
        stop_sequences=None,
    )


def voice_model(model: BaseChatModel) -> BaseChatModel:
    """The same model for a voice question: less effort and output, so it answers sooner."""
    return model.model_copy(
        update={"max_tokens": limits.VOICE_OUTPUT_TOKENS, "reasoning_effort": "low"}
    )


def web_tools(*, searches: int, pages: int, page_tokens: int) -> list[dict[str, Any]]:
    """Search and page reading, which Anthropic runs on its own side with the same key."""
    # `direct`: the model reads the results itself, not through a program it writes.
    direct = {"allowed_callers": ["direct"]}
    return [
        {"type": "web_search_20260318", "name": "web_search", "max_uses": searches, **direct},
        {
            "type": "web_fetch_20260318",
            "name": "web_fetch",
            "max_uses": pages,
            "max_content_tokens": page_tokens,
            **direct,
        },
    ]


def langchain_tools(registry: ToolRegistry, settings: Settings) -> list[BaseTool]:
    """The registry's tools in LangChain's form. The registry still checks and runs them."""
    return [
        _langchain_tool(definition, registry, settings) for definition in registry.definitions()
    ]


def _langchain_tool(
    definition: dict[str, Any], registry: ToolRegistry, settings: Settings
) -> BaseTool:
    name: str = definition["name"]

    def run(**arguments: object) -> str:
        output, failed = registry.run(name, arguments)
        if failed:
            # LangChain gives the model the text of this error as a failed result.
            raise ToolException(redact(output, settings)[:MAX_ERROR_LENGTH])
        return output

    return StructuredTool(
        name=name,
        description=definition["description"],
        args_schema=definition["input_schema"],
        func=run,
        handle_tool_error=True,
    )


def _files(backend: StateBackend) -> AgentMiddleware[Any, Any, Any]:
    """Takes the place of the built-in one, which moves a large text into a file.

    No agent of ours can read a file, so every text stays where it is.
    """
    return FilesystemMiddleware(
        backend=backend,
        tool_token_limit_before_evict=None,
        human_message_token_limit_before_evict=None,
    )


class _Summaries(SummarizationMiddleware):
    """Summarizes a long chat early, and within the run's limits."""

    def __init__(
        self, model: BaseChatModel, backend: StateBackend, run_limits: limits.RunLimits
    ) -> None:
        super().__init__(
            model,
            backend=backend,
            trigger=("tokens", SUMMARY_FROM_TOKENS),
            keep=("messages", MESSAGES_KEPT),
            trim_tokens_to_summarize=SUMMARY_FROM_TOKENS,
            # A request of its own, so that it passes `_acreate_summary` below.
            reuse_agent_prompt=False,
        )
        self._run_limits = run_limits

    @property
    def name(self) -> str:
        """The built-in one's name, so that this one takes its place."""
        return "SummarizationMiddleware"

    def _should_summarize(self, messages: list[AnyMessage], total_tokens: int) -> bool:
        return super()._should_summarize(messages, total_tokens) and self._run_limits.summary_fits()

    async def _acreate_summary(self, messages_to_summarize: list[AnyMessage]) -> str:
        cut = [
            limits.shortened(message)
            if limits.count_input(None, [message]) > limits.SUMMARY_MESSAGE_TOKENS
            else message
            for message in messages_to_summarize
        ]
        helper = self._lc_helper
        prompt = helper._format_summary_prompt(helper._trim_messages_for_summary(cut))
        async with self._run_limits.lock:
            self._run_limits.requests += 1
            reply = await self.model.ainvoke(
                prompt,
                config={"metadata": {"lc_source": "summarization"}},
                cache_control={"type": "ephemeral"},
            )
        return reply.text.strip()


def timed_message(text: str, time: datetime, timezone: str) -> HumanMessage:
    """A message as the model gets it: with the time, in the home's zone, in front."""
    local = time.astimezone(ZoneInfo(timezone))
    return HumanMessage(f"[{local:%A, %d %B %Y, %H:%M}] {text}")


@dataclass(frozen=True)
class Assistant:
    """Answers messages. It holds what every run shares; each run builds its own graph."""

    settings: Settings
    model: BaseChatModel
    reminders: ReminderStore
    memory: BaseCheckpointSaver[Any]
    now: Callable[[], datetime] = utc_now
    # Where the tools read from. An evaluation passes fixed data instead.
    departures: Callable[[str, str | None], DepartureBoard] = next_departures
    weather: WeatherSource | None = None
    # Stands in for the researcher: a task's words in, its report out, no model asked.
    research: Callable[[str], str] | None = None

    async def run(
        self,
        incoming: Incoming,
        recorder: RunRecorder,
        *,
        deadline: float | None = None,
        terminal: bool = False,
        tasks: ChatTasks | None = None,
    ) -> str:
        """Return the answer. Raises when the run fails; `recorder` has what it did.

        `deadline` is on the event loop's clock: when the run's time is up.
        `tasks` are the chat's background tasks, offered to a chat message only.
        """
        voice = incoming.source is Source.VOICE
        if deadline is None:
            seconds = limits.VOICE_SECONDS if voice else limits.TEXT_SECONDS
            deadline = asyncio.get_running_loop().time() + seconds
        web = WebText()
        run_limits = self._limits(voice, recorder, deadline, web)
        asked = self._asked(incoming)
        config: RunnableConfig = {"callbacks": [recorder], "recursion_limit": 100}
        if voice:
            graph = self._voice_graph(run_limits)
        else:
            used = [prompts.load("chat-agent")]
            tools = self._text_tools(incoming.conversation, recorder, terminal=terminal)
            if tasks is not None and not terminal:  # the terminal has no chat (BTASK-B2)
                used.append(prompts.load("chat-tasks"))
                tools += tasks.tools(web)
                noting = feature_request_tool(
                    self.settings, now=self.now, changes=recorder.changes, writes=recorder.writes
                )
                tools.append(noting)
            # The `task` tool is made inside the graph, so it is not counted here.
            # `LimitMiddleware` counts it before the first request is sent.
            limits.check_current_message(SystemMessage(_system_text(used)), asked, tools)
            graph = self._text_graph(run_limits, tools=tools, used=used, memory=self.memory)
            config["configurable"] = {
                "thread_id": thread_id(incoming.conversation, terminal=terminal)
            }
        messages: list[BaseMessage] = []
        for exchange in incoming.earlier:
            messages += [HumanMessage(exchange.question), AIMessage(exchange.answer)]
        messages.append(asked)
        state = await graph.ainvoke({"messages": messages}, config)
        answer = _answer(state["messages"])
        if voice:
            return redact(answer, self.settings)
        # A chat would show the signs; the memory keeps them.
        return without_formatting_signs(answer, self.settings)

    async def run_task(
        self, text: str, recorder: RunRecorder, *, deadline: float, web: WebText
    ) -> str:
        """Do one background task and return its answer. It fails as `run` does.

        It has no memory: the model is sent the task text and nothing of the chat.
        `web` is what the task took over from the chat that started it.
        """
        graph = self._text_graph(
            self._limits(False, recorder, deadline, web),
            tools=list(self._shared_tools()),
            used=[prompts.load("background-task")],
            memory=None,
        )
        config: RunnableConfig = {"callbacks": [recorder], "recursion_limit": 100}
        # No time in front: the date tool gives it.
        state = await graph.ainvoke({"messages": [HumanMessage(text)]}, config)
        return without_formatting_signs(_answer(state["messages"]), self.settings)

    async def run_research(self, task: str, recorder: RunRecorder, *, deadline: float) -> str:
        """Ask the researcher alone and return its report. It fails as `run` does.

        For an evaluation: in service only an answering model hands it a task. It has
        the limits of one research task, and the time and money of a text message.
        """
        run_limits = self._limits(False, recorder, deadline)
        backend = StateBackend()
        researcher = self._researcher(run_limits, backend)
        graph = create_deep_agent(
            model=researcher["model"],
            tools=researcher["tools"],
            system_prompt=researcher["system_prompt"],
            backend=backend,
            middleware=researcher["middleware"],
        )
        config: RunnableConfig = {"callbacks": [recorder], "recursion_limit": 100}
        with limits.lone_research_task():
            state = await graph.ainvoke({"messages": [HumanMessage(task)]}, config)
        return redact(_answer(state["messages"]), self.settings)

    async def remember_sent(
        self, conversation: str, text: str, *, message_id: str | None = None
    ) -> None:
        """Note in a chat's memory a message that was sent without being asked for.

        A message noted again with the same `message_id` takes the place of the first,
        so the memory holds it once. Without one, each call adds a message.
        """
        message = AIMessage(text, id=message_id)
        await self._memory_graph().aupdate_state(
            _thread(thread_id(conversation)), {"messages": [message]}, as_node="model"
        )

    async def memory_before(self, thread: str) -> StateSnapshot:
        """The memory as it is before a run, to go back to if the run is not finished."""
        return await self._memory_graph().aget_state(_thread(thread))

    async def remember_unfinished(
        self, thread: str, before: StateSnapshot, incoming: Incoming, changes: Sequence[str]
    ) -> None:
        """Keep of a run only its message, with a note that it was not finished (BRAIN-B15).

        The note names the reminders the run set or cancelled: they stay so (BRAIN-B24).
        """
        if before.created_at is None:  # the conversation was new: there is nothing to keep
            await self.memory.adelete_thread(thread)
            config = _thread(thread)
        else:
            # Writing to an earlier checkpoint leaves out everything that came after it.
            config = before.config
        messages = [self._asked(incoming), AIMessage("\n".join([UNFINISHED, *changes]))]
        await self._memory_graph().aupdate_state(config, {"messages": messages}, as_node="model")

    def _memory_graph(self) -> Graph:
        """A graph to read and write memory with. No model is asked through it."""
        run_limits = self._limits(False, RunRecorder(self.settings), 0.0)
        tools = self._text_tools("", run_limits.recorder, terminal=False)
        used = [prompts.load("chat-agent")]
        return self._text_graph(run_limits, tools=tools, used=used, memory=self.memory)

    def _asked(self, incoming: Incoming) -> HumanMessage:
        """A message as the model gets it: with the time at which it is worked on."""
        return timed_message(incoming.text, self.now(), self.settings.timezone)

    def _limits(
        self, voice: bool, recorder: RunRecorder, deadline: float, web: WebText | None = None
    ) -> limits.RunLimits:
        return limits.RunLimits(
            web=web,
            voice=voice,
            model=self.settings.brain_model,
            researcher_model=self.settings.researcher_model,
            recorder=recorder,
            deadline=deadline,
        )

    def _text_graph(
        self,
        run_limits: limits.RunLimits,
        *,
        tools: list[BaseTool],
        used: Sequence[prompts.Prompt],
        memory: BaseCheckpointSaver[Any] | None,
    ) -> Graph:
        """The agent of a text message, and of a background task: one with a researcher."""
        backend = StateBackend()
        # Built also where it is stood in for: its prompt is read for every run (PRM-B9).
        researcher: SubAgent | CompiledSubAgent = self._researcher(run_limits, backend)
        if self.research is not None:
            researcher = _stand_in(self.research, self.settings)
        return create_deep_agent(
            model=self.model,
            tools=tools,
            system_prompt=_system_text(used),
            subagents=[researcher],
            backend=backend,
            middleware=[
                _files(backend),
                _Summaries(self.model, backend, run_limits),
                limits.LimitMiddleware(run_limits, "text", tuple(p.carried for p in used)),
            ],
            checkpointer=memory,
        )

    def _researcher(self, run_limits: limits.RunLimits, backend: StateBackend) -> SubAgent:
        """The researcher: its model, prompt, web tools and middleware."""
        research_prompt = prompts.load("researcher")
        return {
            "name": RESEARCHER_NAME,
            "description": RESEARCHER_DESCRIPTION,
            "system_prompt": research_prompt.text,
            # A model of its own: all but the name is as the answering model has it.
            "model": self.model.model_copy(update={"model": self.settings.researcher_model}),
            "tools": web_tools(
                searches=limits.RESEARCH_SEARCHES,
                pages=limits.RESEARCH_PAGES,
                page_tokens=limits.TEXT_PAGE_TOKENS,
            ),
            # The first is the outermost. The limits are inside the pause
            # middleware, so that each continuation is counted.
            "middleware": [
                _files(backend),
                limits.ReportWords(self.settings),
                AnthropicPauseTurnMiddleware(),
                limits.LimitMiddleware(run_limits, "research", (research_prompt.carried,)),
            ],
        }

    def _voice_graph(self, run_limits: limits.RunLimits) -> Graph:
        backend = StateBackend()
        web = web_tools(
            searches=limits.VOICE_SEARCHES,
            pages=limits.VOICE_PAGES,
            page_tokens=limits.VOICE_PAGE_TOKENS,
        )
        prompt = prompts.load("voice-research")
        return create_deep_agent(
            model=voice_model(self.model),
            tools=[*self._shared_tools(), *web],
            system_prompt=prompt.text,
            backend=backend,
            middleware=[
                _files(backend),
                AnthropicPauseTurnMiddleware(),
                limits.LimitMiddleware(run_limits, "voice", (prompt.carried,)),
            ],
        )

    def _text_tools(
        self, conversation: str, recorder: RunRecorder, *, terminal: bool
    ) -> list[BaseTool]:
        """What a text message's model may use, besides the researcher and background tasks."""
        tools = list(self._shared_tools())
        if not terminal:  # the terminal has no chat to send a reminder to (REM-B10)
            reminders = reminder_tools(
                self.reminders,
                conversation,
                self.settings.timezone,
                self.now,
                changed=recorder.changes.append,
            )
            tools += langchain_tools(ToolRegistry(reminders), self.settings)
        return tools

    def _shared_tools(self) -> Sequence[BaseTool]:
        registry = default_tools(
            self.settings, now=self.now, departures=self.departures, weather=self.weather
        )
        return langchain_tools(registry, self.settings)


def _stand_in(research: Callable[[str], str], settings: Settings) -> CompiledSubAgent:
    """A researcher that asks no model. The `task` tool that hands to it is the same."""

    def report(state: dict[str, Any]) -> dict[str, Any]:
        words = without_formatting_signs(research(state["messages"][-1].text), settings)
        return {"messages": [AIMessage(words)]}

    return {
        "name": RESEARCHER_NAME,
        "description": RESEARCHER_DESCRIPTION,
        "runnable": RunnableLambda(report),
    }


def _system_text(used: Sequence[prompts.Prompt]) -> str:
    """The texts of an agent's prompts, one after the other with nothing between."""
    return "".join(prompt.text for prompt in used)


def _answer(messages: Sequence[BaseMessage]) -> str:
    """The words of the model's last turn, if it finished it.

    A turn that was paused and continued is several replies in a row.
    """
    turn: list[AIMessage] = []
    for message in reversed(messages):
        if not isinstance(message, AIMessage) or (turn and message.tool_calls):
            break
        turn.insert(0, message)
    reason = turn[-1].response_metadata.get("stop_reason") if turn else None
    if reason != "end_turn":
        raise NoAnswerError(f"stopped: {reason}")
    words = "".join(message.text for message in turn).strip()
    if not words:
        raise NoAnswerError("no words")
    return words


def keep_langsmith_off() -> None:
    """LangChain would send every run to LangSmith if the environment asked for it."""
    for name in (
        "LANGSMITH_TRACING_V2",
        "LANGCHAIN_TRACING_V2",
        "LANGSMITH_TRACING",
        "LANGCHAIN_TRACING",
    ):
        os.environ[name] = "false"
