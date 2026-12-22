"""What is recorded of a run of the brain (brain-records.spec.md)."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from homespeaker.brain.recorder import RunRecorder
from homespeaker.settings import Settings


# BREC-AC2
@pytest.mark.parametrize(
    ("details", "writes_5m", "writes_1h"),
    [
        # With the lifetimes named, and with the one number for all writes.
        (
            {
                "cache_creation": 0,
                "ephemeral_5m_input_tokens": 200,
                "ephemeral_1h_input_tokens": 300,
            },
            200,
            300,
        ),
        ({"cache_creation": 500}, 500, 0),
    ],
)
def test_a_reply_is_recorded_with_every_billed_number(
    clean_env: object, details: dict[str, Any], writes_5m: int, writes_1h: int
) -> None:
    recorder = RunRecorder(Settings())
    run_id = uuid4()
    message = AIMessage(
        "An answer.",
        usage_metadata={
            "input_tokens": 1_500,
            "output_tokens": 40,
            "total_tokens": 1_540,
            "input_token_details": {"cache_read": 900, **details},
        },
    )
    recorder.on_chat_model_start({}, [[]], run_id=run_id)
    recorder.on_llm_end(
        LLMResult(
            generations=[[ChatGeneration(message=message)]],
            llm_output={"usage": {"server_tool_use": {"web_search_requests": 2}}},
        ),
        run_id=run_id,
    )

    (call,) = recorder.model_calls
    assert call.input_tokens == 1_500
    assert call.cache_read_tokens == 900
    assert call.cache_write_5m_tokens == writes_5m
    assert call.cache_write_1h_tokens == writes_1h
    assert call.web_searches == 2
