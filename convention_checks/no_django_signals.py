from __future__ import annotations

import ast
import tokenize
from collections.abc import Iterator, Sequence

from convention_checks.run_hook import run_hook

# The last three are the names ``django.contrib.auth`` re-exports from its signals module.
_SIGNALS = (
    "django.contrib.auth.signals",
    "django.core.signals",
    "django.db.backends.signals",
    "django.db.models.signals",
    "django.dispatch",
    "django.test.signals",
    "django.contrib.auth.user_logged_in",
    "django.contrib.auth.user_logged_out",
    "django.contrib.auth.user_login_failed",
)
_IMPORTERS = {"__import__", "import_module", "import_string"}


def no_django_signals(argv: Sequence[str] | None = None) -> int:
    """Fail on a module that reaches Django's signals, however it imports them."""
    summary = "No Django signals in package code."
    return run_hook("no-django-signals", summary, _check, argv, exemptible=True)


def _check(file: str) -> Iterator[tuple[int, str]]:
    with tokenize.open(file) as handle:
        tree = ast.parse(handle.read())
    found: dict[int, str] = {}
    for line, name in _reached(tree):
        found.setdefault(line, name)
    for line, name in sorted(found.items()):
        yield (
            line,
            f"uses {name}: package code does not use Django signals. Do the work on the write "
            "path instead (the method, the manager or an explicit call). If nothing else can see "
            f"the write, keep it with --exempt={file} in the hook's args and the reason beside it",
        )


def _reached(tree: ast.Module) -> Iterator[tuple[int, str]]:
    """Each line and dotted name that lands on a signal module."""
    bound: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _is_signal(alias.name):
                    yield node.lineno, alias.name
                elif alias.asname:
                    bound[alias.asname] = alias.name
                else:
                    root = alias.name.partition(".")[0]
                    bound[root] = root
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            for alias in node.names:
                name = f"{node.module}.{alias.name}"
                if _is_signal(name):
                    yield node.lineno, name
                else:
                    bound[alias.asname or alias.name] = name
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            name = _dotted(node, bound)
        elif isinstance(node, ast.Call):
            name = _imported_by_name(node)
        else:
            continue
        if _is_signal(name):
            yield node.lineno, name


def _is_signal(name: str) -> bool:
    return any(name == signal or name.startswith(f"{signal}.") for signal in _SIGNALS)


def _dotted(node: ast.expr, bound: dict[str, str]) -> str:
    """``models.signals`` as ``django.db.models.signals``; an unknown root leaves a leading dot."""
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value, bound)}.{node.attr}"
    return bound.get(node.id, "") if isinstance(node, ast.Name) else ""


def _imported_by_name(call: ast.Call) -> str:
    """The module or object an ``import_module("...")`` style call names, or an empty string."""
    called = call.func.attr if isinstance(call.func, ast.Attribute) else None
    called = call.func.id if isinstance(call.func, ast.Name) else called
    if called in _IMPORTERS and call.args and isinstance(call.args[0], ast.Constant):
        return str(call.args[0].value)
    return ""
