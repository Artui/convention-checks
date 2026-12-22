# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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

[Unreleased]: https://github.com/Artui/convention-checks/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Artui/convention-checks/releases/tag/v0.1.0
