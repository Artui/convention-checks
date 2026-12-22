from __future__ import annotations

from collections.abc import Callable, Sequence

import pytest

from convention_checks.check_changelog import check_changelog
from convention_checks.comment_budget import comment_budget
from convention_checks.no_django_signals import no_django_signals
from convention_checks.one_export import one_export
from convention_checks.pinned_actions import pinned_actions
from tests.conftest import Report

HOOKS = [check_changelog, comment_budget, no_django_signals, one_export, pinned_actions]
TWO = "def one(): ...\ndef two(): ...\n"


@pytest.mark.parametrize("hook", HOOKS)
def test_no_file_is_not_a_pass(
    hook: Callable[[Sequence[str]], int], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as stopped:
        hook([])
    assert stopped.value.code == 2
    assert "nothing was checked and this is not a pass" in capsys.readouterr().err


@pytest.mark.parametrize("hook", [comment_budget, no_django_signals, one_export])
def test_a_file_that_does_not_parse_is_reported(
    hook: Callable[[Sequence[str]], int], report: Report
) -> None:
    (line,) = report(hook, {"a.py": "x = 1\ndef broken(:\n"})
    assert line.startswith("a.py:2: not checked, this Python cannot read it (")
    assert "language_version" in line


@pytest.mark.parametrize("hook", HOOKS)
def test_a_missing_file_is_reported(hook: Callable[[Sequence[str]], int], report: Report) -> None:
    (line,) = report(hook, {}, "gone.py")
    assert line.startswith("gone.py:1: not checked")


def test_a_file_that_is_not_utf_8_is_reported(report: Report) -> None:
    with open("latin.yml", "wb") as handle:
        handle.write(b"name: caf\xe9\n")
    (line,) = report(pinned_actions, {}, "latin.yml")
    assert line.startswith("latin.yml:1: not checked")


def test_a_declared_source_encoding_is_honoured(report: Report) -> None:
    with open("latin.py", "wb") as handle:
        handle.write(b"# coding: latin-1\nNAME = 'caf\xe9'\n")
    assert report(one_export, {}, "latin.py") == []


def test_an_exempt_file_is_skipped_and_only_that_one(report: Report) -> None:
    files = {"a.py": TWO, "b.py": TWO, "c.py": TWO}
    lines = report(one_export, files, "--exempt=a.py", "--exempt", "./b.py", "a.py", "b.py", "c.py")
    assert [line.split(":")[0] for line in lines] == ["c.py"]


@pytest.mark.parametrize("path", ["gone.py", "package"])
def test_an_exemption_that_names_no_file_is_reported(report: Report, path: str) -> None:
    files = {"package/a.py": "", "b.py": TWO}
    lines = report(one_export, files, f"--exempt={path}", "b.py")
    assert lines[0].startswith(f"--exempt={path}: there is no such file")
    assert lines[1].startswith("b.py:2: 2 exports")


def test_a_hook_without_exemptions_refuses_one(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        pinned_actions(["--exempt=a.yml", "a.yml"])
    assert stopped.value.code == 2
    assert "--exempt" in capsys.readouterr().err
