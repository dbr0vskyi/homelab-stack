"""The smart agent itself, built with Deep Agents.

`create_deep_agent` returns a LangGraph graph: a loop that calls the model and
the tools it asks for, with middleware around each call. This module chooses
the model, the tools and the limits, and turns the end of a run into an answer.

Text and voice get different agents (BRAIN-B8). Text has a memory, reminders and
a researcher, which is a sub-agent: it does its searches in a conversation of
its own, so that only its report stays in the chat's memory. Voice has neither
memory nor reminders and searches by itself, which is faster.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from deepagents import HarnessProfile, create_deep_agent, register_harness_profile
from deepagents.backends import StateBackend
from deepagents.middleware.subagents import SubAgent
from deepagents.middleware.summarization import SummarizationMiddleware
from deepagents.profiles import GeneralPurposeSubagentProfile
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain_anthropic import ChatAnthropic
from langchain_anthropic.middleware import AnthropicPauseTurnMiddleware
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool, StructuredTool, ToolException
from langgraph.checkpoint.base import BaseCheckpointSaver

from homespeaker.agent import default_tools
from homespeaker.brain.messages import Incoming, Source
from homespeaker.brain.recorder import RunRecorder
from homespeaker.brain.reminders import ReminderStore, reminder_tools
from homespeaker.clock import utc_now
from homespeaker.redaction import redact
from homespeaker.settings import Settings
from homespeaker.tools import ToolRegistry

_HERE = Path(__file__).parent

# Thinking counts too. A reply that is cut off is no answer.
MAX_TOKENS = 16_000
# The longest silence from the API. A search on the web can take a while.
SILENCE_SECONDS = 90.0
MAX_RETRIES = 2

# Limits for one message, so that a loop cannot go on spending (BRAIN-B9).
TEXT_MODEL_CALLS = 12
RESEARCHES = 3
RESEARCH_MODEL_CALLS = 6
VOICE_MODEL_CALLS = 5
SEARCHES_PER_CALL = 4
PAGES_PER_CALL = 3
PAGE_TOKENS = 8_000

# A long chat is shortened: the older part becomes a summary (BRAIN-B4).
SUMMARY_FROM_TOKENS = 30_000
MESSAGES_KEPT = 10

MAX_ERROR_LENGTH = 200

# Deep Agents would add a second sub-agent with the tools of the main one.
register_harness_profile(
    "anthropic",
    HarnessProfile(general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)),
)


class NoAnswerError(Exception):
    """The run ended without an answer in words. The message is the kind of failure."""


def make_model(settings: Settings) -> ChatAnthropic:
    key = settings.anthropic_api_key
    if key is None:
        msg = "ANTHROPIC_API_KEY is not set"
        raise ValueError(msg)
    return ChatAnthropic(
        model_name=settings.brain_model,
        api_key=key,
        max_tokens_to_sample=MAX_TOKENS,
        timeout=SILENCE_SECONDS,
        max_retries=MAX_RETRIES,
        effort="medium",
        # Claude binds its thinking to everything before it. After a chat was summarized
        # or an instructions file edited, the API should drop the old thinking, not fail.
        thinking={
            "type": "adaptive",
            "block_binding": {"prefix_mismatch_behavior": "drop_block"},
        },
        betas=["thinking-binding-controls-2026-08-01"],
        stop=None,
    )


def web_tools() -> list[dict[str, Any]]:
    """Search and page reading, which Anthropic runs on its own side with the same key."""
    # `direct`: the model reads the results itself, not through a program it writes.
    direct = {"allowed_callers": ["direct"]}
    return [
        {
            "type": "web_search_20260318",
            "name": "web_search",
            "max_uses": SEARCHES_PER_CALL,
            **direct,
        },
        {
            "type": "web_fetch_20260318",
            "name": "web_fetch",
            "max_uses": PAGES_PER_CALL,
            "max_content_tokens": PAGE_TOKENS,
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


@dataclass(frozen=True)
class Assistant:
    """Answers messages. It holds what every run shares; each run builds its own graph."""

    settings: Settings
    model: BaseChatModel
    reminders: ReminderStore
    memory: BaseCheckpointSaver[Any]
    now: Callable[[], datetime] = utc_now

    async def run(self, incoming: Incoming, recorder: RunRecorder) -> str:
        """Return the answer. Raises when the run fails; `recorder` has what it did."""
        voice = incoming.source is Source.VOICE
        graph = self._voice_graph() if voice else self._text_graph(incoming.conversation)
        config: RunnableConfig = {"callbacks": [recorder], "recursion_limit": 100}
        if not voice:
            config["configurable"] = {"thread_id": incoming.conversation}
        time = self.now().astimezone(ZoneInfo(self.settings.timezone))
        messages: list[BaseMessage] = []
        for exchange in incoming.earlier:
            messages += [HumanMessage(exchange.question), AIMessage(exchange.answer)]
        messages.append(HumanMessage(f"[{time:%A, %d %B %Y, %H:%M}] {incoming.text}"))
        state = await graph.ainvoke({"messages": messages}, config)
        return redact(_answer(state["messages"]), self.settings)

    async def remember_sent(self, conversation: str, text: str) -> None:
        """Note in a chat's memory a message that was sent without being asked for."""
        await self._text_graph(conversation).aupdate_state(
            {"configurable": {"thread_id": conversation}},
            {"messages": [AIMessage(text)]},
            as_node="model",
        )

    def _text_graph(self, conversation: str) -> Any:
        backend = StateBackend()
        researcher: SubAgent = {
            "name": "researcher",
            "description": "Searches the web and reads pages, and reports what it found with "
            "links. Give it one complete task, with today's date.",
            "system_prompt": _read("researcher_instructions.md"),
            "tools": web_tools(),
            "middleware": [
                ModelCallLimitMiddleware(run_limit=RESEARCH_MODEL_CALLS, exit_behavior="end"),
                AnthropicPauseTurnMiddleware(),
            ],
        }
        tools = reminder_tools(self.reminders, conversation, self.settings.timezone, self.now)
        return create_deep_agent(
            model=self.model,
            tools=[*self._shared_tools(), *langchain_tools(ToolRegistry(tools), self.settings)],
            system_prompt=_read("instructions.md"),
            subagents=[researcher],
            backend=backend,
            middleware=[
                # Takes the place of the built-in one, which waits for 850,000 tokens.
                SummarizationMiddleware(
                    self.model,
                    backend=backend,
                    trigger=("tokens", SUMMARY_FROM_TOKENS),
                    keep=("messages", MESSAGES_KEPT),
                    trim_tokens_to_summarize=None,
                ),
                ModelCallLimitMiddleware(run_limit=TEXT_MODEL_CALLS, exit_behavior="error"),
                ToolCallLimitMiddleware(tool_name="task", run_limit=RESEARCHES),
            ],
            checkpointer=self.memory,
        )

    def _voice_graph(self) -> Any:
        return create_deep_agent(
            model=self.model,
            tools=[*self._shared_tools(), *web_tools()],
            system_prompt=_read("voice_instructions.md"),
            middleware=[
                ModelCallLimitMiddleware(run_limit=VOICE_MODEL_CALLS, exit_behavior="error"),
                AnthropicPauseTurnMiddleware(),
            ],
        )

    def _shared_tools(self) -> Sequence[BaseTool]:
        return langchain_tools(default_tools(self.settings, now=self.now), self.settings)


def _read(name: str) -> str:
    # Read for every run, so an edit takes effect without a restart.
    return (_HERE / name).read_text(encoding="utf-8")


def _answer(messages: Sequence[BaseMessage]) -> str:
    """The words of the last message, if the model finished it."""
    last = messages[-1]
    reason = last.response_metadata.get("stop_reason")
    if not isinstance(last, AIMessage) or reason != "end_turn":
        raise NoAnswerError(f"stopped: {reason}")
    words = last.text.strip()
    if not words:
        raise NoAnswerError("no words")
    return words


def keep_langsmith_off() -> None:
    """LangChain would send every run to LangSmith if the environment asked for it."""
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
