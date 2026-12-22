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
    ("path", "source"),
    [
        ("a.py", ""),
        ("a.py", "def _helper(): ...\nclass _Private: ...\n"),
        ("only.py", "LIMIT = 3\nOTHER = 4\n\ndef only(): ...\n"),
        ("only.py", "def only(): ...\ndef _helper(): ...\nclass _Private: ...\n"),
        (
            "only.py",
            "class Only:\n    def one(self): ...\n    def two(self): ...\n    class Inner: ...\n",
        ),
        ("only.py", "def only():\n    def inner(): ...\n    class Local: ...\n"),
        ("f.py", "@overload\ndef f(a: int): ...\n@overload\ndef f(a: str): ...\ndef f(a): ...\n"),
        ("f.py", "if NEW:\n    def f(): ...\nelse:\n    def f(): ...\n"),
        (
            "c.py",
            "try:\n    class C: ...\nexcept E:\n    class C: ...\nelse:\n    class C: ...\n",
        ),
    ],
)
def test_one_export_passes(report: Report, path: str, source: str) -> None:
    assert report(one_export, {path: source}) == []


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


def test_a_file_not_named_for_its_export_is_reported_at_the_export(report: Report) -> None:
    source = "LIMIT = 3\n\n\nclass CartTotal: ...\n"
    (line,) = report(one_export, {"shop/total.py": source})
    assert line.startswith("shop/total.py:4: CartTotal is the only public class or function here")
    assert "name the file cart_total.py" in line
    assert "re-exports CartTotal from cart_total.py" in line
    assert "--exempt=shop/total.py" in line


def test_a_second_export_is_reported_without_a_name(report: Report) -> None:
    (line,) = report(one_export, {"shop/cart.py": TWO})
    assert "name the file" not in line


@pytest.mark.parametrize(
    ("definition", "expected"),
    [
        ("def total(): ...", "total"),
        ("async def cart_total(): ...", "cart_total"),
        ("class HTMLTransport: ...", "html_transport"),
        ("class CartJSON: ...", "cart_json"),
        ("class CartJSONField: ...", "cart_json_field"),
        ("class OAuthFlow: ...", "oauth_flow"),
        ("class McpOAuthFlow: ...", "mcp_oauth_flow"),
        ("class Http2Client: ...", "http2_client"),
        ("class SubAgent: ...", "sub_agent"),
        ("def parse_JSON(): ...", "parse_json"),
        ("class Import: ...", "import_"),
    ],
)
def test_the_expected_name(report: Report, definition: str, expected: str) -> None:
    (line,) = report(one_export, {"wrong.py": definition})
    assert f"name the file {expected}.py (" in line
    assert report(one_export, {f"{expected}.py": definition}) == []


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("ag_ui_config.py", "AGUIConfig"),
        ("agui_config.py", "AGUIConfig"),
        ("oauth_flow.py", "OAuthFlow"),
        ("o_auth_flow.py", "OAuthFlow"),
        ("openai_backend.py", "OpenAIBackend"),
        ("cart_viewset.py", "CartViewSet"),
        ("_cart.py", "Cart"),
    ],
)
def test_underscores_are_not_compared(report: Report, path: str, name: str) -> None:
    assert report(one_export, {path: f"class {name}: ...\n"}) == []


@pytest.mark.parametrize("path", ["Cart.py", "carts.py", "my_cart.py", "cart-.py"])
def test_other_differences_are_reported(report: Report, path: str) -> None:
    assert len(report(one_export, {path: "class Cart: ...\n"})) == 1


@pytest.mark.parametrize(
    "path",
    [
        "shop/__main__.py",
        "shop/apps.py",
        "shop/conf.py",
        "shop/settings.py",
        "manage.py",
        "shop/management/commands/close_carts.py",
        "shop/conftest.py",
        "shop/tests.py",
        "shop/test_cart.py",
        "shop/cart_test.py",
    ],
)
def test_a_one_off_name_is_kept_and_still_holds_one_export(report: Report, path: str) -> None:
    assert report(one_export, {path: "class Command: ...\n"}) == []
    assert len(report(one_export, {path: TWO})) == 1


@pytest.mark.parametrize(
    "path",
    [
        "shop/models.py",
        "shop/admin.py",
        "shop/views.py",
        "shop/selectors.py",
        "shop/checks.py",
        "shop/commands/close_carts.py",
        "shop/management/close_carts.py",
        "shop/management/helpers/close_carts.py",
        "shop/latest_cart.py",
        "shop/testing.py",
        "shop/my_tests.py",
        "management/commands/shared/close_carts.py",
    ],
)
def test_names_that_are_not_one_off(report: Report, path: str) -> None:
    assert len(report(one_export, {path: "class Command: ...\n"})) == 1


@pytest.mark.parametrize(
    "path",
    ["shop/utils.py", "shop/__init__.py", "shop/migrations/0001.py", "shop/templatetags/shop.py"],
)
def test_exempt_places_are_not_checked_for_their_name(report: Report, path: str) -> None:
    assert report(one_export, {path: "class Cart: ...\n"}) == []


def test_an_exempt_file_keeps_its_name(report: Report) -> None:
    files = {"testing.py": "class Cart: ...\n"}
    assert report(one_export, files, "--exempt=testing.py", "testing.py") == []
