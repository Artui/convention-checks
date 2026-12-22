from __future__ import annotations

import re
from importlib.metadata import entry_points, version
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).parent.parent
MANIFEST: list[dict[str, Any]] = yaml.safe_load((ROOT / ".pre-commit-hooks.yaml").read_text())
CONFIG: dict[str, Any] = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
README = (ROOT / "README.md").read_text(encoding="utf-8")
OWN = {hook["id"]: hook for repo in CONFIG["repos"] for hook in repo["hooks"]}
PYTHON = {"comment-budget", "one-export", "no-django-signals", "pinned-actions", "check-changelog"}
TEXT = {
    "forbid-local-paths",
    "forbid-plan-labels",
    "forbid-marker-glyphs",
    "forbid-mypy-type-ignore",
}


def test_the_ids_are_the_public_ones() -> None:
    assert [hook["id"] for hook in MANIFEST if hook["language"] == "python"] == [
        name for name in OWN if name in PYTHON
    ]
    assert {hook["id"] for hook in MANIFEST if hook["language"] == "python"} == PYTHON
    assert {hook["id"] for hook in MANIFEST if hook["language"] == "pygrep"} == TEXT
    assert len(MANIFEST) == len(PYTHON | TEXT)


@pytest.mark.parametrize("hook", MANIFEST, ids=lambda hook: hook["id"])
def test_every_entry_exists(hook: dict[str, Any]) -> None:
    if hook["language"] == "pygrep":
        assert re.compile(hook["entry"].encode())
        return
    (script,) = entry_points(group="console_scripts", name=hook["entry"])
    assert script.load().__name__ == hook["id"].replace("-", "_")


@pytest.mark.parametrize("hook", MANIFEST, ids=lambda hook: hook["id"])
def test_this_repository_runs_the_same_hook(hook: dict[str, Any]) -> None:
    expected = {key: value for key, value in hook.items() if key != "description"}
    if hook["language"] == "python":
        expected |= {"language": "system", "entry": f"uv run {hook['entry']}"}
    if hook["id"] in TEXT and hook.get("types") == ["text"]:
        # The manifest is the one file here that has to spell the patterns out.
        expected["exclude"] = r"^\.pre-commit-(config|hooks)\.yaml$"
    assert OWN[hook["id"]] == expected


@pytest.mark.parametrize(
    ("path", "read"),
    [
        (".github/workflows/ci.yml", True),
        (".github/workflows/ci.yaml", True),
        ("action.yml", True),
        ("setup/action.yaml", True),
        (".github/dependabot.yml", False),
        ("docs/.github/workflows/ci.yml", False),
        ("transaction.yml", False),
    ],
)
def test_the_files_pinned_actions_reads(path: str, read: bool) -> None:
    (hook,) = (hook for hook in MANIFEST if hook["id"] == "pinned-actions")
    assert bool(re.search(hook["files"], path)) is read


def _matches(name: str, line: str) -> bool:
    (hook,) = (hook for hook in MANIFEST if hook["id"] == name)
    return bool(re.search(hook["entry"].encode(), line.encode()))


# Built from parts, or this file would fail the hooks it tests.
@pytest.mark.parametrize(
    ("line", "found"),
    [
        ("/" + "Users/someone", True),
        ("see /" + "private/tmp/build", True),
        ("https://example.com/home/agents/", False),
        ("/" + "private/tmpfile", False),
        ("/tmp/build", False),
    ],
)
def test_the_paths_that_are_local(line: str, found: bool) -> None:
    assert _matches("forbid-local-paths", line) is found


@pytest.mark.parametrize(
    ("comment", "found"),
    [
        ("# type" + ": ignore", True),
        ("#type" + ": ignore[x]", True),
        ("#type" + ":ignore", True),
        ("`#type" + ": ignore`", False),
        ("# ty: ignore", False),
    ],
)
def test_the_comments_that_are_mypy_ignores(comment: str, found: bool) -> None:
    assert _matches("forbid-mypy-type-ignore", f"x = 1  {comment}") is found


def test_the_readme_covers_every_hook_at_this_version() -> None:
    for hook in MANIFEST:
        assert f"      - id: {hook['id']}\n" in README
        assert f"| [`{hook['id']}`](#" in README
    assert set(re.findall(r"rev: (\S+)", README)) == {f"v{version('convention-checks')}"}
