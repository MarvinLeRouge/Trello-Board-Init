[🇫🇷 Version française](roadmap.fr.md) | 🇬🇧 English version

---

# Roadmap

No formal roadmap or committed timeline exists for this project yet. The ideas below are inferred from the "Known limitations" documented in the [README](../README.md) — they are potential directions, not confirmed plans.

## Potential improvement ideas

- **Per-card list targeting**: currently every card lands in `📥 Backlog` regardless of its intended status. The Markdown format could be extended to let each card specify its target list (e.g. `📅 Cette semaine`, `🔄 En cours`, `✅ Done`) instead of always defaulting to Backlog.

## Out of scope (platform constraints, not roadmap items)

Two other documented limitations are constraints of the Trello platform itself, not something this project can address:

- The Trello API rate limit (300 requests / 10 seconds).
- The Trello free plan's cap of 10 active boards per workspace.

## Section 1 - Maintenance

- [x] CHORE-001 - Homogenize Python 3.14, uv packaging and dependencies, add Dependabot
- [x] CI-001 - Fall back to direct merge when changelog PR auto-merge cannot be enabled
- [x] CI-002 - Pin every GitHub Action to its current major by commit SHA, changelog workflow on Node 26, align the Dependabot config (single actions group)
- [x] DOCS-001 - Write the product context, Python badge on 3.14+
- [x] CHORE-002 - Standard pull request template and PR title rule in CONTRIBUTING
- [x] CHORE-003 - Dependabot waits 7 days before proposing a newly published version (`cooldown` on every ecosystem), against malicious or unstable releases pulled in on day one; security updates are not delayed
- [x] DOCS-002 - Align the README introduction with the other portfolio projects (language menu, title, tagline, stack and quality badges, Concept)
- [x] DOCS-003 - Align the README sections with the other portfolio projects (names, order, one pictogram per section), add the run command and correct the default list names in the docs
- [x] FIX-001 - Send the Trello credentials in the `Authorization` header, so that API errors no longer write the key and the token to the console and the logs
- [x] TEST-001 - Add a pytest suite and a CI workflow that blocks below 85% coverage
- [x] CHORE-004 - Add ruff and mypy to a pre-commit hook and to the CI, fix the existing violations, set the uv dependency cooldown
- [ ] REFACTOR-001 - Split `tbi.py` into focused modules, break down `run()` and document the architecture
- [x] FIX-002 - Markdown parser: keep horizontal rules in the card content, accept an empty `labels:` field and backslashes in label names
