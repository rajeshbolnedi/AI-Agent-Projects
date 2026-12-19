"""Calculator tool.

A tool has four parts:
1. name          - the id the model will call
2. description   - when the model should use it
3. parameters    - JSON schema of the arguments
4. handler       - the Python function that does the work
"""

from __future__ import annotations

import ast
import operator
from typing import Any

from pydantic import BaseModel, Field, field_validator


class CalculatorArgs(BaseModel):
    """Pydantic checks calculator arguments before the tool is allowed to run."""

    expression: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Math expression, for example 12 * 7",
    )

    @field_validator("expression")
    @classmethod
    def strip_expression(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("expression cannot be empty")
        return cleaned

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return float(_UNARY_OPS[type(node.op)](_eval_node(node.operand)))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 12:
            raise ValueError("exponent is too large")
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise ValueError("division by zero")
        result = _BIN_OPS[type(node.op)](left, right)
        if abs(result) > 1e12:
            raise ValueError("result is too large")
        return float(result)
    raise ValueError("only numbers and + - * / // % ** ( ) are allowed")


def run_calculator(arguments: dict[str, Any]) -> str:
    expression = str(arguments.get("expression", "")).strip()
    if not expression:
        raise ValueError("expression is required")

    tree = ast.parse(expression, mode="eval")
    result = _eval_node(tree)
    if result.is_integer():
        return str(int(result))
    return str(round(result, 10))


CALCULATOR_TOOL: dict[str, Any] = {
    "name": "calculator",
    "description": (
        "Evaluate a math expression. Use this for arithmetic such as "
        "addition, subtraction, multiplication, division, and powers."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "Math expression, for example 12 * 7",
            }
        },
        "required": ["expression"],
    },
    "args_model": CalculatorArgs,
    "handler": run_calculator,
}
