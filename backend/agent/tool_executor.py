"""Validates and executes calculator tool calls.

Tool name lookup and JSON argument validation happen here. The actual
calculator math is implemented in agent/tools.py.
"""

import json
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from .exceptions import InvalidToolArgumentsError, ToolExecutionError
from .tool_registry import DEFAULT_TOOL_REGISTRY, ToolRegistry


@dataclass(frozen=True)
class ToolExecutionResult:
    tool_name: str
    arguments: dict[str, float]
    result: float


class ToolExecutionEngine:
    def __init__(self, registry: ToolRegistry = DEFAULT_TOOL_REGISTRY) -> None:
        self._registry = registry

    def execute(self, name: str, arguments: object) -> ToolExecutionResult:
        definition = self._registry.get(name)
        parsed_arguments: object = arguments
        if isinstance(arguments, str):
            try:
                parsed_arguments = json.loads(arguments)
            except json.JSONDecodeError as exc:
                raise InvalidToolArgumentsError(
                    "Tool arguments must be valid JSON."
                ) from exc

        try:
            validated = definition.arguments_model.model_validate(parsed_arguments)
        except ValidationError as exc:
            raise InvalidToolArgumentsError(
                f"Invalid arguments for tool '{name}'."
            ) from exc

        values: dict[str, Any] = validated.model_dump()
        try:
            result = definition.function(**values)
        except ToolExecutionError:
            raise
        except OverflowError as exc:
            raise ToolExecutionError("The calculation result is out of range.") from exc

        return ToolExecutionResult(
            tool_name=name,
            arguments=values,
            result=result,
        )
