"""Record what a run of the agent did, for the trace and the token counts.

LangChain tells a callback handler about each model call and tool call, those of
a sub-agent included. This one turns them into the records of `homespeaker.records`,
the same that the light agent makes, so `tracing.send_trace` serves both.
"""

from __future__ import annotations

import time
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
        self._started: dict[UUID, tuple[int, str, dict[str, Any]]] = {}
        self.model_calls: list[ModelCall] = []
        self.tool_calls: list[ToolCall] = []
        self.failed_call: FailedModelCall | None = None

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        **kwargs: object,
    ) -> None:
        self._started[run_id] = (time.time_ns(), self._settings.brain_model, {})

    def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: object) -> None:
        started, model, _ = self._started.pop(run_id)
        generation = response.generations[0][0]
        message = generation.message if isinstance(generation, ChatGeneration) else None
        usage = message.usage_metadata if isinstance(message, AIMessage) else None
        details: dict[str, Any] = dict(usage.get("input_token_details", {})) if usage else {}
        billed = (response.llm_output or {}).get("usage") or {}
        server_tools = billed.get("server_tool_use") or {}
        self.model_calls.append(
            ModelCall(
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
        )

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        started, model, _ = self._started.pop(run_id)
        self.failed_call = FailedModelCall(
            model=model,
            cause=type(error).__name__,
            started_ns=started,
            ended_ns=time.time_ns(),
        )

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
        self._started[run_id] = (time.time_ns(), name, {"input": input_str})

    def on_tool_end(self, output: object, *, run_id: UUID, **kwargs: object) -> None:
        failed = getattr(output, "status", None) == "error"
        self._tool_ended(run_id, str(getattr(output, "content", output)), failed=failed)

    def on_tool_error(self, error: BaseException, *, run_id: UUID, **kwargs: object) -> None:
        self._tool_ended(run_id, type(error).__name__, failed=True)

    def _tool_ended(self, run_id: UUID, output: str, *, failed: bool) -> None:
        started, name, arguments = self._started.pop(run_id)
        self.tool_calls.append(
            ToolCall(
                name=name,
                arguments={
                    key: redact(str(value), self._settings) for key, value in arguments.items()
                },
                output=redact(output, self._settings),
                failed=failed,
                started_ns=started,
                ended_ns=time.time_ns(),
            )
        )
