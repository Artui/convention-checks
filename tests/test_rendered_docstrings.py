from __future__ import annotations

from pathlib import Path

import pytest

from convention_checks.rendered_docstrings import RenderedDocstrings


def _rendered(root: Path, page: str, modules: dict[str, str] | None = None) -> RenderedDocstrings:
    (root / "docs" / "reference").mkdir(parents=True)
    (root / "docs" / "reference" / "api.md").write_text(page, encoding="utf-8")
    for name, source in (modules or {}).items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(source, encoding="utf-8")
    return RenderedDocstrings(root)


def test_a_project_without_pages_renders_nothing(tmp_path: Path) -> None:
    assert not RenderedDocstrings(tmp_path).shows("shop.Cart")


def test_a_named_object_and_its_public_members(tmp_path: Path) -> None:
    rendered = _rendered(tmp_path, "::: shop.Cart\n")
    assert rendered.shows("shop.Cart")
    assert rendered.shows("shop.Cart.add")
    assert not rendered.shows("shop.Cart._add")
    assert not rendered.shows("shop.Cart.add._inner")
    assert not rendered.shows("shop.Order")
    assert not rendered.shows("shop")


@pytest.mark.parametrize(
    "members",
    [
        "    options:\n      members: [add, drop]\n",
        "    options: {members: [add, drop]}\n",
        "    options: {heading_level: 3, 'members': [add, drop], filters: [total]}  # two\n",
        "    options:\n      members:\n        - add\n        - drop\n",
        "    options:\n\n      members:\n        - add\n        - drop\n      heading_level: 3\n",
    ],
)
def test_listed_members_are_the_only_ones(tmp_path: Path, members: str) -> None:
    rendered = _rendered(tmp_path, f"::: shop.Cart\n{members}\nText.\n")
    assert rendered.shows("shop.Cart")
    assert rendered.shows("shop.Cart.add")
    assert rendered.shows("shop.Cart.drop")
    assert not rendered.shows("shop.Cart.total")


@pytest.mark.parametrize(
    "form", ["\n      members: {}", " {{members: {}}}", " {{a: 1, members: {}}}"]
)
@pytest.mark.parametrize(
    "value", ["false", "False", "FALSE", "no", "No", "NO", "off", "Off", "OFF", "[]"]
)
@pytest.mark.parametrize("comment", ["", "  # the class alone"])
def test_members_false_lists_none(tmp_path: Path, form: str, value: str, comment: str) -> None:
    option = form.format(value)
    rendered = _rendered(tmp_path, f"::: shop.Cart\n    options:{option}{comment}\n")
    assert rendered.shows("shop.Cart")
    assert not rendered.shows("shop.Cart.add")
    assert not rendered.shows("shop.Cart.false")


@pytest.mark.parametrize(
    "options",
    [
        "\n      members: true",
        "\n      members: yes",
        " {members: true}",
        " {members: on, show_source: false}",
        " {inherited_members: false}",
    ],
)
def test_members_true_lists_none_of_them_apart(tmp_path: Path, options: str) -> None:
    rendered = _rendered(tmp_path, f"::: shop.Cart\n    options:{options}\n")
    assert rendered.shows("shop.Cart.add")


@pytest.mark.parametrize("after", ["\n", "Text.\n"])
def test_the_options_of_one_directive_end_with_it(tmp_path: Path, after: str) -> None:
    page = f"::: shop.Cart\n{after}::: shop.Order\n    members: [pay]\n"
    rendered = _rendered(tmp_path, page)
    assert rendered.shows("shop.Cart.anything")
    assert not rendered.shows("shop.Order.anything")


def test_a_trailing_blank_line_ends_the_page(tmp_path: Path) -> None:
    assert _rendered(tmp_path, "::: shop.Cart\n\n").shows("shop.Cart.add")


@pytest.mark.parametrize(
    "source",
    [
        "from shop.cart import Cart\n",
        "import ast\nfrom shop.other import Order, Refund\nfrom shop.cart import Cart\n",
        "from shop.cart import Basket as Cart\n",
        "from .cart import Cart\n",
        "from . import Cart\n",
        "from shop.middle import Cart\n",
        "class Order: ...\nfrom shop.cart import Cart\n",
    ],
)
def test_a_reexport_is_followed(tmp_path: Path, source: str) -> None:
    name = "Basket" if "Basket" in source else "Cart"
    rendered = _rendered(
        tmp_path,
        "::: shop.Cart\n",
        {
            "shop/__init__.py": source,
            "shop/cart.py": f"class {name}: ...\n",
            "shop/middle.py": "from shop.cart import Cart\n",
        },
    )
    assert rendered.shows("shop.Cart" if source.startswith("from . ") else f"shop.cart.{name}")


def test_a_member_of_a_reexport_is_followed(tmp_path: Path) -> None:
    rendered = _rendered(
        tmp_path,
        "::: shop.api.Cart.add\n",
        {
            "shop/api.py": "from .deep.cart import Cart\n",
            "shop/deep/cart.py": "from ..base import Cart\n",
            "shop/base.py": "class Cart: ...\n",
        },
    )
    assert rendered.shows("shop.base.Cart.add")
    assert not rendered.shows("shop.base.Cart")


@pytest.mark.parametrize(
    "source",
    [
        "class Cart: ...\nfrom shop.other import Cart\n",
        "def Cart(): ...\nfrom shop.other import Cart\n",
        "async def Cart(): ...\nfrom shop.other import Cart\n",
        "Cart = 1\n",
        "def broken(:\n",
        "from shop import Cart\n",
    ],
)
def test_a_name_that_leads_nowhere_stays_itself(tmp_path: Path, source: str) -> None:
    assert _rendered(tmp_path, "::: shop.Cart\n", {"shop/__init__.py": source}).shows("shop.Cart")


def test_a_module_that_cannot_be_decoded_is_left_to_its_own_check(tmp_path: Path) -> None:
    (tmp_path / "shop.py").write_bytes(b"NAME = 'caf\xe9'\n")
    assert _rendered(tmp_path, "::: shop.Cart\n").shows("shop.Cart")


def test_a_module_that_holds_a_null_byte_is_too(tmp_path: Path) -> None:
    rendered = _rendered(tmp_path, "::: shop.Cart\n", {"shop.py": "x = 1\0\n"})
    assert rendered.shows("shop.Cart")
