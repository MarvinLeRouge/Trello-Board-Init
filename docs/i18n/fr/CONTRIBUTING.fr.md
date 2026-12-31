🇫🇷 Version française | [🇬🇧 English version](../../../CONTRIBUTING.md)

---

# Contribuer à Trello Board Init

Il s'agit avant tout d'un projet personnel. Les contributions externes (rapports de bugs, corrections, petites améliorations) sont bienvenues mais dans une portée limitée.

## Prérequis

Python 3.14+. [uv](https://github.com/astral-sh/uv) est requis pour la gestion de l'environnement et des dépendances, et [gitleaks](https://github.com/gitleaks/gitleaks) pour la recherche de secrets du hook pre-commit.

## Installation locale

```bash
git clone https://github.com/MarvinLeRouge/Trello-Board-Init.git
cd Trello-Board-Init
uv sync
uv run pre-commit install   # une seule fois, installe les hooks git
```

## Lancer les tests

```bash
uv run pytest          # tests seuls
uv run pytest --cov    # avec la couverture, échoue sous 85 %
```

Les tests utilisent une API Trello simulée en mémoire : ils ne demandent ni identifiants ni accès réseau. La CI les lance sur chaque pull request visant `main`.

## Déroulement

1. Forker le dépôt et créer une branche à partir de `main`.
2. Faire la modification, en restant cohérent avec le style existant.
3. Commiter en suivant la convention ci-dessous.
4. Pousser et ouvrir une pull request vers `main`.

## Nommage des branches

| Type | Préfixe |
|---|---|
| Fonctionnalité | `feat/description-courte` |
| Correction | `fix/description-courte` |
| Maintenance | `chore/description-courte` |
| Documentation | `docs/description-courte` |
| Refactoring | `refactor/description-courte` |
| Tests | `test/description-courte` |

Minuscules, kebab-case, sans caractères spéciaux.

## Convention de commit

Suivre [Conventional Commits](https://www.conventionalcommits.org/), impératif, minuscules, sans point final, avec une section `Modified files:` obligatoire :

```
<type>(<scope optionnel>): <résumé court>

Modified files:
- chemin/vers/fichier-a.ext - ce qui a été modifié
- chemin/vers/fichier-b.ext - ce qui a été modifié
```

Types : `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `style`, `perf`, `ci`.

## Pull requests

- Titre : `type(scope): summary (TYPE-NNN)`, le résumé Conventional Commits suivi de l'ID de tâche de la roadmap, 72 caractères maximum.
- Description : les sections de `.github/pull_request_template.md`, dans l'ordre : `Summary`, `After merge` (seulement s'il y a des étapes manuelles), `Test plan`.
- Une tâche par pull request.

## Style de code

[Ruff](https://docs.astral.sh/ruff/) gère le lint et le formatage, [mypy](https://mypy-lang.org/) la vérification des types. Le hook pre-commit et la CI les imposent tous les deux :

```bash
uv run ruff check .
uv run ruff format .
uv run mypy .
```

## Dépendances

uv ignore les versions de paquets publiées depuis moins de 7 jours (`exclude-newer` dans `pyproject.toml`), contre les versions malveillantes ou instables. Pour un correctif de sécurité urgent, lever le délai pour ce seul paquet :

```toml
[tool.uv]
exclude-newer-package = { requests = "0 days" }
```

Mettre ensuite ce paquet à jour avec `uv lock --upgrade-package requests` et commiter `uv.lock`. Retirer l'exception une fois les 7 jours passés.

## Code de conduite

Ce projet suit un [Code de conduite](CODE_OF_CONDUCT.fr.md). En participant, vous vous engagez à le respecter.

## Licence

En contribuant, vous acceptez que vos contributions soient distribuées sous la licence du projet (voir [LICENSE](../../../LICENSE)).
