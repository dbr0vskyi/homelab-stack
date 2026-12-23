"""Record what a run of the agent did, for the trace and the token counts.

LangChain tells a callback handler about each model call and tool call, those of
a sub-agent included. This one turns them into the records of `homespeaker.records`,
the same that the light agent makes, so `tracing.send_trace` serves both.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from homespeaker.records import FailedModelCall, ModelCall, ToolCall
from homespeaker.redaction import redact
from homespeaker.settings import Settings


class RunRecorder(BaseCallbackHandler):
    """The model calls and tool calls of one run."""

    # Called where the request is made, not later in a thread: the run's limits
    # read what was spent before they let the next request go.
    run_inline = True

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        # What has started and not ended: model calls, our tools, the web's tools.
        self._asking: dict[UUID, tuple[int, str]] = {}  # a model call's start and its model
        self._running: dict[UUID, tuple[int, str, dict[str, object]]] = {}
        self._browsing: dict[str, tuple[int, str, dict[str, object]]] = {}
        self.model_calls: list[ModelCall] = []
        self.tool_calls: list[ToolCall] = []
        self.failed_calls: list[FailedModelCall] = []
        # The answer is that of a closing request, which the reply says (BLIM-B25).
        self.answered_at_limit = False
        # The reminders and background tasks changed, which an unfinished run names
        # (BRAIN-B24, BTASK-B20).
        self.changes: list[str] = []
        # Told of each call that got a reply, so that a task's calls survive a crash.
        self.on_call: Callable[[ModelCall], None] | None = None

    def all_model_calls(self, cause: str) -> list[ModelCall | FailedModelCall]:
        """Every request of the run, in the order sent. `cause` is for one without an end."""
        unanswered = [
            self._failed(started, model, cause) for started, model in self._asking.values()
        ]
        calls: list[ModelCall | FailedModelCall] = [
            *self.model_calls,
            *self.failed_calls,
            *unanswered,
        ]
        return sorted(calls, key=lambda call: call.started_ns)

    def all_tool_calls(self) -> list[ToolCall]:
        """Every tool call of the run, those that never got a result included."""
        now = time.time_ns()
        unfinished = [
            self._tool_call(name, arguments, "no result", started, now, failed=True)
            for started, name, arguments in [*self._running.values(), *self._browsing.values()]
        ]
        return sorted([*self.tool_calls, *unfinished], key=lambda call: call.started_ns)

    def refused_call(self, name: str, arguments: dict[str, object]) -> None:
        """Record a call that was answered without running a tool: no callback reports one."""
        now = time.time_ns()
        call = self._tool_call(name, {"input": str(arguments)}, "not run", now, now, failed=True)
        self.tool_calls.append(call)

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        metadata: dict[str, Any] | None = None,
        **kwargs: object,
    ) -> None:
        # LangChain says here which model the request asks for.
        self._asking[run_id] = (time.time_ns(), str((metadata or {})["ls_model_name"]))

    def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: object) -> None:
        started, model = self._asking.pop(run_id)
        generation = response.generations[0][0]
        message = generation.message if isinstance(generation, ChatGeneration) else None
        if message is not None:
            self._record_web(message, started)
        usage = message.usage_metadata if isinstance(message, AIMessage) else None
        details: dict[str, Any] = dict(usage.get("input_token_details", {})) if usage else {}
        billed = (response.llm_output or {}).get("usage") or {}
        server_tools = billed.get("server_tool_use") or {}
        call = ModelCall(
            model=model,
            input_tokens=usage["input_tokens"] if usage else 0,
            output_tokens=usage["output_tokens"] if usage else 0,
            started_ns=started,
            ended_ns=time.time_ns(),
            cache_read_tokens=details.get("cache_read") or 0,
            # Writes whose lifetime is named come under their own key, and
            # LangChain then sets `cache_creation` to 0.
            cache_write_5m_tokens=(details.get("ephemeral_5m_input_tokens") or 0)
            + (details.get("cache_creation") or 0),
            cache_write_1h_tokens=details.get("ephemeral_1h_input_tokens") or 0,
            web_searches=server_tools.get("web_search_requests") or 0,
        )
        self.model_calls.append(call)
        if self.on_call is not None:
            self.on_call(call)

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        asked = self._asking.pop(run_id, None)
        if asked is not None:
            # The type only: the text of an error could quote what was said.
            self.failed_calls.append(self._failed(*asked, type(error).__name__))

    def _failed(self, started: int, model: str, cause: str) -> FailedModelCall:
        return FailedModelCall(model, cause, started, time.time_ns())

    def on_tool_start(
        self,
        serialized: dict[str, Any],
        input_str: str,
        *,
        run_id: UUID,
        inputs: dict[str, Any] | None = None,
        **kwargs: object,
    ) -> None:
        name = str((serialized or {}).get("name", "tool"))
        self._running[run_id] = (time.time_ns(), name, {"input": input_str})

    def on_tool_end(self, output: object, *, run_id: UUID, **kwargs: object) -> None:
        # The research tool gives a `Command`, whose last message is the report.
        update = getattr(output, "update", None)
        if isinstance(update, dict) and update.get("messages"):
            output = update["messages"][-1]
        failed = getattr(output, "status", None) == "error"
        self._tool_ended(run_id, str(getattr(output, "content", output)), failed=failed)

    def on_tool_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        self._tool_ended(run_id, type(error).__name__, failed=True)

    def _tool_ended(self, run_id: UUID, output: str, *, failed: bool) -> None:
        started, name, arguments = self._running.pop(run_id)
        call = self._tool_call(name, arguments, output, started, time.time_ns(), failed=failed)
        self.tool_calls.append(call)

    def _record_web(self, message: BaseMessage, started: int) -> None:
        """Record the searches and page reads that the API ran, each as a tool call.

        The result of one can arrive in a later reply than the call, after a pause.
        """
        if isinstance(message.content, str):
            return
        for block in message.content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "server_tool_use":
                arguments: dict[str, object] = {"input": str(block.get("input", ""))}
                self._browsing[block["id"]] = (started, block["name"], arguments)
            elif block.get("tool_use_id") in self._browsing:
                began, name, arguments = self._browsing.pop(block["tool_use_id"])
                output, failed = _web_result(block.get("content"))
                now = time.time_ns()
                call = self._tool_call(name, arguments, output, began, now, failed=failed)
                self.tool_calls.append(call)

    def _tool_call(
        self,
        name: str,
        arguments: dict[str, object],
        output: str,
        started: int,
        ended: int,
        *,
        failed: bool,
    ) -> ToolCall:
        return ToolCall(
            name=name,
            arguments={key: redact(str(value), self._settings) for key, value in arguments.items()},
            output=redact(output, self._settings),
            failed=failed,
            started_ns=started,
            ended_ns=ended,
        )


def _web_result(content: object) -> tuple[str, bool]:
    """What a search or a page read found, as addresses, and whether it failed.

    The pages' own words are left out: they are long, and often encrypted.
    """
    if isinstance(content, list):
        found = [f"{item.get('title', '')} {item.get('url', '')}".strip() for item in content]
        return "\n".join(found), False
    if isinstance(content, dict):
        if "error_code" in content:
            return str(content["error_code"]), True
        return str(content.get("url", "")), False
    return str(content), False
