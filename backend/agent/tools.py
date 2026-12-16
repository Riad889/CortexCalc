import math
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .exceptions import DivisionByZeroError, ToolExecutionError


class CalculatorArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    a: Annotated[float, Field(description="The first operand.")]
    b: Annotated[float, Field(description="The second operand.")]

    @field_validator("a", "b", mode="before")
    @classmethod
    def validate_finite_number(cls, value: object) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("must be a JSON number")
        try:
            number = float(value)
        except OverflowError as exc:
            raise ValueError("must be a finite IEEE-754 number") from exc
        if not math.isfinite(number):
            raise ValueError("must be a finite IEEE-754 number")
        return number


def _require_finite_result(result: float) -> float:
    if not math.isfinite(result):
        raise ToolExecutionError("The calculation result is not finite.")
    return result


def add(a: float, b: float) -> float:
    return _require_finite_result(a + b)


def subtract(a: float, b: float) -> float:
    return _require_finite_result(a - b)


def multiply(a: float, b: float) -> float:
    return _require_finite_result(a * b)


def divide(a: float, b: float) -> float:
    if b == 0.0:
        raise DivisionByZeroError("Cannot divide by zero.")
    return _require_finite_result(a / b)
