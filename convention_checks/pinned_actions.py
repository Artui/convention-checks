from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from pathlib import Path

from convention_checks.run_hook import run_hook

_ITEM = r"^(?P<item> *(?:- +)*)(?:[&!]\S+ +)*"
_USES = re.compile(_ITEM + r"(?P<quote>[\"']?)uses(?P=quote) *:(?P<rest>\s.*|)$")
_VALUE = re.compile(
    r"\s+(?:\"(?P<double>[^\"]*)\"|'(?P<single>[^']*)'|(?P<plain>[^\s\"'&*!|>{\[#]\S*))"
    r"(?:\s+(?P<comment>#.*?))?\s*"
)
# Quoted text and comments come after the flow key, so they are consumed instead of searched.
_FLOW = re.compile(
    r"(?P<uses>[\[{,]\s*(?P<quote>[\"']?)uses(?P=quote)\s*:)"
    r"|(?<!\w)\"(?:\\.|[^\"\\])*\"|(?<!\w)'(?:''|[^'])*'|(?:^|\s)#.*"
)
_BLOCK = re.compile(
    _ITEM + r"(?P<key>(?:\"[^\"]*\"|'[^']*'|[^\s:#\"'][^:]*) *:\s+)?"
    r"(?:[&!]\S+ +)*[|>][-+\d]*\s*(?:\s#.*)?$"
)
# Where a mapping key can begin: the start of a line or list item, or inside a flow.
_KEY = r"(?:^ *(?:- +)*|[\[{,]\s*)"
_PROPERTIES = r"(?:[&!]\S+ +)*"
_EXPLICIT = re.compile(_KEY + r"\? +" + _PROPERTIES + r"([\"']?)uses\1 *(?:[:,}\]#]|$)")
_ESCAPED = re.compile(_KEY + r"(?:\? +)?" + _PROPERTIES + r"\"(?P<key>[^\"]*\\[^\"]*)\" *(?::|$)")
_IMAGE = re.compile(
    _KEY + r"([\"']?)image\1 *:\s+" + _PROPERTIES + r"[\"']?(?P<reference>docker://[^\s\"',\]}]*)"
)
_PINNED = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}")
_DIGEST = re.compile(r"docker://\S+@sha256:[0-9a-f]{64}")
_VERSION = re.compile(r"#\s*v\d+\.\d+\.\d+(?:-[\w.-]+)?")


def pinned_actions(argv: Sequence[str] | None = None) -> int:
    """Fail on a ``uses:`` that is not a commit SHA with its version in a comment."""
    summary = "Every action is pinned to a commit SHA with a version comment."
    return run_hook("pinned-actions", summary, _check, argv)


def _check(file: str) -> Iterator[tuple[int, str]]:
    block: int | None = None
    action = Path(file).name in ("action.yml", "action.yaml")
    for number, line in enumerate(Path(file).read_text(encoding="utf-8").splitlines(), 1):
        if block is not None and (not line.strip() or _indent(line) > block):
            continue
        block = _block_indent(line)
        if line.lstrip().startswith("#"):
            continue
        uses = _USES.match(line)
        image = _IMAGE.search(line) if action else None
        problem = None
        if uses:
            problem = _problem(uses["rest"])
        elif any(match["uses"] for match in _FLOW.finditer(line)) or _disguised(line):
            problem = _problem("")
        elif image:
            problem = _image_problem(image["reference"])
        if problem:
            yield number, problem


def _disguised(line: str) -> bool:
    """A ``uses`` key written as ``? uses`` or with escapes."""
    return bool(_EXPLICIT.search(line)) or any(
        match["key"].encode("ascii", "backslashreplace").decode("unicode_escape") == "uses"
        for match in _ESCAPED.finditer(line)
    )


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _block_indent(line: str) -> int | None:
    """The column a block scalar opened on this line must stay right of, or None."""
    opened = _BLOCK.match(line)
    if not opened:
        return None
    item = opened["item"]
    return len(item) if opened["key"] or "-" not in item else item.rindex("-")


def _problem(rest: str) -> str | None:
    value = _VALUE.fullmatch(rest)
    if not value:
        return (
            "this uses: cannot be read; write it on a line of its own, as "
            "'uses: owner/repo@<commit SHA> # vX.Y.Z'"
        )
    reference = value["double"] or value["single"] or value["plain"] or ""
    if reference.startswith("./"):
        return None
    if reference.startswith("docker://"):
        return _image_problem(reference)
    action = reference.partition("@")[0]
    if not _PINNED.fullmatch(reference):
        return (
            f"'{reference}' is not a commit SHA, and a tag or branch can be moved to other code; "
            f"write 'uses: {action}@<40-hex commit SHA> # vX.Y.Z' with the commit of that release"
        )
    if not _VERSION.fullmatch(value["comment"] or ""):
        return (
            f"{action} is pinned without its full version, which Dependabot reads to update it; "
            "end the line with '# vX.Y.Z', the release this SHA is"
        )
    return None


def _image_problem(reference: str) -> str | None:
    if _DIGEST.fullmatch(reference):
        return None
    return (
        f"{reference} names an image that can be replaced under it; pin the digest, as "
        "'docker://image@sha256:<digest>'"
    )
