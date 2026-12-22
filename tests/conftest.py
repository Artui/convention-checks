from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

Hook = Callable[[Sequence[str]], int]
Report = Callable[..., list[str]]


@pytest.fixture
def report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Report:
    """Write files in an empty project, run a hook over some and return its lines."""
    monkeypatch.chdir(tmp_path)

    def run(hook: Hook, files: dict[str, str], *args: str) -> list[str]:
        for name, text in files.items():
            Path(name).parent.mkdir(parents=True, exist_ok=True)
            Path(name).write_text(text, encoding="utf-8")
        status = hook(args or list(files))
        lines = capsys.readouterr().err.splitlines()
        assert status == (1 if lines else 0)
        return lines

    return run
