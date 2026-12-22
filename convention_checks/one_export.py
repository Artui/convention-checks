from __future__ import annotations

import ast
import tokenize
from collections.abc import Iterator, Sequence
from pathlib import Path

from convention_checks.run_hook import run_hook

_EXEMPT_FILES = {"__init__.py", "utils.py"}
_EXEMPT_DIRECTORIES = {"migrations", "templatetags"}


def one_export(argv: Sequence[str] | None = None) -> int:
    """Fail on a module that defines more than one public top-level class or function."""
    summary = "One public top-level class or function per module."
    return run_hook("one-export", summary, _check, argv, exemptible=True)


def _check(file: str) -> Iterator[tuple[int, str]]:
    path = Path(file)
    if path.name in _EXEMPT_FILES or _EXEMPT_DIRECTORIES & set(path.parts[:-1]):
        return
    with tokenize.open(file) as handle:
        tree = ast.parse(handle.read())
    exports: dict[str, int] = {}
    for name, line in _public(tree):
        exports.setdefault(name, line)
    if len(exports) > 1:
        listed = ", ".join(f"{name} (line {line})" for name, line in exports.items())
        yield (
            list(exports.values())[1],
            f"{len(exports)} exports in one file: {listed}; move each to a module of its own, or "
            "prefix what only this file uses with an underscore. If the import path is documented, "
            f"keep it with --exempt={file} in the hook's args and the reason beside it",
        )


def _public(node: ast.AST) -> Iterator[tuple[str, int]]:
    """Public definitions at import time, through ``if``, ``try`` and ``with`` blocks."""
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            yield from _public(child)
        elif not child.name.startswith("_"):
            yield child.name, child.lineno
