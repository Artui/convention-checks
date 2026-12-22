from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path


def run_hook(
    name: str,
    summary: str,
    check: Callable[[str], Iterable[tuple[int, str]]],
    argv: Sequence[str] | None = None,
    *,
    exemptible: bool = False,
) -> int:
    """Print every problem ``check`` finds and return the exit status; no files is an error."""
    parser = argparse.ArgumentParser(prog=name, description=summary)
    parser.add_argument("files", nargs="*", metavar="FILE")
    parser.set_defaults(exempt=[])
    if exemptible:
        parser.add_argument("--exempt", action="append", metavar="PATH", help="a file to skip")
    options = parser.parse_args(argv)
    if not options.files:
        parser.error("no file given, so nothing was checked and this is not a pass; name one")

    problems = [
        f"--exempt={path}: there is no such file; remove the exemption or correct its path"
        for path in options.exempt
        if not Path(path).is_file()
    ]
    exempt = {Path(path) for path in options.exempt}
    for file in options.files:
        if Path(file) in exempt:
            continue
        try:
            problems += [f"{file}:{line}: {message}" for line, message in check(file)]
        except (OSError, SyntaxError, ValueError) as error:
            line = getattr(error, "lineno", None) or 1
            problems.append(
                f"{file}:{line}: not checked, this Python cannot read it ({error}); fix the file, "
                "or set the hook's language_version to a Python that reads its syntax"
            )
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0
