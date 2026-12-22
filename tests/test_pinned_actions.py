from __future__ import annotations

import pytest

from convention_checks.pinned_actions import pinned_actions
from tests.conftest import Report

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
PINNED = f"actions/checkout@{SHA}"
DIGEST = "docker://alpine@sha256:" + "a" * 64


@pytest.mark.parametrize(
    "line",
    [
        f"- uses: {PINNED} # v7.0.1",
        f"  -   uses: {PINNED}   #v7.0.1  ",
        f"uses: '{PINNED}' # v7.0.1",
        f'- uses: "{PINNED}" # v7.0.1',
        f"'uses': {PINNED} # v7.0.1",
        f'- "uses" : {PINNED} # v7.0.1',
        f"uses: owner/repo/.github/workflows/build.yml@{SHA} # v1.2.3-rc.1",
        f"- &checkout uses: {PINNED} # v7.0.1",
        "- uses: ./",
        "- uses: ./.github/actions/setup # ours",
        f"- uses: {DIGEST}",
        "# uses: actions/checkout@v7",
        "- name: a # {uses: actions/checkout@v7}",
        "- name: 'reads {uses: x} literally'",
        '- name: "reads \\"{uses: x} literally"',
        "- run: echo refuses: nothing",
        "reuses: actions/checkout@v7",
        "# [uses: actions/checkout@v7]",
        "# {? uses}",
        "branches: [main]",
        "? used",
        '"a\\tkey": x',
        'run: echo "us\\x65s: x"',
        "image: docker://alpine",
        '- "say \\": hi"',
        '- "a\\q\\x6": x',
        '- "us\\x65"',
        '- name: "a, {? uses} literally"',
        "- name: 'a, \"us\\x65s\": x'",
    ],
)
def test_a_pinned_or_unrelated_line_passes(report: Report, line: str) -> None:
    assert report(pinned_actions, {"ci.yml": f"{line}\n"}) == []


@pytest.mark.parametrize(
    "reference",
    [
        "actions/checkout",
        "actions/checkout@v7",
        "actions/checkout@v7.0.1",
        "actions/checkout@main",
        f"actions/checkout@{SHA[:12]}",
        f"actions/checkout@{SHA}0",
        f"checkout@{SHA}",
        f"../checkout@{SHA[:-1]}",
    ],
)
@pytest.mark.parametrize("form", ["- uses: {}", "uses: '{}' # v7.0.1", '- "uses": "{}"'])
def test_a_reference_that_can_move(report: Report, reference: str, form: str) -> None:
    (line,) = report(pinned_actions, {"ci.yml": f"jobs:\n  {form.format(reference)}\n"})
    assert line.startswith(f"ci.yml:2: '{reference}' is not a commit SHA")
    assert f"write 'uses: {reference.partition('@')[0]}@<40-hex commit SHA> # vX.Y.Z'" in line


@pytest.mark.parametrize(
    "comment", ["", " # v7", " # v7.0", " # 7.0.1", " # main", " # v7.0.1.2", " # was v7.0.1"]
)
def test_a_pin_without_its_full_version(report: Report, comment: str) -> None:
    (line,) = report(pinned_actions, {"ci.yml": f"- uses: {PINNED}{comment}\n"})
    assert line.startswith("ci.yml:1: actions/checkout is pinned without its full version")
    assert "end the line with '# vX.Y.Z'" in line


@pytest.mark.parametrize("tag", ["", ":3.20", "@sha256:abc", "@sha256:" + "a" * 65])
def test_an_image_without_a_digest(report: Report, tag: str) -> None:
    (line,) = report(pinned_actions, {"action.yml": f"- uses: docker://alpine{tag}\n"})
    assert line.startswith(f"action.yml:1: docker://alpine{tag} names an image")


@pytest.mark.parametrize(
    "line",
    [
        "- uses:",
        "- uses: # v7.0.1",
        "- uses: *checkout",
        "- uses: &checkout actions/checkout@v7",
        "- uses: !!str actions/checkout@v7",
        "- uses: >-",
        "- uses: |",
        f"- uses: {PINNED} }}",
        f"- {{uses: {PINNED}}}",
        f'- {{name: "a #1", "uses": {PINNED}}}',
        f"- {{name: don't, uses: {PINNED}}}",
        "steps: [uses: a/b@v4]",
        "steps: [ 'uses': a/b@v4 ]",
        "? uses",
        "- ? uses  # why",
        "? 'uses'",
        "- {? uses: a/b@v4}",
        '- "us\\x65s": a/b@v4',
        '"\\u0075ses": a/b@v4',
        '? "us\\x65s"',
        '- {name: a, "us\\x65s": a/b@v4}',
        '- {name: "say \\"", "\\U00000075\\u0073e\\x73": a/b@v4}',
        '- {name: "a", ? uses: a/b@v4}',
    ],
)
def test_a_form_that_cannot_be_read_is_not_a_pass(report: Report, line: str) -> None:
    (found,) = report(pinned_actions, {"ci.yml": f"{line}\n"})
    assert found.startswith("ci.yml:1: this uses: cannot be read; write it on a line of its own")


@pytest.mark.parametrize(
    "opening",
    [
        "- run: |",
        "- run: >-",
        "- run: |2+  # why",
        "- 'run': |",
        "- c#: |",
        "- &a run: &b |",
        "- |",
        "- - >",
    ],
)
def test_the_text_of_a_block_is_not_a_step(report: Report, opening: str) -> None:
    text = f"steps:\n  {opening}\n\n        uses: actions/checkout@v7\n\n        uses: a/b@v1\n"
    assert report(pinned_actions, {"ci.yml": text}) == []


def test_the_text_of_a_list_item_starts_right_of_its_dash(report: Report) -> None:
    text = "- |\n  uses: a/b@v1\n- - |\n    uses: a/b@v1\n"
    assert report(pinned_actions, {"ci.yml": text}) == []


def test_an_empty_reference_is_not_a_pass(report: Report) -> None:
    (line,) = report(pinned_actions, {"ci.yml": "- uses: ''\n"})
    assert line.startswith("ci.yml:1: '' is not a commit SHA")


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("- run: |\n    echo\n  uses: a/b@v1\n", 3),
        ("- run: |\n\n  uses: a/b@v1\n", 3),
        ("- |\n  text\n- uses: a/b@v1\n", 3),
        ("run:\n  |\n  text\nuses: a/b@v1\n", 4),
        ("- name: a or |\n    uses: a/b@v1\n", 2),
        ("- name: 'a: |'\n  uses: a/b@v1\n", 2),
        ("- # why: |\n  uses: a/b@v1\n", 2),
        ("- run: |\n    one\n- run: |\n    two\n- uses: a/b@v1\n", 5),
    ],
)
def test_a_step_after_a_block_is_read(report: Report, text: str, number: int) -> None:
    (line,) = report(pinned_actions, {"ci.yml": text})
    assert line.startswith(f"ci.yml:{number}: 'a/b@v1' is not a commit SHA")


@pytest.mark.parametrize(
    "form",
    [
        "  image: {}",
        "  image: '{}'",
        '  image: "{}"  # why',
        "  'image': {}",
        "  image: &i {}",
        "- image: {}",
        "runs: {{using: docker, image: {}}}",
        "runs: {{using: 'docker', \"image\": '{}'}}",
    ],
)
@pytest.mark.parametrize("name", ["action.yml", "shop/action.yaml"])
def test_a_docker_action_image(report: Report, form: str, name: str) -> None:
    pinned = {name: f"runs:\n{form.format(DIGEST)}\n"}
    assert report(pinned_actions, pinned) == []
    (line,) = report(pinned_actions, {name: f"runs:\n{form.format('docker://alpine:3')}\n"})
    assert line.startswith(f"{name}:2: docker://alpine:3 names an image")


@pytest.mark.parametrize(
    "line",
    [
        "  image: Dockerfile",
        "  # image: docker://alpine",
        "  image:",
        "  base-image: docker://alpine",
        'description: "Runs it, image: docker://alpine"',
        "description: 'Runs it, image: docker://alpine'",
        "description: Runs it # {image: docker://alpine}",
    ],
)
def test_what_is_not_a_docker_image_reference(report: Report, line: str) -> None:
    assert report(pinned_actions, {"action.yml": f"runs:\n{line}\n"}) == []


@pytest.mark.parametrize(
    "value",
    [
        'run: "one\nx: |\n      two"',
        "run: 'one\nx: |\n      two'",
        "run: 'it''s\nx: |\n      two'",
        "run: 'one\nit''s\nx: |\n      two'",
        'run: "a \\" b\nx: |\n      two"',
        'run: "one\n\\"\nx: |\n      two"',
        'run: "one\n# two\nx: |\n      three"',
        'run: &a "one\nx: |\n      two"',
        'run:\n      "one\nx: |\n      two"',
        '"say \\": |\n      two"',
        'with: {a: "b", c: "one\nx: |\n      two"}',
        'with: ["one", "two\nthree", "four\nx: |\n      five"]',
    ],
)
def test_a_quoted_value_over_several_lines_hides_no_step(report: Report, value: str) -> None:
    text = f"steps:\n  - {value}\n  - uses: a/b@v1\n"
    (line,) = report(pinned_actions, {"ci.yml": text})
    assert line.startswith(f"ci.yml:{text.count(chr(10))}: 'a/b@v1' is not a commit SHA")


@pytest.mark.parametrize(
    "value",
    [
        '"one\n    two"',
        "'it''s'",
        '"a \\" b"',
        "don't",
        'echo "one',
        "a # it's \"open",
        "[a, 'b'] # it's",
    ],
)
def test_a_block_after_a_closed_quote_is_still_text(report: Report, value: str) -> None:
    text = f"steps:\n  - name: {value}\n    run: |\n      uses: a/b@v1\n"
    assert report(pinned_actions, {"ci.yml": text}) == []


@pytest.mark.parametrize("quote", ["'", '"'])
def test_a_step_named_inside_a_long_quoted_value_is_reported(report: Report, quote: str) -> None:
    text = f"- run: {quote}one\n  uses: a/b@v1\n  two{quote}\n"
    assert len(report(pinned_actions, {"ci.yml": text})) == 1
