from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from .exceptions import UnknownToolError
from .tools import CalculatorArguments, add, divide, multiply, subtract


CalculatorFunction = Callable[[float, float], float]


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    arguments_model: type[BaseModel]
    function: CalculatorFunction

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.arguments_model.model_json_schema(),
            },
        }


class ToolRegistry:
    def __init__(self, definitions: Sequence[ToolDefinition]) -> None:
        self._definitions = {definition.name: definition for definition in definitions}
        if len(self._definitions) != len(definitions):
            raise ValueError("Tool names must be unique.")

    def get(self, name: str) -> ToolDefinition:
        try:
            return self._definitions[name]
        except KeyError as exc:
            raise UnknownToolError(f"Unknown tool: {name}") from exc

    def openai_schemas(self) -> list[dict[str, Any]]:
        return [
            definition.to_openai_schema() for definition in self._definitions.values()
        ]


DEFAULT_TOOL_REGISTRY = ToolRegistry(
    (
        ToolDefinition(
            name="add",
            description="Add two numbers.",
            arguments_model=CalculatorArguments,
            function=add,
        ),
        ToolDefinition(
            name="subtract",
            description="Subtract the second number from the first.",
            arguments_model=CalculatorArguments,
            function=subtract,
        ),
        ToolDefinition(
            name="multiply",
            description="Multiply two numbers.",
            arguments_model=CalculatorArguments,
            function=multiply,
        ),
        ToolDefinition(
            name="divide",
            description="Divide the first number by the second.",
            arguments_model=CalculatorArguments,
            function=divide,
        ),
    )
)
