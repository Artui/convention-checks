from __future__ import annotations

import ast
import re
import tokenize
from pathlib import Path

_DIRECTIVE = re.compile(r"^:::\s+([\w.]+)\s*$")
# On a line of its own or inside ``options: {}``, with every false of YAML 1.1, which mkdocs reads.
_MEMBERS = re.compile(
    r"\s+(?:options:\s*\{(?:.*,)?\s*)?(?P<quote>[\"']?)members(?P=quote):\s*"
    r"(?P<listed>\[[^\]]*\]|false|False|FALSE|no|No|NO|off|Off|OFF)?\s*(?:[,}].*)?(?:\s#.*)?$"
)
_MEMBER = re.compile(r"\s+-\s+\w+")
_MAX_REEXPORTS = 8


class RenderedDocstrings:
    """What a project's ``:::`` pages render, by dotted name, re-exports followed."""

    def __init__(self, root: Path) -> None:
        self._root = root
        named: dict[str, set[str] | None] = {}
        for page in (root / "docs").rglob("*.md"):
            lines = page.read_text(encoding="utf-8").splitlines()
            for index, line in enumerate(lines):
                directive = _DIRECTIVE.match(line)
                if directive:
                    named[directive[1]] = _members(lines, index + 1)
        self._members = {self._defined_at(name): members for name, members in named.items()}

    def shows(self, dotted: str) -> bool:
        """Whether a page renders this object, itself or as a listed public member."""
        if dotted in self._members:
            return True
        parts = dotted.split(".")
        for split in range(len(parts) - 1, 0, -1):
            owner, rest = ".".join(parts[:split]), parts[split:]
            if owner in self._members:
                listed = self._members[owner]
                if any(part.startswith("_") for part in rest):
                    return False
                return listed is None or rest[0] in listed
        return False

    def _defined_at(self, dotted: str, depth: int = 0) -> str:
        """The name where the object is defined, following ``from x import y``."""
        parts = dotted.split(".")
        for split in range(len(parts) - 1, 0, -1):
            module, rest = ".".join(parts[:split]), parts[split:]
            file = self._module_file(module)
            if file is not None:
                break
        else:
            return dotted
        try:
            with tokenize.open(file) as handle:
                tree = ast.parse(handle.read())
        except (SyntaxError, ValueError):
            return dotted
        if depth > _MAX_REEXPORTS or any(
            isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == rest[0]
            for node in tree.body
        ):
            return dotted
        package = module if file.name == "__init__.py" else module.rpartition(".")[0]
        for node in tree.body:
            if not isinstance(node, ast.ImportFrom):
                continue
            for alias in node.names:
                if (alias.asname or alias.name) == rest[0]:
                    source = _absolute(node, package)
                    return self._defined_at(".".join([source, alias.name, *rest[1:]]), depth + 1)
        return dotted

    def _module_file(self, module: str) -> Path | None:
        base = self._root.joinpath(*module.split("."))
        for file in (base.with_suffix(".py"), base / "__init__.py"):
            if file.exists():
                return file
        return None


def _members(lines: list[str], start: int) -> set[str] | None:
    """The members a directive limits itself to, ``false`` being none, or None for all."""
    members: set[str] | None = None
    for index in range(start, len(lines)):
        line = lines[index]
        if line.strip() and not line.startswith(" "):
            break
        option = _MEMBERS.match(line)
        if option:
            listed = option["listed"] or ""
            members = set(re.findall(r"\w+", listed)) if listed.startswith("[") else set()
            for item in lines[index + 1 :]:
                if not _MEMBER.match(item):
                    break
                members.add(item.split("-", 1)[1].strip())
    return members


def _absolute(node: ast.ImportFrom, package: str) -> str:
    """The module an import names, a relative one resolved against its package."""
    if not node.level:
        return node.module or ""
    parts = package.split(".")
    anchor = parts[: len(parts) - (node.level - 1)]
    return ".".join([*anchor, node.module] if node.module else anchor)
