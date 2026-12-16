from collections.abc import Callable

import pytest

from agent.exceptions import (
    DivisionByZeroError,
    InvalidToolArgumentsError,
    ToolExecutionError,
    UnknownToolError,
)
from agent.tool_executor import ToolExecutionEngine
from agent.tool_registry import DEFAULT_TOOL_REGISTRY
from agent.tools import add, divide, multiply, subtract


@pytest.mark.parametrize(
    ("function", "a", "b", "expected"),
    [
        (add, 4.0, 3.0, 7.0),
        (subtract, 4.0, 3.0, 1.0),
        (multiply, 4.0, 3.0, 12.0),
        (divide, 4.0, 2.0, 2.0),
    ],
)
def test_calculator_functions(
    function: Callable[[float, float], float],
    a: float,
    b: float,
    expected: float,
) -> None:
    assert function(a, b) == expected


def test_division_by_zero_is_reported() -> None:
    with pytest.raises(DivisionByZeroError):
        divide(1.0, 0.0)


def test_executor_surfaces_division_by_zero() -> None:
    with pytest.raises(DivisionByZeroError):
        ToolExecutionEngine().execute("divide", '{"a": 1, "b": 0}')


def test_executor_validates_and_runs_registered_tool() -> None:
    execution = ToolExecutionEngine().execute("add", '{"a": 2, "b": 3}')

    assert execution.tool_name == "add"
    assert execution.arguments == {"a": 2.0, "b": 3.0}
    assert execution.result == 5.0


@pytest.mark.parametrize(
    "arguments",
    [
        "{",
        '{"a": 1}',
        '{"a": true, "b": 1}',
        '{"a": "1", "b": 1}',
        '{"a": 1, "b": 1, "code": "ignored"}',
        '{"a": NaN, "b": 1}',
        [],
    ],
)
def test_executor_rejects_malformed_or_unsafe_arguments(arguments: object) -> None:
    with pytest.raises(InvalidToolArgumentsError):
        ToolExecutionEngine().execute("add", arguments)


def test_executor_rejects_unknown_tool_instead_of_evaluating_it() -> None:
    with pytest.raises(UnknownToolError):
        ToolExecutionEngine().execute("__import__('os').system('echo unsafe')", "{}")


def test_executor_reports_non_finite_arithmetic_results() -> None:
    with pytest.raises(ToolExecutionError):
        ToolExecutionEngine().execute("multiply", '{"a": 1e308, "b": 1e308}')


def test_openai_tool_schemas_are_registered_for_each_calculator() -> None:
    schemas = DEFAULT_TOOL_REGISTRY.openai_schemas()

    assert [schema["function"]["name"] for schema in schemas] == [
        "add",
        "subtract",
        "multiply",
        "divide",
    ]
    assert all(
        schema["function"]["parameters"]["additionalProperties"] is False
        for schema in schemas
    )
    assert all(
        schema["function"]["parameters"]["required"] == ["a", "b"]
        and set(schema["function"]["parameters"]["properties"]) == {"a", "b"}
        for schema in schemas
    )
