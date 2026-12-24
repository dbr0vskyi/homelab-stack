"""The tool that notes a feature request (docs/specs/brain-feature-requests.spec.md).

A chat message's model is offered it, so that a wish that the home cannot fulfil
reaches its owner. Keeping the request is the work of `unanswered/requests.py`.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool

from homespeaker.brain.web_addresses import REQUEST_NOTED
from homespeaker.settings import Settings
from homespeaker.unanswered.cases import Ability, WayIn
from homespeaker.unanswered.requests import Result, State, keep

TOOL_NAME = "note_feature_request"
_DESCRIPTION = (
    "Note a wish that this home cannot fulfil, for its owner. "
    "Call it only after the person has agreed to have it noted."
)
# What the model is told. No sentence repeats a word of the request (BFRQ-B7).
_TOLD = {
    State.NOTED: "The feature request is noted.",
    State.KNOWN: "The feature request is noted. One for this ability was wished for before.",
    State.FAILED: "The feature request was not noted. It can be tried again later.",
}
# A plain dictionary, so that no library check can quote the request's words in an error.
_ARGUMENTS = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "what_it_should_do": {"type": "string"},
        "ability": {"type": "string", "enum": [each.value for each in Ability]},
    },
    "required": ["title", "what_it_should_do", "ability"],
}


def feature_request_tool(
    settings: Settings,
    *,
    now: Callable[[], datetime],
    changes: list[str],
    writes: list[asyncio.Task[Any]],
) -> BaseTool:
    """The tool for one chat message's model.

    `changes` and `writes` are the run's: an unfinished run names what it changed,
    a noted request included (BFRQ-B15).
    """

    async def note(**arguments: object) -> str:
        def given(name: str) -> str:
            value = arguments.get(name)
            # `keep` refuses an empty value, so a missing one needs no error of its own.
            return value if isinstance(value, str) else ""

        async def kept() -> Result:
            # `keep` blocks on the disk, so it runs in a thread (BFRQ-B5).
            result = await asyncio.to_thread(
                keep,
                settings,
                title=given("title"),
                what_it_should_do=given("what_it_should_do"),
                ability=given("ability"),
                way_in=WayIn.TELEGRAM,
                now=now,
            )
            if result.state is not State.FAILED and REQUEST_NOTED not in changes:
                changes.append(REQUEST_NOTED)
            return result

        write = asyncio.create_task(kept())
        writes.append(write)
        # A thread cannot be stopped, so a cancelled run must not lose the line
        # about a request that is kept all the same.
        return _TOLD[(await asyncio.shield(write)).state]

    return StructuredTool(
        name=TOOL_NAME, description=_DESCRIPTION, args_schema=_ARGUMENTS, coroutine=note
    )
