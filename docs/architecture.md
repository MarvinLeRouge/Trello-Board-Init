[🇫🇷 Version française](architecture.fr.md) | 🇬🇧 English version

---

# Architecture

Trello Board Init is a one-shot command line tool: it reads one Markdown file and creates the matching board, lists, labels and cards through the Trello REST API. It keeps no state of its own: the file and the Trello board are the only sources of information.

## Modules

| Module | Role | Depends on |
|---|---|---|
| `tbi.py` | Command line: arguments, credentials, logging, confirmation, exit codes | `importer` |
| `trello_board_init/importer.py` | Import steps, dry-run plan, summary | `client`, `markdown` |
| `trello_board_init/client.py` | Trello API calls, authentication, check of the answers | - |
| `trello_board_init/markdown.py` | Task file parsing, label auto-fix | - |

Dependencies go one way: `client` and `markdown` know nothing about each other or about the import.

## Import steps

`tbi.py` always runs `importer.run()` as a dry-run first, asks for confirmation (unless `--force`), then runs it again for real.

1. **Parsing and validation:** read the file, declare in its header the labels that only the cards use, refuse duplicate card titles.
2. **Board:** use the board given by `--board-id`, else the open board with the same name, else create it.
3. **Lists:** create the missing default lists. On a new board, delete the unnamed labels Trello adds.
4. **Labels:** create the missing labels. Color priority: declared in the file, then already on the board, then automatic rotation.
5. **Cards:** refuse the import if one of the cards is already in the backlog, else create them all there.

The dry-run performs steps 1 and 2 without creating anything on Trello, then logs what the other steps would do. It can still rewrite the task file, when labels are missing from its header.

## Error handling

- **Blocking errors** (unreadable file, board, lists, labels or existing cards not available) are logged, then raise `ImportStopped`, which ends the run.
- **A failed label or card** is logged and counted, and the import goes on. The exit code is then 1.
- **An unexpected answer from Trello** is handled like an API error (`requests.RequestException`), so one kind of exception covers the network, HTTP errors and malformed answers.
- **Any other exception** is not caught and shows a traceback, for example when the task file is read-only and its header needs a missing label.

There is no rollback: after a failure, whatever was already created stays on Trello.

## Design choices

- **Credentials in the `Authorization` header, never in the URL:** `requests` quotes the URL in its error messages, which are logged. The header is set through `auth=`, because a plain header would be replaced by an entry of `~/.netrc`.
- **A `---` line is ambiguous in Markdown:** it opens a card header only when the block that follows has a `title` or `labels` field and no blank line next to its `---` lines. Otherwise it is a horizontal rule, kept in the description.
- **Idempotence by card title:** the import stops when one title already exists in the backlog. It never updates or merges cards.

## Tests

`tests/conftest.py` replaces the HTTP layer of `requests` with an in-memory Trello API, active in every test. The real client and import code run, without network access or credentials.

## Known trade-offs

- All cards land in the backlog list.
- A full card example inside a code block, with its `---` lines, is read as a real card.
- No retry when Trello limits the request rate: the card concerned is counted as an error.
