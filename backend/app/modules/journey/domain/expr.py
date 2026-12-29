"""Умови вказівок і мінімумів: маленька безпечна мова поверх фактів.

Умову пише той, хто править шаблон кроку, а не програміст. Тому дозволено лише порівняння, логіку
й арифметику. Невідомий факт робить порівняння хибним: немає даних, немає й вказівки.
"""
import ast
import operator
from functools import lru_cache

_COMPARE = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
            ast.Eq: operator.eq, ast.NotEq: operator.ne}
_MATH = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_ALLOWED = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub, ast.Compare, ast.Is, ast.IsNot,
            ast.Name, ast.Load, ast.Constant, ast.BinOp, ast.Call, *_COMPARE, *_MATH)


@lru_cache
def parse(text: str) -> ast.expr:
    tree = ast.parse(text, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            raise ValueError(f"У виразі «{text}» не можна вживати {type(node).__name__}")
        if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id == "abs" and len(node.args) == 1):
            raise ValueError(f"У виразі «{text}» дозволена лише функція abs")
    return tree.body


def names(text: str) -> set[str]:
    return {n.id for n in ast.walk(parse(text)) if isinstance(n, ast.Name)} - {"abs"}


def _value(node: ast.expr, facts: dict):
    match node:
        case ast.Constant(value=v):
            return v
        case ast.Name(id=name):
            return facts.get(name)
        case ast.UnaryOp(op=ast.Not(), operand=x):
            return not _value(x, facts)
        case ast.UnaryOp(operand=x):
            v = _value(x, facts)
            return None if v is None else -v
        case ast.BoolOp(op=op, values=values):
            if isinstance(op, ast.And):
                return all(bool(_value(v, facts)) for v in values)
            return any(bool(_value(v, facts)) for v in values)
        case ast.BinOp(left=a, op=op, right=b):
            x, y = _value(a, facts), _value(b, facts)
            if x is None or y is None or (isinstance(op, ast.Div) and not y):
                return None
            return _MATH[type(op)](x, y)
        case ast.Call(args=[x]):
            v = _value(x, facts)
            return None if v is None else abs(v)
        case ast.Compare(left=left, ops=ops, comparators=rest):
            x = _value(left, facts)
            for op, node_b in zip(ops, rest):
                y = _value(node_b, facts)
                if isinstance(op, (ast.Is, ast.IsNot)):
                    ok = (x is y) == isinstance(op, ast.Is)
                else:
                    ok = x is not None and y is not None and _COMPARE[type(op)](x, y)
                if not ok:
                    return False
                x = y
            return True
    raise ValueError(f"Невідомий вузол {type(node).__name__}")


def true(text: str | None, facts: dict) -> bool:
    return bool(text) and bool(_value(parse(text), facts))
