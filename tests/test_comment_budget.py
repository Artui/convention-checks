from __future__ import annotations

import pytest

from convention_checks.comment_budget import comment_budget
from tests.conftest import Report


@pytest.mark.parametrize(
    ("source", "count"),
    [
        ('"""Text."""\n', 1),
        ('"""Text.\n\nMore.\n"""\n\nx = 1\n', 4),
        ("# why\nx = 1\n", 1),
        ('# why\n"""Text."""\n# more\nimport ast\n', 3),
        ("# only a comment\n", 1),
    ],
)
def test_a_module_header(report: Report, source: str, count: int) -> None:
    (line,) = report(comment_budget, {"a.py": source})
    assert line.startswith(f"a.py:1: module header of {count} comment or docstring lines")
    assert "delete it" in line


@pytest.mark.parametrize(
    ("source", "number", "count"),
    [
        ('def f():\n    """One.\n\n    Two.\n    """\n', 1, 4),
        ('def f():\n    """One."""\n    # two\n    return 1\n', 1, 2),
        ("x = 1\n\n# one\n# two\ndef f(): ...\n", 5, 2),
        ("x = 1\n\n# one\n@decorator\n# two\ndef f(): ...\n", 6, 2),
        ("def f():\n    return 1  # one\n    # two\n    pass\n", 1, 2),
        ("async def f():\n    # one\n    # two\n    pass\n", 1, 2),
        ("class C:\n    def f(self):\n        # one\n        # two\n        pass\n", 2, 2),
        ("if NEW:\n    def f():\n        # one\n        # two\n        pass\n", 2, 2),
    ],
)
def test_a_function_over_budget(report: Report, source: str, number: int, count: int) -> None:
    (line,) = report(comment_budget, {"a.py": source})
    assert line.startswith(f"a.py:{number}: function f has {count} comment and docstring lines")
    assert "the budget is 1: keep the reason" in line


def test_a_class_over_budget(report: Report) -> None:
    source = 'class C:\n    """One."""\n\n    # two\n    # three\n    x = 1  # four\n'
    (line,) = report(comment_budget, {"a.py": source})
    assert line.startswith("a.py:1: class C has 4 comment and docstring lines, and the budget is 3")


@pytest.mark.parametrize(
    "source",
    [
        "",
        "x = 1  # one\n\n# two\n# three\n\ny = 2\n",
        "x = 1\n# one\n\ndef f(): ...\n",
        'class C:\n    """One."""\n    # two\n    x = 1  # three\n',
        "class C:\n    # one\n    # two\n    # three\n\n    # its own\n    def f(self): ...\n",
        'def f():\n    """One."""\n',
        "def f():\n    # one\n    x = 1\n    def g():\n        # its own\n        pass\n",
        "x = 1\n# far\n# above\n\ndef f(): ...\n",
        "def f():\n    'text' + 'text'\n",
        "def f():\n    3\n    # one\n",
    ],
)
def test_within_budget(report: Report, source: str) -> None:
    assert report(comment_budget, {"a.py": source}) == []


@pytest.mark.parametrize(
    "directive",
    [
        "# noqa",
        "# noqa: E501",
        "# noqa:E501,F401",
        "# noqa: BLE001 - reported below",
        "# noqa: BLE001 \u2014 the backstop",
        "# noqa: BLE001 \u2013 the backstop",
        "# noqa: B904 -- the case",
        "# noqa: F401  (reached below)",
        "# noqa: E501  # ty: ignore[x]",
        "# pragma: no cover",
        "# type: ignore",
        "#type:ignore[arg-type]",
        "# ty: ignore",
        "# ty: ignore[x, y] - the refusal under test",
        "# fmt: off",
        "# fmt: skip",
        "# isort: skip_file",
        "# isort:skip",
        "# isort: dont-add-imports",
        "# ruff: noqa: E501",
        "# ruff: isort: off",
        "# ruff: disable[E501]",
        "# v1.2.3",
        "# v1.2",
        "# --8<-- [start:x]",
        '# --8<-- "docs/x.py"',
    ],
)
def test_a_directive_does_not_count(report: Report, directive: str) -> None:
    source = f"{directive}\ndef f():\n    {directive}\n    {directive}\n    return 1\n"
    assert report(comment_budget, {"a.py": source}) == []


@pytest.mark.parametrize(
    "prose",
    [
        "# noqa is needed since",
        "# noqa: the reason",
        "# pragmatic choice: x",
        "# type: the kind of thing",
        "# type: ignored by the server",
        "# ty: the checker",
        "# fmt: the format",
        "# isort: sorts these",
        "# isort: set the order first",
        "# ruff: would object",
        "# v2 of the API returns",
        "# v1.2 of the API returns",
        "# ! careful prose",
        "# !careful",
        "#!/usr/bin/env python",
        "# --8<-- marks a snippet",
        "# -*- coding: utf-8 -*-",
    ],
)
def test_prose_that_opens_like_a_directive_counts(report: Report, prose: str) -> None:
    source = f"def f():\n    {prose}\n    {prose}\n    return 1\n"
    (line,) = report(comment_budget, {"a.py": source})
    assert line.startswith("a.py:1: function f has 2 comment")


@pytest.mark.parametrize(
    "header",
    [
        "#!/usr/bin/env python\n",
        "# -*- coding: utf-8 -*-\n",
        "#!/usr/bin/env python\n# -*- coding: utf-8 -*-\n",
    ],
)
def test_the_lines_only_an_interpreter_reads(report: Report, header: str) -> None:
    assert report(comment_budget, {"a.py": f"{header}x = 1\n"}) == []


@pytest.mark.parametrize(
    "source",
    [
        "def f():  #!/usr/bin/env python\n    # one\n    return 1\n",
        "x = 1\n\n# -*- coding: utf-8 -*-\n# one\ndef f(): ...\n",
    ],
)
def test_the_same_text_elsewhere_counts(report: Report, source: str) -> None:
    (line,) = report(comment_budget, {"a.py": source})
    assert "function f has 2 comment" in line


def test_a_shebang_below_the_first_line_counts(report: Report) -> None:
    (line,) = report(comment_budget, {"a.py": "\n#!/usr/bin/env python\nx = 1\n"})
    assert line.startswith("a.py:1: module header of 1 ")


@pytest.mark.parametrize("path", ["shop/migrations/0001.py", ".venv/lib/a.py"])
def test_generated_and_installed_files_are_skipped(report: Report, path: str) -> None:
    assert report(comment_budget, {path: "# why\n"}) == []


def test_a_checkout_under_a_skipped_name_is_still_checked(
    report: Report, monkeypatch: pytest.MonkeyPatch
) -> None:
    report(comment_budget, {"migrations/shop/a.py": "# why\n"})
    monkeypatch.chdir("migrations/shop")
    assert len(report(comment_budget, {}, "a.py")) == 1


LONG = '    """One.\n\n    Two.\n    Three.\n    """\n'
SHOP = {
    "mkdocs.yml": "",
    "docs/api.md": "# API\n\n::: shop.cart.Cart\n\n::: shop.cart.total\n\n::: shop.text\n",
}


def test_a_rendered_docstring_does_not_count(report: Report) -> None:
    source = (
        f"class Cart:\n{LONG}\n    def add(self):\n    {LONG.replace(chr(10), chr(10) + '    ')}\n"
    )
    source += f"\n\ndef total():\n{LONG}\n\ndef hidden():\n{LONG}"
    lines = report(comment_budget, SHOP | {"shop/cart.py": source}, "shop/cart.py")
    assert [line.split()[2] for line in lines] == ["hidden"]


def test_comments_in_a_rendered_function_still_count(report: Report) -> None:
    source = f"def total():\n{LONG}    # one\n    # two\n    return 1\n"
    (line,) = report(comment_budget, SHOP | {"shop/cart.py": source}, "shop/cart.py")
    assert line.startswith("shop/cart.py:1: function total has 2 comment")


def test_a_rendered_module_keeps_its_docstring_and_not_its_comments(report: Report) -> None:
    files = SHOP | {
        "shop/text.py": '"""One."""\n',
        "shop/cart.py": '"""One."""\n',
        "shop/text/__init__.py": '# why\n"""One."""\n',
    }
    lines = report(comment_budget, files, "shop/text.py", "shop/cart.py", "shop/text/__init__.py")
    assert [line.split(" ")[:5] for line in lines] == [
        ["shop/cart.py:1:", "module", "header", "of", "1"],
        ["shop/text/__init__.py:1:", "module", "header", "of", "1"],
    ]


def test_a_file_at_the_root_has_no_module_to_render(report: Report) -> None:
    files = SHOP | {"__init__.py": f'"""One."""\n\n\ndef f():\n{LONG}'}
    assert len(report(comment_budget, files, "__init__.py")) == 2


def test_the_nearest_mkdocs_project_is_the_one_read(report: Report) -> None:
    files = {
        "mkdocs.yml": "",
        "docs/api.md": "::: inner.shop.cart.total\n",
        "inner/mkdocs.yml": "",
        "inner/shop/cart.py": f"def total():\n{LONG}",
    }
    assert len(report(comment_budget, files, "inner/shop/cart.py")) == 1


@pytest.mark.parametrize(
    "outer",
    ["def total():\n", "async def total():\n", "class Cart:\n    def add(self):\n"],
)
def test_a_definition_inside_a_function_is_never_rendered(report: Report, outer: str) -> None:
    pad = "    " * (2 if outer.startswith("class") else 1)
    body = "".join(f"{pad}    {line}\n" for line in ('"""One.', "Two.", '"""'))
    source = f"{outer}{pad}def inner():\n{body}{pad}class Inner:\n{body}"
    source += f"{pad}    x = 1  # four\n"
    lines = report(comment_budget, SHOP | {"shop/cart.py": source}, "shop/cart.py")
    assert [line.split()[2] for line in lines] == ["inner", "Inner"]


def test_a_rendered_module_renders_nothing_inside_a_function(report: Report) -> None:
    source = 'def total():\n    def inner():\n        """One.\n        """\n'
    source += "    class Inner:\n        def add(self):\n"
    source += '            """One.\n            """\n'
    files = SHOP | {"docs/api.md": "::: shop.cart\n", "shop/cart.py": source}
    lines = report(comment_budget, files, "shop/cart.py")
    assert [line.split()[2] for line in lines] == ["inner", "add"]


def test_members_false_renders_the_object_alone(report: Report) -> None:
    files = SHOP | {
        "docs/api.md": "::: shop.cart.Cart\n    options:\n      members: false\n",
        "shop/cart.py": f'class Cart:\n{LONG}\n    def add(self):\n        """One.\n        """\n',
    }
    (line,) = report(comment_budget, files, "shop/cart.py")
    assert line.split()[2] == "add"


@pytest.mark.parametrize(
    "source",
    [
        "def f():\n    return 1\n    # one\n    # two\n",
        'def f():\n    """One."""\n    """Two."""\n',
    ],
)
def test_what_the_budget_does_not_reach(report: Report, source: str) -> None:
    assert report(comment_budget, {"a.py": source}) == []


def test_a_star_reexport_is_not_followed(report: Report) -> None:
    files = SHOP | {
        "docs/api.md": "::: shop.Cart\n",
        "shop/__init__.py": "from shop.cart import *\n",
        "shop/cart.py": f"class Cart:\n{LONG}",
    }
    assert len(report(comment_budget, files, "shop/cart.py")) == 1
