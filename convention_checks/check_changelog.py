from __future__ import annotations

import re
import subprocess
from collections.abc import Iterator, Sequence
from pathlib import Path

from convention_checks.run_hook import run_hook

_VERSION = re.compile(r"^## \[(?P<name>[^\]]+)\]")
# The release numbers alone: a pre-release suffix is not ordered.
_NUMBERS = re.compile(r"v?(\d+(?:\.\d+)*)")
_MODULE_TAG = re.compile(r"`[a-z0-9][a-z0-9_/-]*/v[0-9]+\.[0-9]+\.[0-9]+`")
# A thematic break, which opens like a bullet when its marks are spaced.
_RULE = re.compile(r"(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}")
_Block = tuple[str, int, list[tuple[int, str]]]


def check_changelog(argv: Sequence[str] | None = None) -> int:
    """Fail on a CHANGELOG that a merge or a rebase has rearranged without a conflict."""
    summary = "Versions, sections and entries are once, in order and where they were in HEAD."
    return run_hook("check-changelog", summary, _check, argv)


def _check(file: str) -> Iterator[tuple[int, str]]:
    text = Path(file).read_text(encoding="utf-8")
    blocks = _blocks(text)
    if not blocks:
        yield (
            1,
            "no '## [X.Y.Z]' or '## [Unreleased]' heading, so nothing could be checked: write "
            "each version heading with its brackets",
        )
        return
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
            section = line.rstrip()
            if section in sections:
                yield (
                    number,
                    f"'{section}' is already a section of [{name}], on line {sections[section]}: "
                    "two branches each added one. Merge them, keeping the entry order",
                )
            else:
                sections[section] = number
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
    yield from _misordered(versions)
    since = list(_since_head(file, text, blocks))
    yield from since
    reported = {number for number, _ in since}
    for number, message in _since_merge(file, text, blocks):
        if number not in reported:
            yield number, message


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
        if line.startswith(("- ", "* ")) and not _RULE.fullmatch(line):
            found.append((number, f"- {line[2:]}"))
        elif found and line.startswith(("  ", "\t")):
            start, entry = found[-1]
            found[-1] = (start, f"{entry}\n{line}")
    return found


def _misordered(versions: dict[str, int]) -> Iterator[tuple[int, str]]:
    """A version above an older one, or [Unreleased] below any, by first heading of each."""
    above: str | None = None
    numbered: tuple[str, list[int]] | None = None
    for name, line in versions.items():
        if name == "Unreleased" and above is not None:
            yield line, f"[Unreleased] is below [{above}]: move it above every release"
        above = name
        found = _NUMBERS.match(name)
        if not found:
            continue
        numbers = [int(part) for part in found[1].split(".")]
        if numbered and numbers > numbered[1]:
            yield (
                line,
                f"[{name}] is below [{numbered[0]}], which is older: keep versions newest first",
            )
        numbered = (name, numbers)


def _since_head(file: str, text: str, blocks: list[_Block]) -> Iterator[tuple[int, str]]:
    """What left [Unreleased] since HEAD without a release to take it."""
    committed = _git("show", f"HEAD:./{Path(file).as_posix()}")
    before = _blocks(committed)
    pending = _unreleased(before)
    now = next((block for block in blocks if block[0] == "Unreleased"), None)
    if now is None and any(name == "Unreleased" for name, _, _ in before):
        yield (
            1,
            "HEAD had an [Unreleased] heading and this has none: put '## [Unreleased]' back above "
            "the newest version",
        )
    if _module_tags(text) - _module_tags(committed):
        return
    published = {(name, entry) for name, _, body in before for _, entry in _entries(body)}
    old = {name for name, _, _ in before} - {"Unreleased"}
    waiting = _unreleased(blocks)
    moved = False
    for name, _, body in blocks:
        for number, entry in _entries(body):
            if name not in old or entry not in pending - waiting or (name, entry) in published:
                continue
            moved = True
            yield (
                number,
                f"this entry was under [Unreleased] in HEAD and is now under [{name}], which HEAD "
                "already had: a merge filed it under a published version. Move it back",
            )
    released = {block[0] for block in blocks} - {block[0] for block in before}
    if now and pending and not waiting and not released and not moved:
        yield (
            now[1],
            "[Unreleased] had entries in HEAD and has none now, and no version was added to hold "
            "them: a merge filed them under a published version. Move them back here",
        )


def _since_merge(file: str, text: str, blocks: list[_Block]) -> Iterator[tuple[int, str]]:
    """What a merge, not a later commit, left under a version a parent has without it."""
    path = Path(file).as_posix()
    under_way = _git("rev-parse", "--quiet", "--verify", "MERGE_HEAD")
    first = _git("show", f"{'HEAD' if under_way else 'HEAD^1'}:./{path}")
    merged = _git("show", f"{'MERGE_HEAD' if under_way else 'HEAD^2'}:./{path}")
    theirs = {} if _module_tags(text) - _module_tags(merged) else _published(_blocks(merged))
    target = _published(_blocks(first))
    pending = _unreleased(_blocks(merged))
    result = _published(blocks if under_way else _blocks(_git("show", f"HEAD:./{path}")))
    waiting = _unreleased(blocks)
    for name, _, body in blocks:
        for number, entry in _entries(body):
            if entry in waiting or entry not in result.get(name, set()):
                continue
            title = entry.splitlines()[0][:70]
            if name in theirs and entry not in theirs[name]:
                yield (
                    number,
                    f"'{title}' is under [{name}], which the merged side has "
                    "without it. If it is unreleased, the merge filed it there: move it back under "
                    "[Unreleased]. If it corrects that release, restore the merged side's text and "
                    "make the correction in a commit after the merge",
                )
            elif name in target and entry in pending - target[name]:
                yield (
                    number,
                    f"'{title}' is under [{name}], but the merged side has it under [Unreleased] "
                    f"and the branch it was merged into has [{name}] without it: the merge filed "
                    "it there. If that version is released, move it back under [Unreleased]. If it "
                    "is still being prepared and will hold the entry, leave it there and commit "
                    "with SKIP=check-changelog",
                )


def _git(*arguments: str) -> str:
    """What git prints, or nothing when it fails."""
    command = ["git", *arguments]
    return subprocess.run(command, capture_output=True, encoding="utf-8", check=False).stdout


def _published(blocks: list[_Block]) -> dict[str, set[str]]:
    """The entries under each version."""
    versions: dict[str, set[str]] = {}
    for name, _, body in blocks:
        if name != "Unreleased":
            versions.setdefault(name, set()).update(entry for _, entry in _entries(body))
    return versions


def _unreleased(blocks: list[_Block]) -> set[str]:
    """The entries of every [Unreleased] block."""
    bodies = [body for name, _, body in blocks if name == "Unreleased"]
    return {entry for body in bodies for _, entry in _entries(body)}


def _module_tags(text: str) -> set[str]:
    """The ``module/vX.Y.Z`` tags in ``## Adapters``, where a multi-module repo releases to."""
    tags: set[str] = set()
    inside = False
    for line in text.split("\n"):
        if line.startswith("## "):
            inside = line.rstrip() == "## Adapters"
        elif inside:
            tags.update(_MODULE_TAG.findall(line))
    return tags
