
import ast
from pathlib import Path
from types import SimpleNamespace

def load(name):
    return ast.parse(
        (Path("backend") / name).read_bytes()
    )

def test_learning_dispatch():
    for name, expected in (("server.py", 2), ("spark.py", 1)):
        conditions = []

        for node in ast.walk(load(name)):
            if not isinstance(node, ast.If):
                continue
            for item in ast.walk(node.test):
                if isinstance(item, ast.Set):
                    values = {
                        v.value for v in item.elts
                        if isinstance(v, ast.Constant)
                    }
                    if {"opencode_select", "opencode_status"} <= values:
                        if "command" in ast.unparse(node.test):
                            conditions.append(node.test)

        assert len(conditions) == expected

        for condition in conditions:
            code = compile(ast.Expression(condition), name, "eval")
            for action, allowed in (
                ("learning_status", True),
                ("learning_activate", False)
            ):
                value = bool(eval(code, {}, {
                    "command": {"action": action, "payload": {}},
                    "arguments": {},
                    "self": SimpleNamespace(on_workspace_action=True)
                }))
                if "not in" in ast.unparse(condition):
                    value = not value
                assert value == allowed

def test_dispatch_precedence():
    gates = [
        n.test for n in ast.walk(load("server.py"))
        if isinstance(n, ast.If)
        and "engineering_action is not None" in ast.unparse(n.test)
        and "learning_status" in ast.unparse(n.test)
    ]

    assert len(gates) == 1
    code = compile(ast.Expression(gates[0]), "server.py", "eval")

    assert not eval(code, {}, {
        "engineering_action": "evolution_status",
        "command": {"action": "learning_status"}
    })

    assert eval(code, {}, {
        "engineering_action": "other_action",
        "command": None
    })
