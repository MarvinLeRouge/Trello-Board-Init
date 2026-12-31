[🇫🇷 Version française](docs/i18n/fr/CONTRIBUTING.fr.md) | 🇬🇧 English version

---

# Contributing to Trello Board Init

This is primarily a personal project. External contributions (bug reports, fixes, small improvements) are welcome but limited in scope.

## Prerequisites

Python 3.14+. [uv](https://github.com/astral-sh/uv) is required for environment and dependency management, and [gitleaks](https://github.com/gitleaks/gitleaks) for the secret scan of the pre-commit hook.

## Local setup

```bash
git clone https://github.com/MarvinLeRouge/Trello-Board-Init.git
cd Trello-Board-Init
uv sync
uv run pre-commit install   # once, sets up the git hooks
```

## Running tests

```bash
uv run pytest          # tests only
uv run pytest --cov    # with coverage, fails below 85%
```

The tests use an in-memory Trello API, so they need neither credentials nor network access. CI runs them on every pull request targeting `main`.

## Workflow

1. Fork the repository and create a branch off `main`.
2. Make your change, keeping it consistent with the existing style.
3. Commit following the convention below.
4. Push and open a pull request against `main`.

## Branch naming

| Type | Prefix |
|---|---|
| Feature | `feat/short-description` |
| Bug fix | `fix/short-description` |
| Chore | `chore/short-description` |
| Documentation | `docs/short-description` |
| Refactor | `refactor/short-description` |
| Tests | `test/short-description` |

Use lowercase kebab-case. No special characters.

## Commit convention

Follow [Conventional Commits](https://www.conventionalcommits.org/), imperative mood, lowercase summary, no trailing period, with a mandatory `Modified files:` section:

```
<type>(<optional scope>): <short summary>

Modified files:
- path/to/file-a.ext - what was changed
- path/to/file-b.ext - what was changed
```

Types: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `style`, `perf`, `ci`.

## Pull requests

- Title: `type(scope): summary (TYPE-NNN)`, the Conventional Commits summary plus the roadmap task ID, 72 characters at most.
- Description: the sections of `.github/pull_request_template.md`, in order: `Summary`, `After merge` (only when there are manual steps), `Test plan`.
- One task per pull request.

## Code style

[Ruff](https://docs.astral.sh/ruff/) handles linting and formatting, [mypy](https://mypy-lang.org/) type checking. The pre-commit hook and the CI both enforce them:

```bash
uv run ruff check .
uv run ruff format .
uv run mypy .
```

## Dependencies

uv ignores package versions published less than 7 days ago (`exclude-newer` in `pyproject.toml`), against malicious or unstable releases. For an urgent security fix, lift the delay for that package only:

```toml
[tool.uv]
exclude-newer-package = { requests = "0 days" }
```

Then upgrade it with `uv lock --upgrade-package requests` and commit `uv.lock`. Remove the exception once the 7 days have passed.

## Code of Conduct

This project follows a [Code of Conduct](CODE_OF_CONDUCT.md). By participating, you are expected to uphold it.

## License

By contributing, you agree that your contributions will be licensed under the project's license (see [LICENSE](LICENSE)).
