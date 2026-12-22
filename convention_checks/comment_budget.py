from __future__ import annotations

import ast
import io
import re
import tokenize
from collections.abc import Iterator, Sequence
from pathlib import Path

from convention_checks.rendered_docstrings import RenderedDocstrings
from convention_checks.run_hook import run_hook

_CODES = r"(?::\s*[A-Z]+\d+(?:[, ]+[A-Z]+\d+)*)?"
_RULES = r"\[[^\]]*\]"
# Only the forms a tool reads, each with a reason opened by punctuation: anything else is prose.
_DIRECTIVE = re.compile(
    r"#\s*(?:pragma:.*|(?:"
    rf"noqa{_CODES}"
    rf"|(?:type|ty):\s*ignore(?:{_RULES})?"
    r"|fmt:\s*(?:off|on|skip)"
    r"|isort:\s*(?:skip_file|skip|off|on|split|assignments|unique-list|unique-tuple|list|dict|set"
    r"|tuple|dont-add-imports?(?::.*)?)"
    rf"|ruff:\s*(?:noqa{_CODES}|isort:\s*\w+|(?:disable|enable|ignore|file-ignore){_RULES})"
    r"|v\d+(?:\.\d+)+(?:-[\w.]+)?"
    r"|--8<--(?:\s+(?:\[[^\]]*\]|\"[^\"]*\"|'[^']*'))?"
    r")(?:\s+[-\u2013\u2014(#].*)?\s*)"
)
_CODING = re.compile(r"#.*-\*-.*coding[:=]\s*[-\w.]+.*-\*-\s*")
_SKIPPED_DIRECTORIES = {"migrations", ".venv"}
_CLASS_BUDGET = 3
_FUNCTION_BUDGET = 1
_Definition = ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef


def comment_budget(argv: Sequence[str] | None = None) -> int:
    """Fail on a module, class or function with more comment lines than its budget."""
    rendered: dict[Path, RenderedDocstrings] = {}

    def check(file: str) -> Iterator[tuple[int, str]]:
        if _SKIPPED_DIRECTORIES & set(Path(file).parts):
            return
        path = Path(file).resolve()
        root = next((parent for parent in path.parents if (parent / "mkdocs.yml").exists()), None)
        if root is None:
            yield from _check(path, None, "")
            return
        if root not in rendered:
            rendered[root] = RenderedDocstrings(root)
        parts = path.relative_to(root).with_suffix("").parts
        module = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        yield from _check(path, rendered[root], module)

    summary = "Comments and docstrings stay within a budget: module 0, class 3, function 1."
    return run_hook("comment-budget", summary, check, argv)


def _check(
    path: Path, rendered: RenderedDocstrings | None, module: str
) -> Iterator[tuple[int, str]]:
    with tokenize.open(path) as handle:
        source = handle.read()
    tree = ast.parse(source)
    comments = [
        token.start[0]
        for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type == tokenize.COMMENT and not _is_directive(token)
    ]

    def shown(name: str) -> bool:
        return rendered is not None and rendered.shows(name)

    code = next((node.lineno for node in tree.body if not _is_text(node)), None)
    header = {line for line in comments if code is None or line < code}
    if not shown(module):
        header |= _docstring(tree)
    if header:
        yield (
            1,
            f"module header of {len(header)} comment or docstring lines, and the budget is 0: "
            "delete it, or keep one line on the definition it explains",
        )

    definitions = _definitions(tree)
    first_lines = {node: _first_line(node, set(comments)) for node in definitions}
    owned = {
        node: set() if name and shown(f"{module}.{name}") else _docstring(node)
        for node, name in definitions.items()
    }
    for line in comments:
        around = [
            node for node in definitions if first_lines[node] <= line <= (node.end_lineno or 0)
        ]
        if around:
            owned[max(around, key=first_lines.__getitem__)].add(line)
    for node, lines in owned.items():
        is_class = isinstance(node, ast.ClassDef)
        budget = _CLASS_BUDGET if is_class else _FUNCTION_BUDGET
        if len(lines) > budget:
            yield (
                node.lineno,
                f"{'class' if is_class else 'function'} {node.name} has {len(lines)} comment and "
                f"docstring lines, and the budget is {budget}: keep the reason the code cannot "
                "show and delete the rest, without moving it elsewhere",
            )


def _is_directive(token: tokenize.TokenInfo) -> bool:
    """A shebang and a coding line are read only at the very top of a file."""
    line, column = token.start
    if column == 0 and line == 1 and token.string.startswith("#!"):
        return True
    if column == 0 and line <= 2 and _CODING.fullmatch(token.string):
        return True
    return bool(_DIRECTIVE.fullmatch(token.string))


def _is_text(node: ast.stmt) -> bool:
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _docstring(node: ast.Module | _Definition) -> set[int]:
    """The lines a docstring takes, delimiters and blank lines included."""
    if node.body and _is_text(node.body[0]):
        return set(range(node.body[0].lineno, (node.body[0].end_lineno or 0) + 1))
    return set()


def _definitions(node: ast.AST, prefix: str | None = "") -> dict[_Definition, str | None]:
    """Every class and function, outer first, with its dotted name unless a function holds it."""
    found: dict[_Definition, str | None] = {}
    for child in ast.iter_child_nodes(node):
        if isinstance(child, _Definition):
            name = None if prefix is None else prefix + child.name
            found[child] = name
            inner = f"{name}." if name and isinstance(child, ast.ClassDef) else None
            found |= _definitions(child, inner)
        else:
            found |= _definitions(child, prefix)
    return found


def _first_line(node: _Definition, comments: set[int]) -> int:
    """Where a definition starts, with its decorators and the comments directly above."""
    line = min([decorator.lineno for decorator in node.decorator_list] + [node.lineno])
    while line - 1 in comments:
        line -= 1
    return line
