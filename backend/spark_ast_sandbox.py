"""AST safety sandbox for validating self-forged or evolved Python code (adapted from Brahma-Ai-Evo)."""

from __future__ import annotations

import ast
from dataclasses import dataclass

BLOCKED_MODULES = frozenset({
    "subprocess",
    "ctypes",
    "socket",
    "shutil",
    "multiprocessing",
    "pty",
    "webbrowser",
})

BLOCKED_CALLS = frozenset({
    "eval",
    "exec",
    "compile",
    "__import__",
    "breakpoint",
})

BLOCKED_ATTRS = frozenset({
    ("os", "system"),
    ("os", "popen"),
    ("os", "spawn"),
    ("os", "remove"),
    ("os", "unlink"),
    ("os", "rmdir"),
    ("shutil", "rmtree"),
})


@dataclass(frozen=True)
class SandboxResult:
    safe: bool
    reasons: tuple[str, ...] = ()


def validate_python_ast(source: str) -> SandboxResult:
    """Parse Python source and reject disallowed imports, calls, or OS mutations."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return SandboxResult(safe=False, reasons=(f"SyntaxError: {exc.msg}",))

    reasons: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in BLOCKED_MODULES:
                    reasons.append(f"Blocked import: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if mod in BLOCKED_MODULES:
                reasons.append(f"Blocked import-from: {node.module}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in BLOCKED_CALLS:
                reasons.append(f"Blocked call: {node.func.id}()")
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                pair = (node.func.value.id, node.func.attr)
                if pair in BLOCKED_ATTRS:
                    reasons.append(f"Blocked attribute call: {pair[0]}.{pair[1]}()")

    return SandboxResult(safe=len(reasons) == 0, reasons=tuple(reasons))
