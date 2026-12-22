from __future__ import annotations

import ast
import keyword
import re
import tokenize
from collections.abc import Iterator, Sequence
from pathlib import Path

from convention_checks.run_hook import run_hook

_EXEMPT_FILES = {"__init__.py", "utils.py"}
_EXEMPT_DIRECTORIES = {"migrations", "templatetags"}
_ONE_OFF_NAMES = {"__main__.py", "apps.py", "conf.py", "manage.py", "settings.py"}
_TEST_FILE = re.compile(r"(conftest|tests|test_.*|.*_test)\.py")
_WORD_START = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z]{2})(?=[A-Z][a-z])")


def one_export(argv: Sequence[str] | None = None) -> int:
    """Fail on a second public top-level class or function, or a file not named for its only one."""
    summary = "One public top-level class or function per module, which is named for it."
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
        return
    for name, line in exports.items():
        if not _is_named_for(path, name):
            stem = _WORD_START.sub("_", name).lower()
            expected = f"{stem}_.py" if keyword.iskeyword(stem) else f"{stem}.py"
            yield (
                line,
                f"{name} is the only public class or function here, so name the file {expected} "
                "(its underscores may differ), or rename the export; if this import path has to "
                f"stay, make it a package that re-exports {name} from {expected}, or keep the file "
                f"with --exempt={file} in the hook's args and the reason beside it",
            )


def _is_named_for(path: Path, name: str) -> bool:
    """Whether the file has the export's name in snake_case, or one that is not its to choose."""
    if path.name in _ONE_OFF_NAMES or _TEST_FILE.fullmatch(path.name):
        return True
    if path.parts[-3:-1] == ("management", "commands"):
        return True
    return path.stem.replace("_", "") == name.replace("_", "").lower()


def _public(node: ast.AST) -> Iterator[tuple[str, int]]:
    """Public definitions at import time, through ``if``, ``try`` and ``with`` blocks."""
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            yield from _public(child)
        elif not child.name.startswith("_"):
            yield child.name, child.lineno
