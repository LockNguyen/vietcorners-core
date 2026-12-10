"""
What it does:   Fails if any module of the gateway could block the event loop: importing `requests`, calling
                `time.sleep`, or using the blocking `httpx.get/post/Client`.
Concept:        Read every module's syntax tree and look for those names.
Why this design: services/CLAUDE.md says a blocking client in an async route is a bug and a test catches it.
                Reading the code is cheaper and more certain than timing it.
Inputs/Outputs: pytest.
Common pitfalls: Add a new blocking name to BLOCKING_CALLS when one is found, so it cannot come back.
"""

import ast
from pathlib import Path

SERVICE_FOLDER = Path(__file__).resolve().parent.parent
BLOCKING_CALLS = {"time.sleep", "httpx.get", "httpx.post", "httpx.request", "httpx.Client", "httpx.stream"}
BLOCKING_IMPORTS = {"requests", "urllib3"}


def source_files() -> list[Path]:
    return [path for path in SERVICE_FOLDER.glob("*.py") if path.name != "conftest.py"]


def dotted_name(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return f"{dotted_name(node.value)}.{node.attr}"
    if isinstance(node, ast.Name):
        return node.id
    return ""


def test_there_are_modules_to_check():
    assert len(source_files()) >= 10


def test_no_module_imports_a_blocking_client():
    for path in source_files():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported = {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported = {(node.module or "").split(".")[0]}
            else:
                continue
            assert not imported & BLOCKING_IMPORTS, f"{path.name} imports a blocking client"


def test_no_module_calls_a_blocking_function():
    for path in source_files():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                assert dotted_name(node.func) not in BLOCKING_CALLS, f"{path.name} calls {dotted_name(node.func)}"
