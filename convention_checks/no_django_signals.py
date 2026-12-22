from __future__ import annotations

import ast
import tokenize
from collections.abc import Iterator, Sequence

from convention_checks.run_hook import run_hook

# The signal modules, then the signals that are reached without naming one of them.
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
    "django.db.models.base.class_prepared",
    "django.db.models.base.post_init",
    "django.db.models.base.post_save",
    "django.db.models.base.pre_init",
    "django.db.models.base.pre_save",
    "django.utils.autoreload.autoreload_started",
    "django.utils.autoreload.file_changed",
)
# Their ``__all__`` leaves the signals and the packages above them out of ``import *``.
_CLOSED = {"django.db", "django.test"}
_IMPORTERS = {"__import__", "import_module", "import_string"}
_Bound = dict[str, set[str]]


def no_django_signals(argv: Sequence[str] | None = None) -> int:
    """Fail on a module that imports or names one of Django's signals."""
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
    """Each line that lands on a signal; a name keeps every import, so none hides another."""
    bound: _Bound = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _is_signal(alias.name):
                    yield node.lineno, alias.name
                elif alias.asname:
                    bound.setdefault(alias.asname, set()).add(alias.name)
                else:
                    root = alias.name.partition(".")[0]
                    bound.setdefault(root, set()).add(root)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            for alias in node.names:
                name = f"{node.module}.{alias.name}"
                if _is_signal(name):
                    yield node.lineno, name
                elif alias.name == "*":
                    for exported in _exported(node.module or ""):
                        bound.setdefault(exported, set()).add(f"{node.module}.{exported}")
                else:
                    bound.setdefault(alias.asname or alias.name, set()).add(name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) or (
            isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
        ):
            names = _dotted(node, bound)
        elif isinstance(node, ast.Call):
            names = {_imported_by_name(node, _importer(node.func, bound))}
        else:
            continue
        for name in sorted(names):
            if _is_signal(name):
                yield node.lineno, name


def _is_signal(name: str) -> bool:
    return any(name == signal or name.startswith(f"{signal}.") for signal in _SIGNALS)


def _exported(package: str) -> set[str]:
    """The names on the way to a signal that ``import *`` can bring from a package."""
    if package in _CLOSED:
        return set()
    below = (signal.partition(f"{package}.") for signal in _SIGNALS)
    return {name.partition(".")[0] for before, dot, name in below if dot and not before}


def _dotted(node: ast.expr, bound: _Bound) -> set[str]:
    """Every name ``models.signals`` can stand for, from an import or a call of an importer."""
    if isinstance(node, ast.Attribute):
        return {f"{base}.{node.attr}" for base in _dotted(node.value, bound)}
    if isinstance(node, ast.Name):
        return bound.get(node.id, set())
    if isinstance(node, ast.Call):
        importer = _importer(node.func, bound)
        name = _imported_by_name(node, importer)
        has_fromlist = len(node.args) > 3 or "fromlist" in {key.arg for key in node.keywords}
        returns_top = importer == "__import__" and not has_fromlist
        return {name.partition(".")[0] if returns_top else name}
    return set()


def _importer(called: ast.expr, bound: _Bound) -> str:
    """Which importer is called, by its own name or an imported alias, or an empty string."""
    names: set[str] = set()
    if isinstance(called, ast.Attribute):
        names = {called.attr}
    elif isinstance(called, ast.Name):
        targets = bound.get(called.id, set())
        names = {called.id} | {target.rpartition(".")[2] for target in targets}
    return min(names & _IMPORTERS, default="")


def _imported_by_name(call: ast.Call, importer: str) -> str:
    """The module or object an ``import_module("...")`` style call names, or an empty string."""
    if not importer:
        return ""
    keywords = {keyword.arg: keyword.value for keyword in call.keywords}
    first = call.args[0] if call.args else keywords.get("name", keywords.get("dotted_path"))
    name = _text(first)
    if not name.startswith("."):
        return name
    second = call.args[1] if len(call.args) > 1 else keywords.get("package")
    package = _text(second).split(".")
    if importer != "import_module" or package == [""]:
        return ""
    module = name.lstrip(".")
    anchor = package[: len(package) - (len(name) - len(module) - 1)]
    return ".".join([*anchor, module]).rstrip(".")


def _text(node: ast.expr | None) -> str:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""
