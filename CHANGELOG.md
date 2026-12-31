# Changelog

All notable changes to this project are documented in this file.

## [Unreleased]

### Bug Fixes

- Added local python version
- Keep Trello credentials out of URLs and logs
- Keep horizontal rules and accept empty labels in cards

### CI

- Add changelog automation
- Homogenize changelog workflow
- Auto-merge the catch-up CHANGELOG.md PR
- Fall back to direct merge when auto-merge is refused (CI-001)
- Pin actions to current majors by sha (CI-002)

### Documentation

- Add bilingual README (FR/EN)
- Small fix in README.md multilingual structure
- Added license file and fixed license link in README
- Updated README.md
- Updated README to explain why no CI
- Split README by language
- Fix README bilingual duplication and stale repo URL
- Split user guide out of README
- Add CONTRIBUTING guide
- Add security policy
- Add code of conduct
- Add roadmap
- Move French community-health docs into docs/i18n/fr
- Align readme tagline with repository description
- Write the product context (DOCS-001)
- Align introduction with the portfolio
- Align sections with the portfolio

### Features

- Add Trello board import from Markdown

### Miscellaneous

- Update changelog
- Update CHANGELOG.md
- Standardize AI working notes folder to docs/work-in-progress
- Update CHANGELOG.md
- Add issue and pull request templates
- Update CHANGELOG.md
- Add local post-commit hook for changelog generation
- Ignore codegraph folder
- Migrate to uv and upgrade dependencies
- Bump to python 3.14 and add dependabot (CHORE-001)
- Bump peter-evans/create-pull-request from 7 to 8
- Bump actions/checkout from 4 to 7
- Update CHANGELOG.md (#19)
- Bump actions/setup-node from 4 to 7
- Update CHANGELOG.md (#20)
- Bump pyyaml
- Update CHANGELOG.md (#25)
- Adopt the standard pull request template (CHORE-002)
- Bump actions/setup-node
- Update CHANGELOG.md (#28)
- Wait 7 days before proposing new versions (CHORE-003)
- Add ruff, mypy, pre-commit and a uv cooldown
- Bump peter-evans/create-pull-request
- Bump pyyaml

### Refactor

- Split tbi.py into focused modules

### Testing

- Add a pytest suite and a blocking CI workflow

