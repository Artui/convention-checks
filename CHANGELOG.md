# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] — 2026-12-22

### Added

- **`comment-budget`** fails on more comment and docstring lines than a module
  (0), a class (3) or a function (1) may carry. Docstrings that a mkdocs `:::`
  page renders are not counted, with re-exports followed.
- **`one-export`** fails on a second public top-level class or function in a file.
- **`no-django-signals`** fails on package code that reaches a Django signal
  module, however it imports it.
- **`pinned-actions`** fails on a `uses:` that is not a commit SHA with its full
  version in a comment, and on a `docker://` image without a digest.
- **`check-changelog`** fails on a CHANGELOG that a merge or a rebase rearranged
  without a conflict: a repeated version, section or entry, or entries lost from
  `[Unreleased]`.
- **`forbid-local-paths`, `forbid-plan-labels`, `forbid-marker-glyphs` and
  `forbid-mypy-type-ignore`**, four text guards.
- `one-export` and `no-django-signals` take `--exempt=PATH`, once per file. An
  exemption for a file that does not exist fails the hook.
- The Python hooks fail when they are given no file, and report a file they
  cannot parse, so neither reads as a pass.

[Unreleased]: https://github.com/Artui/convention-checks/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Artui/convention-checks/releases/tag/v0.1.0
