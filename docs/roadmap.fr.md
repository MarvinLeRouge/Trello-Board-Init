🇫🇷 Version française | [🇬🇧 English version](roadmap.md)

---

# Roadmap

Il n'existe pas encore de roadmap formelle ni de calendrier engagé pour ce projet. Les pistes ci-dessous sont déduites des "Limites connues" documentées dans le [README](../README.fr.md) — ce sont des directions possibles, pas des plans confirmés.

## Pistes d'amélioration possibles

- **Ciblage de liste par carte** : actuellement, toutes les cartes atterrissent dans `📥 Backlog` quel que soit leur statut prévu. Le format Markdown pourrait être étendu pour permettre à chaque carte de spécifier sa liste cible (ex. `📅 Cette semaine`, `🔄 En cours`, `✅ Done`) au lieu d'atterrir systématiquement dans Backlog.

## Hors périmètre (contraintes de la plateforme, pas des items de roadmap)

Deux autres limitations documentées sont des contraintes propres à la plateforme Trello, que ce projet ne peut pas adresser :

- La limite de débit de l'API Trello (300 requêtes / 10 secondes).
- La limite du plan gratuit Trello à 10 boards actifs par workspace.

## Section 1 - Maintenance

- [x] CHORE-001 - Homogénéiser Python 3.14, le packaging uv et les dépendances, ajouter Dependabot
- [x] CI-001 - Merger directement la PR de changelog quand l'auto-merge est refusé
- [x] CI-002 - Épingler chaque GitHub Action sur sa majeure actuelle par SHA de commit, workflow changelog sur Node 26, aligner la config Dependabot (groupe actions unique)
- [x] DOCS-001 - Rédiger le contexte produit, badge Python sur 3.14+
- [x] CHORE-002 - Modèle de pull request standard et règle de titre de PR dans CONTRIBUTING
- [x] CHORE-003 - Dependabot attend 7 jours avant de proposer une version tout juste publiée (`cooldown` sur chaque écosystème), contre les versions malveillantes ou instables reprises dès le premier jour ; les mises à jour de sécurité ne sont pas retardées
- [x] DOCS-002 - Aligner l'introduction du README sur les autres projets du portfolio (menu de langue, titre, accroche, badges de stack et de qualité, Concept)
- [x] DOCS-003 - Aligner les sections du README sur les autres projets du portfolio (noms, ordre, un pictogramme par section), ajouter la commande de lancement et corriger les noms des listes par défaut dans la doc
- [x] FIX-001 - Envoyer les identifiants Trello dans l'en-tête `Authorization`, pour que les erreurs de l'API n'écrivent plus la clé et le token dans la console et les logs
- [x] TEST-001 - Ajouter une suite de tests pytest et un workflow de CI bloquant sous 85 % de couverture
- [x] CHORE-004 - Ajouter ruff et mypy dans un hook pre-commit et dans la CI, corriger les violations existantes, régler le délai uv sur les nouvelles versions
- [ ] REFACTOR-001 - Découper `tbi.py` en modules ciblés, décomposer `run()` et documenter l'architecture
- [x] FIX-002 - Parseur Markdown : garder les lignes horizontales dans le contenu des cartes, accepter un champ `labels:` vide et les antislashs dans les noms de labels
