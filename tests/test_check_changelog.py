from __future__ import annotations

import subprocess

import pytest

from convention_checks.check_changelog import check_changelog
from tests.conftest import Report

CLEAN = """\
# Changelog

- not an entry: no version holds it

## [Unreleased]

### Added

- **A thing.**
  With a second line.

### Fixed

- Fixed it.

## [0.2.0]

### Added

- **A thing.**
  With another second line.

## [0.1.0]

### Added

- First.
"""
RELEASED = "## [Unreleased]\n\n## [0.1.0]\n\n- First.\n"
PENDING = "## [Unreleased]\n\n- Pending.\n\n## [0.1.0]\n\n- First.\n"


def _commit(text: str) -> None:
    with open("CHANGELOG.md", "w", encoding="utf-8") as handle:
        handle.write(text)
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=no"]
    for command in (["init", "-q"], ["add", "."], [*identity, "commit", "-qm", "x"]):
        subprocess.run(["git", *command], check=True)


def test_a_clean_file_passes(report: Report) -> None:
    assert report(check_changelog, {"CHANGELOG.md": CLEAN}) == []


def test_a_repeated_version(report: Report) -> None:
    text = "## [0.1.0]\n\n- One.\n\n## [0.1.0]\n\n- Two.\n"
    (line,) = report(check_changelog, {"CHANGELOG.md": text})
    assert line.startswith("CHANGELOG.md:5: '## [0.1.0]' is already the heading on line 1")
    assert "Move that work back under [Unreleased]" in line


def test_a_repeated_section(report: Report) -> None:
    text = "## [0.1.0]\n### Added\n- One.\n### Fixed\n- Two.\n### Added\n- Three.\n"
    (line,) = report(check_changelog, {"CHANGELOG.md": text})
    assert line.startswith("CHANGELOG.md:6: '### Added' is already a section of [0.1.0], on line 2")
    assert "Merge them" in line


@pytest.mark.parametrize("continuation", ["", "\n  More.", "\n\tMore."])
def test_a_repeated_entry(report: Report, continuation: str) -> None:
    text = f"## [Unreleased]\n- One.{continuation}\n\n## [0.1.0]\n- One.{continuation}\n"
    (line,) = report(check_changelog, {"CHANGELOG.md": text})
    number = 5 + continuation.count("\n")
    assert line.startswith(
        f"CHANGELOG.md:{number}: this entry of [0.1.0] is also in [Unreleased], on line 2"
    )
    assert "- One.... Delete the copy" in line


@pytest.mark.parametrize("indent", ["  ", "\t"])
def test_entries_that_only_open_alike_differ(report: Report, indent: str) -> None:
    text = f"## [0.2.0]\n  stray\n- One.\n{indent}More.\n## [0.1.0]\n- One.\n{indent}Less.\n"
    assert report(check_changelog, {"CHANGELOG.md": text}) == []


def test_what_follows_an_entry_is_not_part_of_it(report: Report) -> None:
    text = "## [0.2.0]\n- One.\n\nA paragraph.\n## [0.1.0]\n- One.\n"
    assert len(report(check_changelog, {"CHANGELOG.md": text})) == 1


def test_entries_lost_from_unreleased(report: Report) -> None:
    report(check_changelog, {"CHANGELOG.md": ""})
    _commit(PENDING)
    refiled = "## [Unreleased]\n\n## [0.1.0]\n\n- Pending.\n- First.\n"
    (line,) = report(check_changelog, {"CHANGELOG.md": refiled})
    assert line.startswith("CHANGELOG.md:1: [Unreleased] had entries in HEAD and has none now")
    assert "Move them back here" in line


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (PENDING, PENDING.replace("Pending", "Still pending")),
        (PENDING, PENDING.replace("ed]\n", "ed]\n\n## [0.2.0]\n", 1)),
        (PENDING, "## [0.1.0]\n\nNo entries, and no unreleased section.\n"),
        (RELEASED, RELEASED + "- Second.\n"),
        ("- Not under a version.\n", RELEASED),
        ("## [0.1.0]\n\n- First.\n", RELEASED),
        (PENDING, RELEASED + "## Adapters\n\n`web/v0.2.0` ships it.\n"),
    ],
)
def test_an_empty_unreleased_that_lost_nothing(report: Report, before: str, after: str) -> None:
    report(check_changelog, {"CHANGELOG.md": ""})
    _commit(before)
    assert report(check_changelog, {"CHANGELOG.md": after}) == []


@pytest.mark.parametrize(
    "after",
    [
        RELEASED + "\n`web/v0.2.0` is outside the section.\n",
        RELEASED + "## Adapters\n\n`web/v0.1.0` was there.\n",
        RELEASED + "## Adapters\n\nText.\n\n## Later\n\n`web/v0.2.0` is after it.\n",
    ],
)
def test_a_module_tag_that_releases_nothing(report: Report, after: str) -> None:
    report(check_changelog, {"CHANGELOG.md": ""})
    _commit(PENDING + "## Adapters\n\n`web/v0.1.0` was there.\n")
    assert len(report(check_changelog, {"CHANGELOG.md": after})) == 1


def test_a_file_with_no_committed_copy(report: Report) -> None:
    assert report(check_changelog, {"CHANGELOG.md": RELEASED}) == []


def test_a_changelog_in_a_subdirectory_is_compared_too(
    report: Report, monkeypatch: pytest.MonkeyPatch
) -> None:
    report(check_changelog, {"web/a": "", "CHANGELOG.md": ""}, "CHANGELOG.md")
    monkeypatch.chdir("web")
    _commit(PENDING)
    assert len(report(check_changelog, {"CHANGELOG.md": RELEASED})) == 1
