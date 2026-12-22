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


def test_a_section_heading_with_trailing_spaces(report: Report) -> None:
    text = "## [0.1.0]\n### Added  \n- One.\n### Added\n- Two.\n"
    (line,) = report(check_changelog, {"CHANGELOG.md": text})
    assert line.startswith("CHANGELOG.md:4: '### Added' is already a section of [0.1.0], on line 2")


def test_either_bullet_opens_an_entry(report: Report) -> None:
    text = "## [0.2.0]\n* One.\n  More.\n## [0.1.0]\n- One.\n  More.\n"
    (line,) = report(check_changelog, {"CHANGELOG.md": text})
    assert line.startswith("CHANGELOG.md:5: this entry of [0.1.0] is also in [0.2.0], on line 2")


@pytest.mark.parametrize(
    "text",
    ["", "# Changelog\n", "## Unreleased\n\n- One.\n\n## 0.1.0\n\n- First.\n", "- One.\n"],
)
def test_a_file_with_no_version_heading_is_not_a_pass(report: Report, text: str) -> None:
    (line,) = report(check_changelog, {"CHANGELOG.md": text})
    assert line.startswith("CHANGELOG.md:1: no '## [X.Y.Z]' or '## [Unreleased]' heading")


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("## [0.1.0]\n## [0.2.0]\n", 2),
        ("## [Unreleased]\n## [1.9.0]\n## [1.10.0]\n", 3),
        ("## [2.0.0]\n## [web]\n## [v2.1.0] - 2026-01-01\n", 3),
        ("## [1.0.0rc1]\n## [1.0.1]\n", 2),
    ],
)
def test_versions_out_of_order(report: Report, text: str, number: int) -> None:
    (line,) = report(check_changelog, {"CHANGELOG.md": text})
    assert line.startswith(f"CHANGELOG.md:{number}: ")
    assert "newest first" in line


@pytest.mark.parametrize(
    "text",
    [
        "## [Unreleased]\n## [1.10.0]\n## [1.9.0]\n## [1.0.0]\n## [1.0.0-rc.1]\n## [0.9]\n",
        "## [1.0.0rc1]\n## [1.0.0]\n",
        "## [web]\n## [1.0.0]\n## [api]\n",
    ],
)
def test_versions_in_order_or_not_numbered(report: Report, text: str) -> None:
    assert report(check_changelog, {"CHANGELOG.md": text}) == []


def test_unreleased_below_a_release(report: Report) -> None:
    text = "## [0.2.0]\n\n## [Unreleased]\n\n## [0.1.0]\n"
    (line,) = report(check_changelog, {"CHANGELOG.md": text})
    assert line.startswith("CHANGELOG.md:3: [Unreleased] is below [0.2.0]")


def test_what_follows_an_entry_is_not_part_of_it(report: Report) -> None:
    text = "## [0.2.0]\n- One.\n\nA paragraph.\n## [0.1.0]\n- One.\n"
    assert len(report(check_changelog, {"CHANGELOG.md": text})) == 1


@pytest.mark.parametrize(
    "rule", ["* * *", "- - -", "*  *  * ", "- - - - -", "* **", "* *\t*", "- -\t-"]
)
def test_a_rule_is_not_an_entry(report: Report, rule: str) -> None:
    text = f"## [0.2.0]\n- One.\n\n{rule}\n## [0.1.0]\n- Two.\n\n{rule}\n"
    assert report(check_changelog, {"CHANGELOG.md": text}) == []


@pytest.mark.parametrize("entry", ["* *", "- -", "- - x", "* - *", "* * * x"])
def test_what_only_opens_like_a_rule_is_an_entry(report: Report, entry: str) -> None:
    text = f"## [0.2.0]\n{entry}\n## [0.1.0]\n{entry}\n"
    assert len(report(check_changelog, {"CHANGELOG.md": text})) == 1


def test_entries_lost_from_unreleased(report: Report) -> None:
    report(check_changelog, {"CHANGELOG.md": ""})
    _commit(PENDING)
    refiled = "## [Unreleased]\n\n## [0.1.0]\n\n- Pending, reworded.\n- First.\n"
    (line,) = report(check_changelog, {"CHANGELOG.md": refiled})
    assert line.startswith("CHANGELOG.md:1: [Unreleased] had entries in HEAD and has none now")
    assert "Move them back here" in line


MOVED = "## [Unreleased]\n\n- Stays.\n\n## [0.1.0]\n\n- Pending.\n- First.\n"


@pytest.mark.parametrize(
    ("after", "number"),
    [
        (MOVED, 7),
        (MOVED.replace("- Pending", "* Pending"), 7),
        (MOVED.replace("- Stays.\n\n", ""), 5),
    ],
)
def test_an_entry_moved_under_a_published_version(report: Report, after: str, number: int) -> None:
    report(check_changelog, {"CHANGELOG.md": ""})
    _commit(PENDING.replace("- Pending.", "- Pending.\n- Stays."))
    lines = report(check_changelog, {"CHANGELOG.md": after})
    (line,) = [line for line in lines if "was under [Unreleased]" in line]
    assert line.startswith(f"CHANGELOG.md:{number}: this entry was under [Unreleased] in HEAD")
    assert "now under [0.1.0]" in line
    assert len(lines) == 1


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (MOVED.replace("- Stays.", "- Pending.\n- Stays."), MOVED),
        (PENDING, "## [Unreleased]\n\n## [0.2.0]\n\n- Pending.\n\n## [0.1.0]\n\n- First.\n"),
        (PENDING, "## [Unreleased]\n\n- Other.\n\n## [0.1.0]\n\n- First.\n"),
        (PENDING, MOVED + "\n## Adapters  \n\n`web/v0.2.0` ships it.\n"),
    ],
)
def test_an_entry_that_may_move(report: Report, before: str, after: str) -> None:
    report(check_changelog, {"CHANGELOG.md": ""})
    _commit(before)
    assert report(check_changelog, {"CHANGELOG.md": after}) == []


def test_an_entry_copied_is_reported_once(report: Report) -> None:
    report(check_changelog, {"CHANGELOG.md": ""})
    _commit(PENDING)
    (line,) = report(check_changelog, {"CHANGELOG.md": PENDING + "- Pending.\n"})
    assert "is also in [Unreleased]" in line


@pytest.mark.parametrize(
    "after",
    [
        "## [0.1.0]\n\n- Pending.\n- First.\n",
        "## [0.2.0]\n\n- Pending.\n\n## [0.1.0]\n",
        "## [0.1.0]\n\n- First.\n",
    ],
)
def test_unreleased_removed(report: Report, after: str) -> None:
    report(check_changelog, {"CHANGELOG.md": ""})
    _commit(PENDING)
    lines = report(check_changelog, {"CHANGELOG.md": after})
    assert lines[0].startswith("CHANGELOG.md:1: HEAD had an [Unreleased] heading and this has none")


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (PENDING, PENDING.replace("Pending", "Still pending")),
        (PENDING, PENDING.replace("ed]\n", "ed]\n\n## [0.2.0]\n", 1)),
        ("## [0.1.0]\n\n- First.\n", "## [0.1.0]\n\nNo unreleased section, then or now.\n"),
        (RELEASED, RELEASED + "- Second.\n"),
        ("- Not under a version.\n", RELEASED),
        ("## [0.1.0]\n\n- First.\n", RELEASED),
        (PENDING, RELEASED + "## Adapters\n\n`web/v0.2.0` ships it.\n"),
        (PENDING, RELEASED + "## Adapters  \n\n`web/v0.2.0` ships it.\n"),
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
