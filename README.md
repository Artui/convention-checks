# convention-checks

[pre-commit](https://pre-commit.com) hooks for conventions a linter does not
cover: how much comment a definition may carry, one export per file, no Django
signals, actions pinned to a commit, a CHANGELOG a merge has not rearranged, and
four text guards. Each message says what is wrong, where, and what to do.

## Usage

Add the repository to `.pre-commit-config.yaml` with the hooks you want:

```yaml
repos:
  - repo: https://github.com/Artui/convention-checks
    rev: v0.1.0
    hooks:
      - id: comment-budget
      - id: one-export
      - id: no-django-signals
      - id: pinned-actions
      - id: check-changelog
      - id: forbid-local-paths
      - id: forbid-plan-labels
      - id: forbid-marker-glyphs
      - id: forbid-mypy-type-ignore
```

`pre-commit autoupdate --repo https://github.com/Artui/convention-checks` moves
`rev` to the newest release. A tag can be moved, so to pin the commit instead,
add `--freeze`, which writes the SHA with the version as a comment.

A hook on a contributor's machine runs only if they installed it, so run them in
CI too:

```yaml
      - run: uvx pre-commit run --all-files
```

The Python hooks need Python 3.10 or newer and install nothing else.

## Hooks

| Id | Fails on | Reads by default |
| --- | --- | --- |
| [`comment-budget`](#comment-budget) | more comment and docstring lines than the budget | every `.py` file |
| [`one-export`](#one-export) | a second public top-level class or function | `.py` files outside `tests/`, `docs/`, `examples/`, `scripts/` |
| [`no-django-signals`](#no-django-signals) | an import of a Django signal module | the same |
| [`pinned-actions`](#pinned-actions) | a `uses:` without a commit SHA and its version | workflows and every `action.yml` |
| [`check-changelog`](#check-changelog) | a repeated heading, section or entry; lost entries | `CHANGELOG.md` |
| [`forbid-local-paths`](#text-guards) | a path into a home directory, or the maintainer's username | every text file |
| [`forbid-plan-labels`](#text-guards) | an internal work-item id | every text file |
| [`forbid-marker-glyphs`](#text-guards) | emoji and marker glyphs | every text file |
| [`forbid-mypy-type-ignore`](#text-guards) | a mypy-style ignore comment | as `one-export` |

### comment-budget

`#` comments and docstrings count together, per definition:

- a module: 0 lines before its first statement, docstring included;
- a class: 3 lines, not counting its methods;
- a function or method: 1 line, counting comments directly above it.

```text
shop/cart.py:12: function total has 4 comment and docstring lines, and the budget is 1: keep the reason the code cannot show and delete the rest, without moving it elsewhere
```

Not counted:

- directives, such as `# noqa`, `# pragma`, `# ty:`, `# fmt:` and a `# v1.2.3`
  pin;
- files under `migrations/` and `.venv/`;
- a docstring your documentation renders. In a project with a `mkdocs.yml`, that
  is every object a `:::` directive under `docs/` names, and its public members
  unless `members:` lists them. A re-export is followed to its definition. The
  comments around the docstring still count.

### one-export

One public top-level class or function per file. A name defined twice, as an
overload or in both arms of an `if` or a `try`, counts once, and a name with a
leading underscore does not count. `utils.py`, `__init__.py`, `migrations/` and
`templatetags/` are exempt. `models.py` and `admin.py` are not: Django only needs
the import path, so each can be a package whose `__init__.py` re-exports.

Exempt a file whose import path is documented by naming it, once per file:

```yaml
      - id: one-export
        args:
          # Documented as shop.testing, which holds three helpers.
          - --exempt=shop/testing.py
```

An exemption whose file does not exist fails the hook, so it leaves with the file.

### no-django-signals

Package code does its work on the write path rather than in a signal receiver.
The hook reports every way to reach `django.dispatch` and the signal modules of
`django.core`, `django.db.models`, `django.db.backends`, `django.contrib.auth`
and `django.test`: an import of the module, of a name in it, through an attribute
such as `models.signals`, or by a string given to `import_module`. Signals that are not
Django's, such as Celery's, are not reported.

```yaml
      - id: no-django-signals
        args:
          # m2m_changed is the only thing that sees this write.
          - --exempt=shop/tags/track_tags.py
```

### pinned-actions

A tag can be moved to other code, which then runs with the workflow's token. So
every `uses:` names a 40-character commit SHA, and ends with the full version,
which Dependabot reads:

```yaml
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
```

A path starting with `./` needs no pin, and a `docker://` image needs its
`@sha256:` digest. A `uses:` the hook cannot read, such as an alias, or one inside
`{ }`, is reported rather than passed.

### check-changelog

A released heading and an unreleased entry insert after the same line, so git
merges them without a conflict and files the entry under a published version.
In a [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) file, the hook
reports:

- a version heading that appears twice;
- a `###` section that appears twice in one version;
- an entry that appears twice, byte for byte;
- `[Unreleased]` with entries in `HEAD` and none now, when no version was added.
  In a repository that releases several modules, a new `module/vX.Y.Z` tag under
  `## Adapters` counts as a version.

The last one compares with `HEAD`, so it works at commit time. In CI the file is
`HEAD`, and only the first three can fail.

### Text guards

These are patterns, and pre-commit prints the lines that match. The labels and
the username are those of the repositories the guards were written for. To use
other ones, override `entry` with your own pattern:

```yaml
      - id: forbid-local-paths
        entry: '/home/|/Volumes/'
```

To forbid one more label, add a hook beside the shared one instead of copying its
pattern:

```yaml
  - repo: local
    hooks:
      - id: forbid-shop-labels
        name: no SHOP work-item ids
        entry: '(?<![A-Za-z0-9])SHOP-\d'
        language: pygrep
        types: [text]
        exclude: '^\.pre-commit-config\.yaml$'
```

## Scoping a hook

`files` and `exclude` in your configuration replace the hook's own, they do not
add to them. Repeat the default when you extend it:

```yaml
      - id: one-export
        exclude: '(^|/)(tests|docs|examples|scripts|tools)/'
      - id: forbid-mypy-type-ignore
        files: '^shop/'
```

## Exit status

| Status | Meaning |
| --- | --- |
| 0 | Every file given is clean. |
| 1 | Something was reported. A file this Python cannot parse, or an exemption for a missing file, is reported too. |
| 2 | No file was given, or an argument is wrong. Nothing was checked, so it is not a pass. |

pre-commit runs the hooks on its default Python. If a file uses newer syntax than
that Python reads, set `language_version` on the hook.

## License

MIT
