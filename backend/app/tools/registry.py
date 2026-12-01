import ast
import operator
from datetime import datetime, timezone
from typing import Any, Callable


def get_time(arguments: dict[str, Any]) -> dict[str, str]:
    return {"timezone": "UTC", "iso_time": datetime.now(timezone.utc).isoformat()}


_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Pow: operator.pow, ast.Mod: operator.mod,
}


def calculate(arguments: dict[str, Any]) -> dict[str, float | str]:
    expression = str(arguments.get("expression", "")).strip()
    if not expression or len(expression) > 200:
        raise ValueError("expression 长度必须为 1-200")

    def evaluate(node: ast.AST) -> float:
        if isinstance(node, ast.Expression): return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)): return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand); return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10: raise ValueError("指数过大")
            return _OPS[type(node.op)](left, right)
        raise ValueError("只支持数字、括号和 + - * / % ** 运算")

    value = evaluate(ast.parse(expression, mode="eval"))
    return {"expression": expression, "result": value}


TOOLS: dict[str, dict[str, Any]] = {
    "time_query": {"description": "查询当前 UTC 时间", "schema": {"type": "object", "properties": {}}, "handler": get_time},
    "calculator": {"description": "执行安全数学计算，不支持代码或函数调用", "schema": {"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]}, "handler": calculate},
}


def list_tools() -> list[dict[str, Any]]:
    return [{"name": name, "description": item["description"], "schema": item["schema"]} for name, item in TOOLS.items()]


def execute_tool(name: str, arguments: dict[str, Any]) -> Any:
    if name not in TOOLS:
        raise ValueError("工具未注册或无权使用")
    return TOOLS[name]["handler"](arguments)
