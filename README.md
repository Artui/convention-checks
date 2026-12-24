# convention-checks

[pre-commit](https://pre-commit.com) hooks for conventions a linter does not
cover: how much comment a definition may carry, one export per file, named
for it, no Django signals, actions pinned to a commit, a CHANGELOG a merge has not rearranged, and
four text guards. Each message says what is wrong, where, and what to do.

## Usage

Add the repository to `.pre-commit-config.yaml` with the hooks you want:

```yaml
repos:
  - repo: https://github.com/Artui/convention-checks
    rev: v0.4.0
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
| [`one-export`](#one-export) | a second public top-level class or function, or a file not named for its only one | `.py` files outside `tests/`, `docs/`, `examples/`, `scripts/` |
| [`no-django-signals`](#no-django-signals) | an import of a Django signal module or signal | the same |
| [`pinned-actions`](#pinned-actions) | a `uses:` without a commit SHA and its version | workflows and every `action.yml` |
| [`check-changelog`](#check-changelog) | a missing, repeated or misplaced heading, section or entry | `CHANGELOG.md` |
| [`forbid-local-paths`](#text-guards) | a `/Users` or `/private/tmp` path, or the maintainer's username | every text file |
| [`forbid-plan-labels`](#text-guards) | an internal work-item id | every text file |
| [`forbid-marker-glyphs`](#text-guards) | emoji and marker glyphs | every text file |
| [`forbid-mypy-type-ignore`](#text-guards) | a mypy-style ignore comment | `.py` and `.pyi` files outside the same folders |

### comment-budget

`#` comments and docstrings count together, per definition:

- a module: 0 lines before its first statement, docstring included;
- a class: 3 lines, not counting its methods;
- a function or method: 1 line, counting comments directly above it.

```text
shop/cart.py:12: function total has 4 comment and docstring lines, and the budget is 1: keep the reason the code cannot show and delete the rest, without moving it elsewhere
```

Not counted:

- directives in the form a tool reads: `# noqa` with or without codes,
  `# pragma:`, the two type-checker `ignore` comments, the `# fmt:`, `# isort:`
  and `# ruff:` actions, a `# v1.2.3` pin and a `--8<--` snippet marker. A reason
  may follow, opened by `-`, an en or em dash, `(` or `#`; `pragma:` takes any text. Prose
  that only starts like a directive, such as `# pragmatic choice`, counts;
- a shebang on the first line, and a `# -*- coding: utf-8 -*-` line on the first
  two;
- files under `migrations/` and `.venv/`;
- a docstring your documentation renders. In a project with a `mkdocs.yml`, that
  is every object a `:::` directive under `docs/` names, and its public members
  unless `members:` lists them or is false in any YAML spelling, also inside
  `options: { }`. A definition inside a function is
  never rendered. A re-export is followed to its definition. The comments around
  the docstring still count.

Limits:

- comments after the last statement of a function are not counted against it;
- only the first string of a body is its docstring, so a second bare string is
  not counted;
- a name re-exported by `from module import *` is not followed, so its docstring
  counts.

### one-export

One public top-level class or function per file. A name defined twice, as an
overload or in both arms of an `if` or a `try`, counts once, and a name with a
leading underscore does not count. `utils.py`, `__init__.py`, `migrations/` and
`templatetags/` are exempt. `models.py` and `admin.py` are not: Django only needs
the import path, so each can be a package whose `__init__.py` re-exports.

A file with one export is named for it, in snake_case: `CartTotal` is in
`cart_total.py`.

```text
shop/total.py:4: CartTotal is the only public class or function here, so name the file cart_total.py (its underscores may differ), or rename the export; if this import path has to stay, make it a package that re-exports CartTotal from cart_total.py, or keep the file with --exempt=shop/total.py in the hook's args and the reason beside it
```

- Underscores are not compared, because an acronym or a compound has no single
  spelling: `AGUIConfig` may be in `ag_ui_config.py` or `agui_config.py`,
  `OAuthFlow` in `oauth_flow.py`, and `SelectorViewSet` in
  `selector_viewset.py`. `_cart.py` may hold `Cart`. Everything else must match,
  and the file name is lowercase.
- A file that an app has one of keeps its name: `apps.py`, `conf.py`,
  `settings.py`, `manage.py`, `__main__.py` and the modules of
  `management/commands/`. So does a test file, which a runner finds by its name:
  `conftest.py`, `tests.py`, `test_*.py` and `*_test.py`. Each still holds one export.
- A file named for a kind of thing does not, even with one export: `models.py`,
  `admin.py`, `views.py`, `selectors.py`, `checks.py`. Make it a package with a
  module per export, or name the file for its export.
- A file with no public class or function may have any name.

Exempt a file whose import path is documented by naming it, once per file. That
skips both checks:

```yaml
      - id: one-export
        args:
          # Documented as shop.testing, which holds three helpers.
          - --exempt=shop/testing.py
```

An exemption whose file does not exist fails the hook, so it leaves with the file.

### no-django-signals

Package code does its work on the write path rather than in a signal receiver.
The signal modules are `django.dispatch` and those of `django.core`,
`django.db.models`, `django.db.backends`, `django.contrib.auth` and
`django.test`. The hook reports these forms, in any scope:

- an `import` or `from ... import` of a signal module, or of a name in one;
- an attribute that reaches one from an imported name, such as `models.signals`.
  A name imported from two places counts as either;
- a name that `import *` brings from a Django package, such as `signals` from
  `django.db.models`. A parameter or a local variable of that name counts too;
- a string naming one, given to `__import__`, `import_module` or
  `import_string`, also under an imported alias. A relative name is resolved
  against a `package` written as a string;
- an attribute read from an `import_module`, `import_string` or `__import__` call;
- the signals reached outside those modules: `user_logged_in`,
  `user_logged_out` and `user_login_failed` of `django.contrib.auth`; the model
  signals `django.db.models.base` imports; and `file_changed` and
  `autoreload_started` of `django.utils.autoreload`.

Two things are not followed: `getattr`, and a name bound by assignment rather
than by an import, such as `m = models`. Signals that are not Django's, such as
Celery's, are not reported.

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
`@sha256:` digest, in a `uses:` or in the `image:` of a Docker `action.yml`. A
`uses:` the hook cannot read is reported rather than passed: an alias, one inside
`{ }` or `[ ]`, or a key written as `? uses` or with escapes.

Limits, because the hook reads lines rather than YAML:

- text that looks like a key is reported unless it is surely text. That is so in a
  comment on its own line, in a block opened by `|` or `>`, and in a quoted value
  that fills the rest of its key's line. A `uses:` in a quoted value over several
  lines is reported, so write that value as a block;
- a plain value with a line that begins with an unclosed quote is taken for a
  quoted one, so the text of the blocks after it is read and may be reported;
- inside `{ }` or `[ ]`, a plain value with a lone quote, such as `a 'b`, can hide
  a `uses:` after it on the same line;
- an `image:` whose value is an alias, or is on another line, is not seen.

### check-changelog

A released heading and an unreleased entry insert after the same line, so git
merges them without a conflict and files the entry under a published version.
In a [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) file, the hook
reports:

- a file with no `## [version]` heading at all;
- a version heading that appears twice;
- versions not listed newest first, compared by their release numbers, so a
  pre-release suffix is not ordered;
- `[Unreleased]` below a release;
- a `###` section that appears twice in one version;
- an entry that appears twice, byte for byte, whether `-` or `*` opens it. A rule
  such as `* * *` is not an entry;
- no `[Unreleased]` heading, when `HEAD` had one;
- an entry that was under `[Unreleased]` in `HEAD` and is now under a version
  `HEAD` already had;
- `[Unreleased]` with entries in `HEAD` and none now, when no version was added;
- after a merge, an entry under a version that the merged side has without that
  entry;
- after a merge, an entry that the merged side has under `[Unreleased]`, now under
  a version that the branch it was merged into has without that entry.

In a repository that releases several modules, a new `module/vX.Y.Z` tag under
`## Adapters` counts as a release. The two checks for an entry that left
`[Unreleased]` do not fail on that commit, and the first of the two for a merge is
off while the file has a tag that the merged side lacks.

Of the three that compare with `HEAD`, only the one for an emptied `[Unreleased]`
sees an entry reworded as it moves. They work at commit time. In CI the file is
`HEAD`, and they cannot fail.

The last two are for a merge. While one is in progress they compare with `HEAD`
and `MERGE_HEAD`, and when `HEAD` is a merge commit, with its two parents. A merge
without a conflict does not run git's `pre-commit` hook. It runs
`pre-merge-commit`, but before git records the merged side, so there the check
cannot see that merge. After a merge, run it by hand:

```bash
pre-commit run check-changelog --all-files
```

The first of the two cannot tell unreleased work from a released entry that one
side corrected, so it reports both, and the message says what to do for each.

The second leaves alone a branch that corrects a released entry. It cannot tell a
released version from one still being prepared, so it also reports an entry that
`main` brings into a release branch, under the version that branch is making. If
that release will hold the entry, leave it there. The report ends with the next
commit, and `SKIP=check-changelog` commits a merge that is still in progress.

In a pull request job, `HEAD` is the merge GitHub made of the pull request into its
target. The two checks need both parents of it, and `actions/checkout` fetches
neither by default, so fetch two commits deep:

```yaml
      - uses: actions/checkout@<commit SHA> # vX.Y.Z
        with:
          fetch-depth: 2
```

The job then reports a pull request whose entry would land under a release its
target has made. A release made after the job ran is not seen, and running the
job again checks the same merge again: before you merge the pull request, merge
the target branch into it locally and run the command above. The job also reports
a released entry corrected on the target branch, until the pull request is
updated.

Do not clear a report of an unreleased entry with GitHub's "Update branch". The
update files the entry under the release in the pull request itself, and the job
then passes with it there. Merge the target branch locally, run the command
above, and move the entry back under `[Unreleased]` before you push.

The check does not see:

- a rebase or a squash merge, which record no merged side;
- a merge whose parents are missing, as in a clone of depth 1;
- an entry that an earlier merge misfiled, such as an update of the pull request's
  branch, unless the merge it looks at also shows it;
- any branch of an octopus merge but the first.

### Text guards

These are patterns, and pre-commit prints the lines that match.
`forbid-local-paths` matches three things: `/Users` and `/private/tmp`, each
followed by a slash, and the maintainer's username. It does not match `/home`,
which is part of ordinary URLs, or `/tmp`. The labels and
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
