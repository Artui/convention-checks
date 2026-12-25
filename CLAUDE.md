# convention-checks

Shared pre-commit hooks, pinned by tag from other repositories. The package
`convention_checks` has one module per Python hook, and `.pre-commit-hooks.yaml` is
the public interface: ids, default scopes and patterns. The README describes the
rules; this file covers how to change them.

It must never have a runtime dependency. pre-commit builds the package in every
consumer, on whatever Python runs pre-commit there, from 3.10 up.

## Commands

- `make check` runs what CI runs: lint, format, tests at 100% line and branch
  coverage, and every hook over every file.
- `uv run pytest tests/test_one_export.py --no-cov` runs one file.
- `uv run pytest tests/test_pre_commit.py --no-cov` builds the package from the
  working tree and runs the hooks through a real pre-commit. It needs the network.

## Boundaries and decisions

- **A change to a rule breaks consumers' CI when they raise `rev`.** A hook that
  reports more than it did is a minor version with a CHANGELOG entry that says
  what to fix, never a patch.
- **"Could not check" is never a pass.** No file given, a file that does not
  parse, a `uses:` the parser cannot read and an exemption for a missing file all
  fail. `run_hook` holds the shared cases; a hook reports its own.
- **The messages are the documentation.** Consumers have deleted the prose for
  these rules, so a message says what is wrong and what to do, and `run_hook` adds
  the path and line. A pygrep hook cannot print a message, so its `name` says what
  to do.
- **The patterns of the pygrep hooks are fixed**, not configured by flags. They
  start from the ones consumers used before and differ in three places. One
  consumer also forbids a label of its own, which is not here.
  `forbid-local-paths` also matches `/private/tmp` followed by a slash.
  `forbid-mypy-type-ignore` also matches the comment written without its space,
  and reads `.pyi` files. pygrep matches bytes, so the glyphs are an alternation: in a
  character class, each byte of a glyph would match on its own and flag ordinary
  punctuation.
- **`pinned-actions` reads lines, not YAML**, because the standard library has no
  YAML parser. When a form is unclear it reports it. Do not make it guess. It
  follows an open quote from line to line, and a misread quote must never hide a
  step: an open one only stops a block from opening and adds places to look. Text
  that looks like a key is dropped in one case, a simple key whose quoted value
  fills the rest of its line. An `image:` given by an alias or on another line is
  not seen, and the README says so.
- **`comment-budget` counts rendered docstrings as free**, because they are the
  API reference. `RenderedDocstrings` follows re-exports to the definition, so a
  page may name the public import path.
- **`one-export` compares a file's name without its underscores**, because an
  acronym has no single snake_case spelling. Do not make it stricter: the
  message gives one spelling and accepts the others.
- **Only one-off files keep a name that is not their export's**: `apps.py`,
  `conf.py`, `settings.py`, `manage.py`, `__main__.py`, management
  commands, and the test files a runner finds by name.
  A file named for a kind of thing, such as `models.py` or `checks.py`, is meant
  to be a package.
- **Some CHANGELOG checks compare with `HEAD`**, so they can only fail at commit
  time. They cannot be made to work in CI without a base revision. The two for a
  merge compare with its parents, `HEAD` and `MERGE_HEAD` or `HEAD^1` and `HEAD^2`,
  so they also work on a committed merge. A missing parent passes unchecked, because
  a clone of depth 1, the default in CI, lacks both. The README lists what else it cannot see.

## Traps

- `files` and `exclude` in a consumer's configuration replace the manifest's.
  Anything that must hold whatever the consumer sets, such as skipping
  `migrations/`, belongs in the module.
- This repository's `.pre-commit-config.yaml` repeats the hooks as local ones, so
  that they run from the working tree and not from the last release.
  `tests/test_manifest.py` fails when the two differ; change both.
- A test that writes a forbidden string as a literal fails this repository's own
  text guards. Build it from parts, as `tests/test_pre_commit.py` does.

## Releases

A merge to `main` whose `pyproject.toml` version has no tag is released:
`release.yml` tags it and publishes the notes from the CHANGELOG. Prepare one with
`make release-bump VERSION=X.Y.Z` on a branch. Consumers move only when they raise
`rev`.

Branch and open a PR; the maintainer merges.
