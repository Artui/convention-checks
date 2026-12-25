from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).parent.parent
IDS = [hook["id"] for hook in yaml.safe_load((ROOT / ".pre-commit-hooks.yaml").read_text())]
LOCAL_PATH = "/" + "Users/someone/code"
LABEL = "SPEC" + "-12"
PHASE = "Phase" + " 2"
IGNORE = "# type" + ": ignore"
# As numbers, because the characters themselves fail this repository's own hook.
GLYPHS = [
    *(0x26A0, 0x2B50, 0x26D4, 0x2705, 0x274C, 0x2757, 0x2753, 0x2B55, 0x26A1, 0x2611, 0x2714),
    *(0x2716, 0x2728, 0x2764, 0x23F8, 0x23F0, 0x231B, 0x2049, 0x203C, 0xFE0F, 0x1F600, 0x1F9FF),
]
TWO = "def one(): ...\n\n\ndef two(): ...\n"
SIGNAL = "from django.dispatch import receiver\n"
# pre-commit is locked for 3.11 and later, so on 3.10 it runs there and builds the hooks for 3.10.
PYTHON = f"python3.{sys.version_info.minor}"
NEWER = ["uv", "run", "--project", str(ROOT), "--isolated", "--locked", "--only-group", "dev"]
PRE_COMMIT = (
    [*NEWER, "--python", "3.11", "pre-commit"]
    if sys.version_info < (3, 11)
    else [sys.executable, "-m", "pre_commit"]
)
Run = Callable[..., tuple[int, dict[str, str]]]


def _environment(home: Path) -> dict[str, str]:
    """No git state or user configuration, and a pre-commit cache of its own."""
    kept = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    who = {
        f"GIT_{role}_{key}": "t@example.com"
        for role in ("AUTHOR", "COMMITTER")
        for key in ("NAME", "EMAIL")
    }
    return kept | who | {"GIT_CONFIG_GLOBAL": os.devnull, "PRE_COMMIT_HOME": str(home), "SKIP": ""}


def _commit(folder: Path, env: dict[str, str]) -> str:
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
        subprocess.run(["git", *command], cwd=folder, env=env, check=True)
    shown = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=folder, env=env, check=True, capture_output=True
    )
    return shown.stdout.decode().strip()


@pytest.fixture(scope="session")
def pre_commit(tmp_path_factory: pytest.TempPathFactory) -> Run:
    """Run hooks from a copy of the working tree over a new repository, as a consumer does."""
    env = _environment(tmp_path_factory.mktemp("cache"))
    source = tmp_path_factory.mktemp("source")
    shutil.copytree(ROOT / "convention_checks", source / "convention_checks")
    for name in (".pre-commit-hooks.yaml", "pyproject.toml", "README.md", "LICENSE"):
        shutil.copy(ROOT / name, source / name)
    rev = _commit(source, env)

    def run(files: dict[str, str], *hooks: dict[str, Any]) -> tuple[int, dict[str, str]]:
        consumer = tmp_path_factory.mktemp("consumer")
        for name, text in files.items():
            (consumer / name).parent.mkdir(parents=True, exist_ok=True)
            (consumer / name).write_text(text, encoding="utf-8")
            (consumer / name).chmod(0o755 if text.startswith("#!") else 0o644)
        repo = {"repo": str(source), "rev": rev, "hooks": list(hooks)}
        config = {"default_language_version": {"python": PYTHON}, "repos": [repo]}
        (consumer / ".pre-commit-config.yaml").write_text(yaml.safe_dump(config))
        _commit(consumer, env)
        command = [*PRE_COMMIT, "run", "--all-files", "--verbose"]
        done = subprocess.run(
            [*command, "--color=never"], cwd=consumer, env=env, capture_output=True
        )
        output = done.stdout.decode()
        parts = re.split(r"^(.*?\.{3,}.*)\n- hook id: (\S+)\n", output, flags=re.M)
        assert len(parts) == 1 + 3 * len(hooks), output + done.stderr.decode()
        results = zip(parts[1::3], parts[2::3], parts[3::3], strict=True)
        return done.returncode, {name: f"{title}\n{body}" for title, name, body in results}

    return run


def test_the_hooks_are_built_for_the_python_under_test(
    pre_commit: Run, tmp_path_factory: pytest.TempPathFactory
) -> None:
    pre_commit({"CHANGELOG.md": "## [0.1.0]\n"}, {"id": "check-changelog"})
    built = tmp_path_factory.getbasetemp().glob("cache*/repo*/py_env-*/lib/*/site-packages")
    assert {path.parent.name for path in built} == {PYTHON}


def test_every_hook_fails_on_a_bad_file(pre_commit: Run) -> None:
    glyphs = "".join(f"a {chr(glyph)} b\n" for glyph in GLYPHS)
    files = {
        "shop/cart.py": "# why\n" + TWO + SIGNAL + f"x = 1  {IGNORE}\n",
        ".github/workflows/ci.yml": "steps:\n  - uses: actions/checkout@v7\n",
        "CHANGELOG.md": "## [0.1.0]\n\n## [0.1.0]\n",
        "shop/cart.pyi": f"x: int  {IGNORE.replace(' ', '', 1)}\n",
        "notes.txt": f"{LOCAL_PATH}\n{LABEL}\n{PHASE}\n",
        "glyphs.txt": glyphs,
    }
    status, results = pre_commit(files, *({"id": name} for name in IDS))
    assert status == 1
    assert [name for name, text in results.items() if "Failed\n" not in text] == []
    expected = {
        "comment-budget": "shop/cart.py:1: module header",
        "one-export": "shop/cart.py:5: 2 exports",
        "no-django-signals": "shop/cart.py:6: uses django.dispatch.receiver",
        "pinned-actions": ".github/workflows/ci.yml:2: 'actions/checkout@v7' is not",
        "check-changelog": "CHANGELOG.md:3: '## [0.1.0]' is already",
        "forbid-local-paths": "notes.txt:1:",
        "forbid-plan-labels": f"notes.txt:2:{LABEL}\nnotes.txt:3:{PHASE}",
        "forbid-mypy-type-ignore": "shop/cart.py:7:",
        "forbid-marker-glyphs": "glyphs.txt:1:",
    }
    assert [name for name, text in expected.items() if text not in results[name]] == []
    assert "shop/cart.pyi:1:" in results["forbid-mypy-type-ignore"]
    found = re.findall(r"^glyphs\.txt:(\d+):", results["forbid-marker-glyphs"], flags=re.M)
    assert found == [str(number) for number in range(1, len(GLYPHS) + 1)]


def test_every_hook_passes_on_a_good_file(pre_commit: Run) -> None:
    punctuation = "".join(map(chr, (0x2014, 0x2026, 0x2192, 0x2019, 0x00E9, 0x20AC, 0x65E5)))
    files = {
        "shop/cart.py": f"def cart(): ...\n\n\nTEXT = '`{IGNORE}`'\n",
        "shop/testing.py": TWO,
        "backend/tests/test_cart.py": TWO + SIGNAL + f"x = 1  {IGNORE}\n",
        "docs/example.py": TWO + SIGNAL,
        "scripts/tool": "#!/usr/bin/env python3\n# why\n# more\n" + TWO,
        ".github/workflows/ci.yml": "steps:\n  - uses: ./\n",
        "CHANGELOG.md": "## [0.1.0]\n\n- One.\n",
        "notes.txt": f"{punctuation}\n/Users\nSPECIAL-1 X{LABEL} Phase two\n",
    }
    hooks = [{"id": name} for name in IDS]
    hooks[IDS.index("one-export")]["args"] = ["--exempt=shop/testing.py"]
    status, results = pre_commit(files, *hooks)
    assert [text for text in results.values() if "Passed\n" not in text] == []
    assert status == 0


def test_a_consumer_can_replace_a_pattern(pre_commit: Run) -> None:
    files = {"notes.txt": f"{LOCAL_PATH}\n/home/someone\n"}
    status, results = pre_commit(files, {"id": "forbid-local-paths", "entry": "/home/"})
    assert status == 1
    assert re.findall(r"^notes\.txt:(\d)", results["forbid-local-paths"], flags=re.M) == ["2"]
