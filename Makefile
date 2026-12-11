RUFF := uvx ruff@0.17.6

.PHONY: ci hooks

# Same commands as .github/workflows/tests.yml (needs uv; deps: pip install -e ".[dev]").
ci:
	$(RUFF) check
	$(RUFF) format --check
	pytest -q

# Point git at the tracked .githooks/ directory (pre-push runs make ci).
hooks:
	git config core.hooksPath .githooks
