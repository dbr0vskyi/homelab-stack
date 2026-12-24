"""Record what a run of the agent did, for the trace and the token counts.

LangChain tells a callback handler about each model call and tool call, those of
a sub-agent included. This one turns them into the records of `homespeaker.records`,
the same that the light agent makes, so `tracing.send_trace` serves both.

LangChain also tells it which run each call was started by, its "parent". Following
the parents of a call of a researcher leads to the `task` call that started it.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, LLMResult
from langchain_core.runnables.config import ensure_config

from homespeaker.brain.feature_requests import TOOL_NAME as FEATURE_REQUEST_TOOL
from homespeaker.records import CallKind, Carried, FailedModelCall, ModelCall, ToolCall
from homespeaker.redaction import redact
from homespeaker.settings import Settings

# The error of a research task that the money limit refuses before its first
# request. It is told by its name: `limits` imports this module, not the other way.
_REFUSED_TASK = "_NoRoomForTaskError"
# What the request that the running code is sending carries. The limits set it. A
# context variable, because research tasks run side by side, each with its own.
CARRIED: ContextVar[tuple[Carried, ...]] = ContextVar("carried", default=())


@dataclass(frozen=True)
class _Asking:
    """A model request that has started and not ended."""

    model: str
    started_ns: int
    kind: CallKind
    task_id: str
    carried: tuple[Carried, ...]


@dataclass(frozen=True)
class _Running:
    """A tool call that has started and not ended."""

    started_ns: int
    name: str
    arguments: dict[str, object]
    call_id: str
    task_id: str


class RunRecorder(BaseCallbackHandler):
    """The model calls and tool calls of one run."""

    # Called where the request is made, not later in a thread: the run's limits
    # read what was spent before they let the next request go.
    run_inline = True

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        # Which run started each run, and which of them are research tasks.
        self._parents: dict[UUID, UUID | None] = {}
        self._tasks: set[UUID] = set()
        # What has started and not ended: model calls, our tools, the web's tools.
        self._asking: dict[UUID, _Asking] = {}
        self._running: dict[UUID, _Running] = {}
        self._browsing: dict[str, _Running] = {}
        # A request that was cancelled got no reply: it was still waiting.
        self._cut_off = False
        # Each call's arguments under the names the model gave, by id and start.
        self._named: dict[tuple[str, int], dict[str, object]] = {}
        self.model_calls: list[ModelCall] = []
        self.tool_calls: list[ToolCall] = []
        self.failed_calls: list[FailedModelCall] = []
        # The answer is that of a closing request, which the reply says (BLIM-B25).
        self.answered_at_limit = False
        # The reminders and background tasks changed, which an unfinished run names
        # (BRAIN-B24, BTASK-B20).
        self.changes: list[str] = []
        # Writes that go on when the run is cancelled. Each may add to `changes`,
        # so an unfinished run waits for them before it names its changes.
        self.writes: list[asyncio.Task[Any]] = []
        # Told of each call that got a reply, so that a task's calls survive a crash.
        self.on_call: Callable[[ModelCall], None] | None = None

    def all_model_calls(self, cause: str, ended_ns: int) -> list[ModelCall | FailedModelCall]:
        """Every request of the run, in the order sent.

        `cause` and `ended_ns`, the run's end, are for a request without an end.
        """
        unanswered = [self._failed(asking, cause, ended_ns) for asking in self._asking.values()]
        calls: list[ModelCall | FailedModelCall] = [
            *self.model_calls,
            *self.failed_calls,
            *unanswered,
        ]
        return sorted(calls, key=lambda call: call.started_ns)

    def all_tool_calls(self, ended_ns: int) -> list[ToolCall]:
        """Every tool call of the run. One that got no result ends with it, at `ended_ns`."""
        unfinished = [
            self._tool_call(running, "no result", ended_ns, failed=True)
            for running in [*self._running.values(), *self._browsing.values()]
        ]
        return sorted([*self.tool_calls, *unfinished], key=lambda call: call.started_ns)

    def refused_call(self, name: str, arguments: dict[str, object]) -> None:
        """Record a call that was answered without running a tool: no callback reports one."""
        now = time.time_ns()
        # The config of the code that is running names the run it is part of.
        parent = getattr(ensure_config().get("callbacks"), "parent_run_id", None)
        recorded: dict[str, object] = {"input": str(arguments)}
        # The words of a feature request are not recorded (BPRV-B1).
        if name == FEATURE_REQUEST_TOOL:
            recorded, arguments = {}, {}
        refused = _Running(now, name, recorded, "", self._task_of(parent))
        self._keep_named("", now, arguments)
        self.tool_calls.append(self._tool_call(refused, "not run", now, failed=True))

    def named_arguments(self, call: ToolCall) -> dict[str, object]:
        """A call's arguments, each under the name that the model gave it, keys masked."""
        return self._named.get((call.call_id, call.started_ns), {})

    @property
    def request_waiting(self) -> bool:
        """Whether a model request got no reply yet, or was cancelled while it waited."""
        return bool(self._asking) or self._cut_off

    def _keep_named(self, call_id: str, started_ns: int, arguments: dict[str, object]) -> None:
        self._named[call_id, started_ns] = {
            name: self._masked(value) for name, value in arguments.items()
        }

    def _masked(self, value: object) -> object:
        """A value with the keys taken out of every text in it."""
        if isinstance(value, str):
            return redact(value, self._settings)
        if isinstance(value, dict):
            return {name: self._masked(item) for name, item in value.items()}
        if isinstance(value, list):
            return [self._masked(item) for item in value]
        return value

    def on_chain_start(
        self,
        serialized: dict[str, Any],
        inputs: dict[str, Any],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs: object,
    ) -> None:
        self._parents[run_id] = parent_run_id

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,  # noqa: ANN401 (LangChain passes what it likes)
    ) -> None:
        self._parents[run_id] = parent_run_id
        asked_for = kwargs.get("invocation_params") or {}
        if (metadata or {}).get("lc_source") == "summarization":
            kind = CallKind.SUMMARY
        elif asked_for.get("tool_choice") == {"type": "none"}:
            kind = CallKind.CLOSING
        else:
            kind = CallKind.ORDINARY
        # LangChain says here which model the request asks for. Should it ever not, the
        # call still counts, under the answering model.
        model = (metadata or {}).get("ls_model_name") or self._settings.brain_model
        self._asking[run_id] = _Asking(
            model, time.time_ns(), kind, self._task_of(parent_run_id), CARRIED.get()
        )

    def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: object) -> None:
        asking = self._asking.pop(run_id)
        generation = response.generations[0][0]
        message = generation.message if isinstance(generation, ChatGeneration) else None
        if message is not None:
            self._record_web(message, asking)
        usage = message.usage_metadata if isinstance(message, AIMessage) else None
        details: dict[str, Any] = dict(usage.get("input_token_details", {})) if usage else {}
        billed = (response.llm_output or {}).get("usage") or {}
        server_tools = billed.get("server_tool_use") or {}
        call = ModelCall(
            model=asking.model,
            input_tokens=usage["input_tokens"] if usage else 0,
            output_tokens=usage["output_tokens"] if usage else 0,
            started_ns=asking.started_ns,
            ended_ns=time.time_ns(),
            cache_read_tokens=details.get("cache_read") or 0,
            # Writes whose lifetime is named come under their own key, and
            # LangChain then sets `cache_creation` to 0.
            cache_write_5m_tokens=(details.get("ephemeral_5m_input_tokens") or 0)
            + (details.get("cache_creation") or 0),
            cache_write_1h_tokens=details.get("ephemeral_1h_input_tokens") or 0,
            web_searches=server_tools.get("web_search_requests") or 0,
            kind=asking.kind,
            task_id=asking.task_id,
            carried=asking.carried,
        )
        self.model_calls.append(call)
        if self.on_call is not None:
            self.on_call(call)

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        if isinstance(error, asyncio.CancelledError):
            self._cut_off = True
        asking = self._asking.pop(run_id, None)
        if asking is not None:
            # The type only: the text of an error could quote what was said.
            self.failed_calls.append(self._failed(asking, type(error).__name__, time.time_ns()))

    def _failed(self, asking: _Asking, cause: str, ended_ns: int) -> FailedModelCall:
        return FailedModelCall(
            asking.model,
            cause,
            asking.started_ns,
            ended_ns,
            kind=asking.kind,
            task_id=asking.task_id,
            carried=asking.carried,
        )

    def _task_of(self, run_id: UUID | None) -> str:
        """The research task that the run `run_id` is, or is part of; "" for none."""
        while run_id is not None:
            if run_id in self._tasks:
                return str(run_id)
            run_id = self._parents.get(run_id)
        return ""

    def on_tool_start(
        self,
        serialized: dict[str, Any],
        input_str: str,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        inputs: dict[str, Any] | None = None,
        **kwargs: object,
    ) -> None:
        name = str((serialized or {}).get("name", "tool"))
        self._parents[run_id] = parent_run_id
        if name == "task":
            self._tasks.add(run_id)
        # A task's own entry lies below what its parent does, not below itself.
        recorded: dict[str, object] = {"input": input_str}
        # `runtime` is what the library hands the tool, not the model's argument.
        named = {key: value for key, value in (inputs or {}).items() if key != "runtime"}
        # The words of a feature request are not recorded (BPRV-B1).
        if name == FEATURE_REQUEST_TOOL:
            recorded, named = {}, {}
        running = _Running(
            time.time_ns(), name, recorded, str(run_id), self._task_of(parent_run_id)
        )
        self._running[run_id] = running
        self._keep_named(running.call_id, running.started_ns, named)

    def on_tool_end(self, output: object, *, run_id: UUID, **kwargs: object) -> None:
        # The research tool gives a `Command`, whose last message is the report.
        update = getattr(output, "update", None)
        if isinstance(update, dict) and update.get("messages"):
            output = update["messages"][-1]
        failed = getattr(output, "status", None) == "error"
        self._tool_ended(run_id, str(getattr(output, "content", output)), failed=failed)

    def on_tool_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        # The run's end cut the call off. It stays open, so that `all_tool_calls`
        # says that it has no result and ends it with the run.
        if isinstance(error, asyncio.CancelledError):
            return
        kind = type(error).__name__
        # A refused task has started its tool call, and reads like any call not run.
        self._tool_ended(run_id, "not run" if kind == _REFUSED_TASK else kind, failed=True)

    def _tool_ended(self, run_id: UUID, output: str, *, failed: bool) -> None:
        running = self._running.pop(run_id)
        call = self._tool_call(running, output, time.time_ns(), failed=failed)
        self.tool_calls.append(call)

    def _record_web(self, message: BaseMessage, asking: _Asking) -> None:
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
                given = block.get("input")
                named = given if isinstance(given, dict) else {}
                self._keep_named(block["id"], asking.started_ns, named)
                self._browsing[block["id"]] = _Running(
                    asking.started_ns, block["name"], arguments, block["id"], asking.task_id
                )
            elif block.get("tool_use_id") in self._browsing:
                running = self._browsing.pop(block["tool_use_id"])
                output, failed = _web_result(block.get("content"))
                call = self._tool_call(running, output, time.time_ns(), failed=failed)
                self.tool_calls.append(call)

    def _tool_call(self, running: _Running, output: str, ended: int, *, failed: bool) -> ToolCall:
        arguments = running.arguments
        return ToolCall(
            name=running.name,
            arguments={key: redact(str(value), self._settings) for key, value in arguments.items()},
            output=redact(output, self._settings),
            failed=failed,
            started_ns=running.started_ns,
            ended_ns=ended,
            call_id=running.call_id,
            task_id=running.task_id,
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
