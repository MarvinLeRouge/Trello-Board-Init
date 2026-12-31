[🇫🇷 Version française](README.fr.md) | 🇬🇧 English version

---

# 📋 Trello Board Init

> *Python CLI that scaffolds a Trello board from a Markdown file: creates the board, lists, labels and cards through the Trello API, with dry-run, idempotence and timestamped logs.*

![Python](https://img.shields.io/badge/Python-3.14+-3776AB?logo=python&logoColor=white)
[![License](https://img.shields.io/github/license/MarvinLeRouge/Trello-Board-Init?cacheSeconds=3600)](LICENSE)

## 💡 Concept

Automatically imports a Markdown todo list into a Trello board, creating the board, lists, labels and cards via the Trello API.

---

## 🎯 Features

- Automatic board creation with 4 default lists (`📥 Backlog`, `📅 Cette semaine`, `🔄 En cours`, `✅ Done`)
- Label creation with colors (explicit or auto-assigned from the Trello palette)
- All cards are created in `📥 Backlog`
- Automatic dry-run before any real action, with interactive confirmation
- Label coherence check (auto-fixes the file if a label is missing from the header)
- Idempotence: aborts if cards already exist in the Backlog
- Removes empty default labels created by Trello on new boards
- Timestamped logging in `logs/`
- Support for an existing board via `--board-id`

---

## 🧱 Tech stack

- **Language**: Python 3.14+
- **Package manager**: uv
- **Trello API client**: requests
- **Markdown front matter**: PyYAML
- **Configuration**: python-dotenv
- **Tests**: pytest, pytest-cov
- **Code quality**: Ruff, mypy, pre-commit, gitleaks

---

## 🏗️ Architecture

```
Trello-Board-Init/
├── tbi.py                 # Command line entry point
├── trello_board_init/     # Import code
│   ├── markdown.py        # Task file parsing and label auto-fix
│   ├── client.py          # Trello API client
│   └── importer.py        # Import steps: board, lists, labels, cards
├── pyproject.toml         # Project metadata and dependencies
├── uv.lock                # Locked dependency versions
├── .env.example           # Configuration template
├── .env                   # Credentials (not versioned)
├── .gitignore
├── tests/                 # Automated tests (pytest)
├── logs/                  # Log files (not versioned)
└── src/                   # Recommended directory for your .md files
    └── example_tasks.md   # Example file (the only versioned src file)
```

See [docs/architecture.md](docs/architecture.md) for the role of each module, the import steps and the design choices.

The `src/` directory is the convention used in this project to centralize `.md` files to be processed. It has no functional significance: the script accepts any path as an argument. You are free to store your files elsewhere.

### Recommended `.gitignore`

```
.env
.venv/
logs/
__pycache__/
*.pyc
src/*
!src/example_tasks.md
```

---

## 💭 Technical choices

The tests run the real import code against an in-memory Trello API: no network access and no Trello account needed. GitHub Actions runs them on every pull request targeting `main`, with an 85% coverage minimum, checks the style (Ruff) and the types (mypy), and scans the dependencies for known vulnerabilities.

---

## 🚧 Known limitations

- All cards land in `📥 Backlog` (no per-card list targeting from the `.md`)
- Trello API is rate-limited to 300 requests / 10 seconds, well within limits for normal use
- The Trello free plan is limited to 10 active boards per workspace

---

## 🚀 Getting started

**Prerequisites:** Python 3.14+ and [uv](https://docs.astral.sh/uv/).

```bash
# Clone the project
git clone https://github.com/MarvinLeRouge/Trello-Board-Init.git
cd Trello-Board-Init

# Create the virtual environment and install dependencies (uv reads .python-version)
uv sync

# Create the configuration file
cp .env.example .env
```

Fill in the Trello credentials in `.env` (see [Configuration](#️-configuration)), then run the script on the example file:

```bash
uv run tbi.py src/example_tasks.md --dry-run
uv run tbi.py src/example_tasks.md
```

The first command only validates the file. The second one also starts with a dry-run, then asks for confirmation before creating anything in Trello.

For the full Markdown task format, usage examples, execution flow, and log samples, see the [User Guide](docs/guides/user_guide.md).

---

## ⚙️ Configuration

Create a `.env` file at the project root (never commit this file):

```bash
TRELLO_API_KEY=your_api_key
TRELLO_TOKEN=your_token
```

**Getting Trello credentials:**

1. API Key: https://trello.com/app-key
2. Token: generate from the following URL (replace `{YOUR_API_KEY}`):

```
https://trello.com/1/authorize?expiration=never&scope=read,write&response_type=token&key={YOUR_API_KEY}
```

A `.env.example` file is provided as a template:
```bash
cp .env.example .env
```

---

## 🗺️ Roadmap

No committed timeline. See [docs/roadmap.md](docs/roadmap.md) for potential improvement ideas and completed maintenance tasks.

---

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the setup, the branch and commit conventions, and the pull request process.

---

## 📋 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
