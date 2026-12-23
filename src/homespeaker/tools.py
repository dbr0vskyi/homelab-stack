"""Turn typed functions into tools the model can ask for (AGT-B8 to AGT-B12).

A function states everything a tool needs: its name, its docstring and its
parameter annotations. Pydantic builds a model from the annotations, which
gives both the JSON schema sent to the model and the check of what comes back.
"""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable, Iterable
from typing import Any

import pydantic
import pydantic_core

# A tool is called by name with keyword arguments, so these cannot be offered.
UNSUPPORTED_KINDS = (
    inspect.Parameter.POSITIONAL_ONLY,
    inspect.Parameter.VAR_POSITIONAL,
    inspect.Parameter.VAR_KEYWORD,
)


class Tool:
    """One typed function, described for the model."""

    def __init__(self, function: Callable[..., object]) -> None:
        self.function = function
        self.name = function.__name__
        description = inspect.getdoc(function)
        if not description:
            raise ValueError(f"tool {self.name} has no docstring")
        self.description = description

        fields: dict[str, Any] = {}
        # `eval_str` turns annotations written as text back into real types.
        for parameter in inspect.signature(function, eval_str=True).parameters.values():
            if parameter.kind in UNSUPPORTED_KINDS:
                raise ValueError(f"tool {self.name}: {parameter} cannot be passed by name")
            if parameter.annotation is inspect.Parameter.empty:
                raise ValueError(f"tool {self.name}: {parameter.name} has no type annotation")
            # For pydantic, `...` as the default means the field is required.
            default = ... if parameter.default is inspect.Parameter.empty else parameter.default
            fields[parameter.name] = (parameter.annotation, default)
        self.arguments = pydantic.create_model(
            self.name, __config__=pydantic.ConfigDict(extra="forbid"), **fields
        )

    def definition(self) -> dict[str, Any]:
        """Return the tool as the Claude API expects it."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.arguments.model_json_schema(),
        }

    def run(self, arguments: dict[str, object]) -> tuple[str, bool]:
        """Check the arguments, run the function and return its result as text."""
        try:
            # Strict JSON validation: "3" is not accepted for an `int`.
            checked = self.arguments.model_validate_json(json.dumps(arguments), strict=True)
        except pydantic.ValidationError as error:
            # Only the location and the message, never the value that was sent.
            problems = "; ".join(
                f"{'.'.join(str(part) for part in problem['loc'])}: {problem['msg']}"
                for problem in error.errors()
            )
            return _error(problems)
        values = {name: getattr(checked, name) for name in self.arguments.model_fields}
        try:
            result = self.function(**values)
            if isinstance(result, str):
                return result, False
            return pydantic_core.to_json(result).decode(), False
        except Exception as error:
            # A failing tool must not end the turn: the model is told instead.
            return _error(f"{type(error).__name__}: {error}")


class ToolRegistry:
    """The tools the agent has been given, found by name."""

    def __init__(self, functions: Iterable[Callable[..., object]]) -> None:
        self._tools: dict[str, Tool] = {}
        for function in functions:
            tool = Tool(function)
            if tool.name in self._tools:
                raise ValueError(f"two tools are named {tool.name}")
            self._tools[tool.name] = tool

    def with_tool(self, function: Callable[..., object]) -> ToolRegistry:
        """Return a new registry with these tools and then `function`.

        This registry is left as it is, so the added tool lasts only as long as
        the new one is used.
        """
        return ToolRegistry([*(tool.function for tool in self._tools.values()), function])

    def definitions(self) -> list[dict[str, Any]]:
        """Describe every tool, in the order they were given."""
        return [tool.definition() for tool in self._tools.values()]

    def run(self, name: str, arguments: dict[str, object]) -> tuple[str, bool]:
        """Run one tool. Return the result text and whether the call failed."""
        tool = self._tools.get(name)
        if tool is None:
            return _error(f"there is no tool named {name}")
        return tool.run(arguments)


def _error(message: str) -> tuple[str, bool]:
    """Make the one-line result of a failed call."""
    return f"Error: {' '.join(message.split())}", True
