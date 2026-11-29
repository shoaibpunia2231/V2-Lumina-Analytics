"""
Restricted AST Evaluator for Derived Columns.

Safely evaluates mathematical and string expressions over pandas columns using Python's AST parser.
Strictly disallows:
- Arbitrary function calls (ast.Call)
- Attribute lookups (ast.Attribute)
- Imports or system builtins (__import__, os, sys)
- Statements, assignments, lambdas, or comprehensions

Permits only:
- Column identifiers (ast.Name)
- Numeric and string literals (ast.Constant)
- Whitelisted binary operators: +, -, *, /, %, **
- Whitelisted unary operators: +, -
- Whitelisted comparison operators: ==, !=, <, <=, >, >=
"""
import ast
import operator
from typing import Any, Dict, Set
import numpy as np
import pandas as pd


# Allowed operators mapping
SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


class ExpressionSecurityError(ValueError):
    """Raised when an expression attempts forbidden AST operations."""
    pass


class SafeExpressionEvaluator:
    def __init__(self, df: pd.DataFrame, max_depth: int = 10):
        self.df = df
        self.max_depth = max_depth
        self.referenced_columns: Set[str] = set()

    def validate_and_extract_columns(self, expr_str: str) -> Set[str]:
        """Validates AST syntax and returns all referenced column names."""
        try:
            tree = ast.parse(expr_str.strip(), mode="eval")
        except SyntaxError as e:
            raise ExpressionSecurityError(f"Syntax error in expression: {str(e)}")

        self._check_node(tree.body, depth=0)
        return self.referenced_columns

    def evaluate(self, expr_str: str) -> pd.Series:
        """Evaluates expression over the dataframe and returns a pandas Series."""
        try:
            tree = ast.parse(expr_str.strip(), mode="eval")
        except SyntaxError as e:
            raise ExpressionSecurityError(f"Syntax error in expression: {str(e)}")

        res = self._eval_node(tree.body, depth=0)
        if isinstance(res, (pd.Series, np.ndarray)):
            return pd.Series(res, index=self.df.index)
        elif isinstance(res, (int, float, str, bool)):
            return pd.Series([res] * len(self.df), index=self.df.index)
        return pd.Series(res, index=self.df.index)

    def _check_node(self, node: ast.AST, depth: int) -> None:
        if depth > self.max_depth:
            raise ExpressionSecurityError(f"Expression exceeds maximum nesting depth of {self.max_depth}.")

        if isinstance(node, ast.Expression):
            self._check_node(node.body, depth)

        elif isinstance(node, ast.Constant):
            if not isinstance(node.value, (int, float, str, bool, type(None))):
                raise ExpressionSecurityError(f"Forbidden constant type: {type(node.value)}")

        elif isinstance(node, ast.Name):
            self.referenced_columns.add(node.id)

        elif isinstance(node, ast.BinOp):
            if type(node.op) not in SAFE_OPERATORS:
                raise ExpressionSecurityError(f"Forbidden binary operator: {type(node.op).__name__}")
            self._check_node(node.left, depth + 1)
            self._check_node(node.right, depth + 1)

        elif isinstance(node, ast.UnaryOp):
            if type(node.op) not in SAFE_OPERATORS:
                raise ExpressionSecurityError(f"Forbidden unary operator: {type(node.op).__name__}")
            self._check_node(node.operand, depth + 1)

        elif isinstance(node, ast.Compare):
            self._check_node(node.left, depth + 1)
            for op, comparator in zip(node.ops, node.comparators):
                if type(op) not in SAFE_OPERATORS:
                    raise ExpressionSecurityError(f"Forbidden comparison operator: {type(op).__name__}")
                self._check_node(comparator, depth + 1)

        else:
            raise ExpressionSecurityError(
                f"Forbidden AST syntax element '{type(node).__name__}'. Only basic arithmetic and comparisons allowed."
            )

    def _eval_node(self, node: ast.AST, depth: int) -> Any:
        if depth > self.max_depth:
            raise ExpressionSecurityError("Expression exceeds maximum nesting depth.")

        if isinstance(node, ast.Constant):
            return node.value

        elif isinstance(node, ast.Name):
            col_name = node.id
            if col_name not in self.df.columns:
                raise ValueError(f"Referenced column '{col_name}' does not exist in dataset.")
            return self.df[col_name]

        elif isinstance(node, ast.BinOp):
            left = self._eval_node(node.left, depth + 1)
            right = self._eval_node(node.right, depth + 1)
            op_func = SAFE_OPERATORS.get(type(node.op))
            if op_func is None:
                raise ExpressionSecurityError(f"Unsupported binary operator {type(node.op).__name__}")

            try:
                # Handle division by zero gracefully for numeric Series
                if type(node.op) in (ast.Div, ast.FloorDiv):
                    with np.errstate(divide="ignore", invalid="ignore"):
                        res = op_func(left, right)
                        if isinstance(res, pd.Series):
                            return res.replace([np.inf, -np.inf], np.nan)
                        elif isinstance(res, (int, float)) and np.isinf(res):
                            return np.nan
                        return res
                return op_func(left, right)
            except ZeroDivisionError:
                return np.nan
            except Exception as e:
                raise ValueError(f"Error evaluating operator {type(node.op).__name__}: {str(e)}")

        elif isinstance(node, ast.UnaryOp):
            operand = self._eval_node(node.operand, depth + 1)
            op_func = SAFE_OPERATORS.get(type(node.op))
            if op_func is None:
                raise ExpressionSecurityError(f"Unsupported unary operator {type(node.op).__name__}")
            return op_func(operand)

        elif isinstance(node, ast.Compare):
            left = self._eval_node(node.left, depth + 1)
            result = True
            curr_left = left
            for op, comp_node in zip(node.ops, node.comparators):
                right = self._eval_node(comp_node, depth + 1)
                op_func = SAFE_OPERATORS.get(type(op))
                if op_func is None:
                    raise ExpressionSecurityError(f"Unsupported comparison operator {type(op).__name__}")
                step_res = op_func(curr_left, right)
                result = step_res if result is True else (result & step_res)
                curr_left = right
            return result

        raise ExpressionSecurityError(f"Unsupported node type: {type(node).__name__}")


def evaluate_derived_expression(df: pd.DataFrame, expression: str, max_depth: int = 10) -> pd.Series:
    """Evaluates a safe derived column expression against a DataFrame."""
    evaluator = SafeExpressionEvaluator(df, max_depth=max_depth)
    return evaluator.evaluate(expression)
