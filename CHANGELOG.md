# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.5.0] — 2026-12-24

`check-changelog` reports more than it did. When it reports an entry that the
merged side has under `[Unreleased]`, move the entry back there if the version it
is under is released. If that version is still being prepared and will hold the
entry, leave it there.

### Changed

- **`check-changelog`** also fails on an entry of the merged branch that a merge
  filed under a version of the branch it was merged into, such as a pull request
  that is behind a release. It names an entry only when the merged side has it
  under `[Unreleased]`, so a branch that corrects a released entry passes. It needs
  both parents of the merge: in a pull request job, set `fetch-depth: 2` on
  `actions/checkout`.

## [0.4.0] — 2026-12-24

`check-changelog` reports more than it did. When it reports an entry after a
merge, move the entry back under `[Unreleased]` if it is not released yet. If it
corrects a released entry, restore the merged side's text and make the correction
in a commit after the merge.

### Changed

- **`check-changelog`** also fails on an entry under a version that the merged
  side has without it. Before, it passed when the merged branch had just made
  that release, because the version was new to `HEAD`. It looks while a merge is
  in progress and when `HEAD` is a merge commit. A merge without a conflict does
  not run the `pre-commit` hook, so run
  `pre-commit run check-changelog --all-files` after one.

## [0.3.0] — 2026-12-22

`one-export` reports more than it did. When you raise `rev`, rename each file it
reports to the name in the message and update its imports and any string that
names it, or exempt the file.

### Changed

- **`one-export`** also fails on a file with one public top-level class or
  function that is not named for it in snake_case, and gives the expected name.
  Underscores are not compared, so `ag_ui_config.py` and `agui_config.py` both
  fit `AGUIConfig`. `apps.py`, `conf.py`, `settings.py`, `manage.py`,
  `__main__.py`, management commands, `conftest.py`, `tests.py`, `test_*.py`
  and `*_test.py` keep their names.

## [0.2.0] — 2026-12-22

Some hooks report more than they did. When you raise `rev`:

- pin a step that `pinned-actions` now reaches;
- shorten a docstring that `comment-budget` no longer takes for a rendered one;
- replace a signal that `no-django-signals` now sees, or exempt the file.

### Changed

- **`no-django-signals`** reports a signal brought by `import *` from a Django
  package, such as `signals` from `django.db.models`, and one read from an
  `__import__` call.

### Fixed

- **`pinned-actions`** reads the steps after a quoted value that runs over several
  lines, or after a comment on a list item, that ends like the start of a block.
  Before, it skipped them, and an unpinned `uses:` there passed.
- **`pinned-actions`** reads a line with an escaped quote or an unknown escape in a
  quoted key. Before, it reported the whole file as one it could not read.
- **`pinned-actions`** reads what follows on the line where a quoted value from a
  line above closes, so a `uses` key there in a flow is reported in most cases.
- **`pinned-actions`** no longer reports an `image:`, or a `uses` key in one of its
  unusual forms, inside a quoted value that fills the rest of its key's line.
- **`check-changelog`** no longer takes a rule written `* * *` or `- - -` for an
  entry, so two of them are not a repeated one.
- **`comment-budget`** reads every YAML spelling of a false `members:`, such as
  `off`, `no` and `FALSE`, and a `members:` inside `options: { }`. Before, the
  members counted as rendered.
- **`comment-budget`** accepts an en dash before the reason of a directive.

## [0.1.0] — 2026-12-22

### Added

- **`comment-budget`** fails on more comment and docstring lines than a module
  (0), a class (3) or a function (1) may carry. Directives in the form a tool
  reads are not counted, nor are docstrings that a mkdocs `:::` page renders,
  with re-exports followed.
- **`one-export`** fails on a second public top-level class or function in a file.
- **`no-django-signals`** fails on package code that imports a Django signal
  module or signal, reaches one by an attribute of an imported name, or names one
  to `__import__`, `import_module` or `import_string`. `getattr` and a name bound
  by assignment are not followed.
- **`pinned-actions`** fails on a `uses:` that is not a commit SHA with its full
  version in a comment, on a `uses:` it cannot read, and on a `docker://` image
  without a digest, also in a Docker `action.yml`.
- **`check-changelog`** fails on a CHANGELOG that a merge or a rebase rearranged
  without a conflict: no version heading, a repeated version, section or entry,
  versions out of order, and, compared with `HEAD`, a removed `[Unreleased]` or
  entries that left it for a published version.
- **`forbid-local-paths`, `forbid-plan-labels`, `forbid-marker-glyphs` and
  `forbid-mypy-type-ignore`**, four text guards.
- `one-export` and `no-django-signals` take `--exempt=PATH`, once per file. An
  exemption for a file that does not exist fails the hook.
- The Python hooks fail when they are given no file, and report a file they
  cannot parse, so neither reads as a pass.

[Unreleased]: https://github.com/Artui/convention-checks/compare/v0.5.0...HEAD
[0.5.0]: https://github.com/Artui/convention-checks/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/Artui/convention-checks/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Artui/convention-checks/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Artui/convention-checks/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Artui/convention-checks/releases/tag/v0.1.0
