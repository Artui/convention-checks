from __future__ import annotations

import re
import subprocess
from collections.abc import Iterator, Sequence
from pathlib import Path

from convention_checks.run_hook import run_hook

_VERSION = re.compile(r"^## \[(?P<name>[^\]]+)\]")
_MODULE_TAG = re.compile(r"`[a-z0-9][a-z0-9_/-]*/v[0-9]+\.[0-9]+\.[0-9]+`")
_Block = tuple[str, int, list[tuple[int, str]]]


def check_changelog(argv: Sequence[str] | None = None) -> int:
    """Fail on a CHANGELOG that a merge or a rebase has rearranged without a conflict."""
    summary = "No repeated version, section or entry, and no entries lost from [Unreleased]."
    return run_hook("check-changelog", summary, _check, argv)


def _check(file: str) -> Iterator[tuple[int, str]]:
    text = Path(file).read_text(encoding="utf-8")
    blocks = _blocks(text)
    versions: dict[str, int] = {}
    entries: dict[str, tuple[str, int]] = {}
    for name, start, body in blocks:
        if name in versions:
            yield (
                start,
                f"'## [{name}]' is already the heading on line {versions[name]}: a merge put a "
                "released heading above unreleased work, which now claims a published version. "
                "Move that work back under [Unreleased] and keep one heading",
            )
        versions.setdefault(name, start)
        sections: dict[str, int] = {}
        for number, line in body:
            if not line.startswith("### "):
                continue
            if line in sections:
                yield (
                    number,
                    f"'{line}' is already a section of [{name}], on line {sections[line]}: two "
                    "branches each added one. Merge them, keeping the entry order",
                )
            else:
                sections[line] = number
        for number, entry in _entries(body):
            if entry in entries:
                other, line = entries[entry]
                yield (
                    number,
                    f"this entry of [{name}] is also in [{other}], on line {line}, byte for byte: "
                    f"{entry.splitlines()[0][:70]}... Delete the copy in the unreleased section",
                )
            else:
                entries[entry] = (name, number)
    yield from _emptied(file, text, blocks)


def _blocks(text: str) -> list[_Block]:
    """Each version heading with its line number and the numbered lines under it."""
    blocks: list[_Block] = []
    for number, line in enumerate(text.split("\n"), 1):
        heading = _VERSION.match(line)
        if heading:
            blocks.append((heading["name"], number, []))
        elif blocks:
            blocks[-1][2].append((number, line))
    return blocks


def _entries(body: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Whole entries, since two may open with the same sentence and still differ."""
    found: list[tuple[int, str]] = []
    for number, line in body:
        if line.startswith("- "):
            found.append((number, line))
        elif found and line.startswith(("  ", "\t")):
            start, entry = found[-1]
            found[-1] = (start, f"{entry}\n{line}")
    return found


def _emptied(file: str, text: str, blocks: list[_Block]) -> Iterator[tuple[int, str]]:
    """The loss of entries since HEAD; an empty section alone is normal between releases."""
    now = next((block for block in blocks if block[0] == "Unreleased"), None)
    if now is None or _entries(now[2]):
        return
    shown = subprocess.run(
        ["git", "show", f"HEAD:./{Path(file).as_posix()}"],
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    before = _blocks(shown.stdout)
    if not any(name == "Unreleased" and _entries(body) for name, _, body in before):
        return
    released = {block[0] for block in blocks} - {block[0] for block in before}
    if not released and not _module_tags(text) - _module_tags(shown.stdout):
        yield (
            now[1],
            "[Unreleased] had entries in HEAD and has none now, and no version was added to hold "
            "them: a merge filed them under a published version. Move them back here",
        )


def _module_tags(text: str) -> set[str]:
    """The ``module/vX.Y.Z`` tags in ``## Adapters``, where a multi-module repo releases to."""
    tags: set[str] = set()
    inside = False
    for line in text.split("\n"):
        if line.startswith("## "):
            inside = line == "## Adapters"
        elif inside:
            tags.update(_MODULE_TAG.findall(line))
    return tags
