from __future__ import annotations

import pytest

from convention_checks.one_export import one_export
from tests.conftest import Report

TWO = "class First: ...\n\n\nasync def second(): ...\n"


def test_a_second_export_is_reported_where_it_starts(report: Report) -> None:
    (line,) = report(one_export, {"shop/cart.py": TWO})
    assert line.startswith("shop/cart.py:4: 2 exports in one file: First (line 1), second (line 4)")
    assert "move each to a module of its own" in line
    assert "--exempt=shop/cart.py" in line


@pytest.mark.parametrize(
    "source",
    [
        "",
        "LIMIT = 3\nOTHER = 4\n\ndef only(): ...\n",
        "def only(): ...\ndef _helper(): ...\nclass _Private: ...\n",
        "class Only:\n    def one(self): ...\n    def two(self): ...\n    class Inner: ...\n",
        "def only():\n    def inner(): ...\n    class Local: ...\n",
        "@overload\ndef f(a: int): ...\n@overload\ndef f(a: str): ...\ndef f(a): ...\n",
        "if NEW:\n    def f(): ...\nelse:\n    def f(): ...\n",
        "try:\n    class C: ...\nexcept ImportError:\n    class C: ...\nelse:\n    class C: ...\n",
    ],
)
def test_one_export_passes(report: Report, source: str) -> None:
    assert report(one_export, {"a.py": source}) == []


@pytest.mark.parametrize(
    "block",
    [
        "if NEW:\n    {}\n",
        "if NEW:\n    pass\nelse:\n    {}\n",
        "if NEW:\n    if NEWER:\n        {}\n",
        "try:\n    {}\nexcept E:\n    pass\n",
        "try:\n    pass\nexcept E:\n    {}\n",
        "try:\n    pass\nfinally:\n    {}\n",
        "with suppress(E):\n    {}\n",
    ],
)
def test_a_definition_in_a_top_level_block_counts(report: Report, block: str) -> None:
    source = "def one(): ...\n" + block.format("def two(): ...")
    assert len(report(one_export, {"a.py": source})) == 1


@pytest.mark.parametrize(
    "path",
    ["shop/utils.py", "shop/__init__.py", "shop/migrations/0001.py", "shop/templatetags/shop.py"],
)
def test_exempt_places(report: Report, path: str) -> None:
    assert report(one_export, {path: TWO}) == []


@pytest.mark.parametrize("path", ["models.py", "admin.py", "migrations.py", "my_utils.py"])
def test_places_that_are_not_exempt(report: Report, path: str) -> None:
    assert len(report(one_export, {path: TWO})) == 1
