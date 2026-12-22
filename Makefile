.PHONY: help init check test hooks lint lint-fix format format-check type-check release-bump

help:
	@echo "Available targets:"
	@echo "  init           Sync deps (all groups) and install pre-commit hooks"
	@echo "  check          Run lint, format-check, test and hooks: what CI runs"
	@echo "  hooks          Run every pre-commit hook over every file"
	@echo "  test           Run pytest with coverage (100% line and branch required)"
	@echo "  lint           Run ruff check + ty check"
	@echo "  lint-fix       Auto-fix lint issues with ruff"
	@echo "  format         Format with ruff"
	@echo "  format-check   Verify formatting (CI runs this; lint does not)"
	@echo "  type-check     Run ty over the package"
	@echo "  release-bump   Bump pyproject.toml + CHANGELOG. Usage: make release-bump VERSION=X.Y.Z"

init:
	uv sync --all-groups
	uv run pre-commit install

check: lint format-check test hooks

test:
	uv run pytest

hooks:
	uv run pre-commit run --all-files

lint:
	uv run ruff check .
	uv run ty check convention_checks

lint-fix:
	uv run ruff check --fix .

format:
	uv run ruff format .

format-check:
	uv run ruff format --check --diff .

type-check:
	uv run ty check convention_checks

# The release itself is release.yml, on the merge to main that carries the bump.
# The lock records the project's own version, so it is relocked with it, by the
# uv that writes the revision the lock already has.
release-bump:
	@if [ -z "$(VERSION)" ]; then \
		echo "Usage: make release-bump VERSION=X.Y.Z"; exit 1; \
	fi
	uvx bump-my-version bump --new-version "$(VERSION)" patch
	uvx uv@0.14.0 lock
	@echo ""
	@echo "Bumped to $(VERSION). Review with 'git diff', then commit on release/$(VERSION) and open a PR."
