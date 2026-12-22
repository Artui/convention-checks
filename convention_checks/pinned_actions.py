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
_PROPERTIES = r"(?:[&!]\S+ +)*"
_QUOTED = r"(?<!\w)\"(?:\\.|[^\"\\])*\"|(?<!\w)'(?:''|[^'])*'"
_COMMENT = r"(?:^|\s)#.*"
_MAPPING_KEY = r"(?:\"(?:\\.|[^\"\\])*\"|'[^']*'|(?!- )[^\s:#\"'](?:[^:#]|(?<!\s)#)*) *:\s+"
_BLOCK = re.compile(
    _ITEM + rf"(?P<key>{_MAPPING_KEY})?" + _PROPERTIES + r"[|>][-+\d]*\s*(?:\s#.*)?$"
)
# Where a value that may hold quoted text starts: with a quote, or a flow of them.
_QUOTABLE = re.compile(_ITEM + rf"(?:{_MAPPING_KEY})?" + _PROPERTIES + r"(?=[\"'\[{])")
_OPEN = re.compile(rf"{_QUOTED}|{_COMMENT}|(?<!\w)(?P<open>[\"'])")
_CLOSE = {'"': re.compile(r"(?:\\.|[^\"\\])*\""), "'": re.compile(r"(?:''|[^'])*'(?!')")}
# A key and one closed quoted text, the only place on a line where what looks like a key is text.
_WHOLE_KEY = r"(?:\"(?:\\.|[^\"\\])*\"|'(?:''|[^'])*'|(?!- )[\w.-][\w. -]*) *:\s+"
_TEXT = re.compile(_ITEM + _WHOLE_KEY + _PROPERTIES + rf"(?P<text>{_QUOTED})\s*(?:\s#.*)?")
# Quoted text and comments come after the flow key, so they are consumed instead of searched.
_FLOW = re.compile(rf"(?P<uses>[\[{{,]\s*(?P<quote>[\"']?)uses(?P=quote)\s*:)|{_QUOTED}|{_COMMENT}")
# Where a mapping key can begin: the start of a line or list item, or inside a flow.
_KEY = r"(?:^ *(?:- +)*|[\[{,]\s*)"
_EXPLICIT = re.compile(_KEY + r"\? +" + _PROPERTIES + r"([\"']?)uses\1 *(?:[:,}\]#]|$)")
_LETTERS = "".join(rf"(?:{letter}|\\(?:x|u00|U000000){ord(letter):x})" for letter in "uses")
_ESCAPED = re.compile(_KEY + r"(?:\? +)?" + _PROPERTIES + rf"\"(?=[^\"]*\\){_LETTERS}\" *(?::|$)")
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
    quote: str | None = None
    action = Path(file).name in ("action.yml", "action.yaml")
    for number, line in enumerate(Path(file).read_text(encoding="utf-8").splitlines(), 1):
        if block is not None and (not line.strip() or _indent(line) > block):
            continue
        # An open quote only stops a block from opening: hiding a step on it would be a guess.
        block = None if quote else _block_indent(line)
        closed = _CLOSE[quote].match(line) if quote else None
        text = None if quote else _TEXT.fullmatch(line)
        end = text.start("text") if text else len(line)
        quote = _open_quote(line, quote)
        if line.lstrip().startswith("#") and not closed:
            continue
        uses = _USES.match(line)
        image = _IMAGE.search(line) if action else None
        problem = None
        if uses:
            problem = _problem(uses["rest"])
        elif _in_flow(line, closed.end() if closed else 0) or _disguised(line, end):
            problem = _problem("")
        elif image and image.start() < end:
            problem = _image_problem(image["reference"])
        if problem:
            yield number, problem


def _in_flow(line: str, closed: int) -> bool:
    """A ``uses`` key in a flow, read from the line's start and from where a quote closed."""
    return any(match["uses"] for start in {0, closed} for match in _FLOW.finditer(line, start))


def _disguised(line: str, end: int) -> bool:
    """A ``uses`` key written as ``? uses`` or with escapes, before the line's quoted text."""
    found = (pattern.search(line) for pattern in (_EXPLICIT, _ESCAPED))
    return any(match and match.start() < end for match in found)


def _open_quote(line: str, quote: str | None) -> str | None:
    """The quote still open where this line ends, given the one open where it starts."""
    start = _CLOSE[quote].match(line) if quote else _QUOTABLE.match(line)
    if not start:
        return quote
    return next(
        (match["open"] for match in _OPEN.finditer(line, start.end()) if match["open"]), None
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
