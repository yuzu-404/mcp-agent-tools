import ast
import json
import math
import operator

MAX_EXPRESSION_LENGTH = 200
MAX_MAGNITUDE = 10**100
MAX_EXPONENT = 20

BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
}

UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

FUNCTIONS = {
    "abs": abs,
    "sqrt": math.sqrt,
    "floor": math.floor,
    "ceil": math.ceil,
}


def _bounded_number(value: object) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Only real numbers are supported.")
    if not math.isfinite(value) or abs(value) > MAX_MAGNITUDE:
        raise ValueError("Number is outside the supported range.")
    return value


class MathVisitor(ast.NodeVisitor):
    def visit_Expression(self, node: ast.Expression) -> int | float:
        return self.visit(node.body)

    def visit_Constant(self, node: ast.Constant) -> int | float:
        return _bounded_number(node.value)

    def visit_BinOp(self, node: ast.BinOp) -> int | float:
        operation = BINARY_OPERATORS.get(type(node.op))
        if operation is None:
            raise ValueError("Unsupported arithmetic operator.")

        left = self.visit(node.left)
        right = self.visit(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise ValueError("Exponent must be between -20 and 20.")

        return _bounded_number(operation(left, right))

    def visit_UnaryOp(self, node: ast.UnaryOp) -> int | float:
        operation = UNARY_OPERATORS.get(type(node.op))
        if operation is None:
            raise ValueError("Unsupported unary operator.")

        return _bounded_number(operation(self.visit(node.operand)))

    def visit_Call(self, node: ast.Call) -> int | float:
        if (
            not isinstance(node.func, ast.Name)
            or node.func.id not in FUNCTIONS
            or len(node.args) != 1
            or node.keywords
        ):
            raise ValueError("Unsupported function call.")

        function = FUNCTIONS[node.func.id]
        return _bounded_number(function(self.visit(node.args[0])))

    def generic_visit(self, node: ast.AST) -> int | float:
        raise ValueError("Unsupported expression syntax.")


def calculate_expression(expression: str) -> str:
    """Calculate arithmetic using +, -, *, /, **, %, abs, sqrt, floor, or ceil."""
    expression = expression.strip()
    if not 1 <= len(expression) <= MAX_EXPRESSION_LENGTH:
        return json.dumps({"error": "Enter an expression of 1 to 200 characters."})

    try:
        tree = ast.parse(expression, mode="eval")
        result = MathVisitor().visit(tree)
    except (ArithmeticError, SyntaxError, ValueError):
        return json.dumps({"error": "Invalid or unsupported math expression."})

    return json.dumps({"result": result})
