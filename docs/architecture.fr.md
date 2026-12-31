🇫🇷 Version française | [🇬🇧 English version](architecture.md)

---

# Architecture

Trello Board Init est un outil en ligne de commande à usage ponctuel : il lit un fichier Markdown et crée le board, les listes, les labels et les cartes correspondants via l'API REST de Trello. Il ne conserve aucun état : le fichier et le board Trello sont les seules sources d'information.

## Modules

| Module | Rôle | Dépend de |
|---|---|---|
| `tbi.py` | Ligne de commande : arguments, identifiants, logs, confirmation, codes de sortie | `importer` |
| `trello_board_init/importer.py` | Étapes de l'import, plan du dry-run, résumé | `client`, `markdown` |
| `trello_board_init/client.py` | Appels à l'API Trello, authentification, contrôle des réponses | - |
| `trello_board_init/markdown.py` | Lecture du fichier de tâches, correction des labels | - |

Les dépendances vont dans un seul sens : `client` et `markdown` ne se connaissent pas et ignorent tout de l'import.

## Étapes de l'import

`tbi.py` lance toujours `importer.run()` en dry-run d'abord, demande une confirmation (sauf avec `--force`), puis le relance pour de vrai.

1. **Lecture et validation :** lire le fichier, déclarer dans son header les labels que seules les cartes utilisent, refuser les titres de cartes en double.
2. **Board :** utiliser le board donné par `--board-id`, sinon le board ouvert du même nom, sinon le créer.
3. **Listes :** créer les listes par défaut manquantes. Sur un nouveau board, supprimer les labels sans nom que Trello ajoute.
4. **Labels :** créer les labels manquants. Priorité des couleurs : celle déclarée dans le fichier, puis celle déjà présente sur le board, puis la rotation automatique.
5. **Cartes :** refuser l'import si l'une des cartes est déjà dans le backlog, sinon les y créer toutes.

Le dry-run effectue les étapes 1 et 2 sans rien créer sur Trello, puis affiche ce que feraient les autres étapes. Il peut tout de même réécrire le fichier de tâches, quand des labels manquent dans son header.

## Gestion des erreurs

- **Les erreurs bloquantes** (fichier illisible, board, listes, labels ou cartes existantes inaccessibles) sont écrites dans les logs, puis lèvent `ImportStopped`, qui termine l'exécution.
- **Un label ou une carte en échec** est écrit dans les logs et compté, et l'import continue. Le code de sortie est alors 1.
- **Une réponse inattendue de Trello** est traitée comme une erreur d'API (`requests.RequestException`) : un seul type d'exception couvre le réseau, les erreurs HTTP et les réponses mal formées.
- **Toute autre exception** n'est pas rattrapée et affiche une trace, par exemple quand le fichier de tâches est en lecture seule et qu'un label manque dans son header.

Il n'y a pas de retour en arrière : après un échec, ce qui a déjà été créé reste sur Trello.

## Choix de conception

- **Les identifiants dans l'en-tête `Authorization`, jamais dans l'URL :** `requests` cite l'URL dans ses messages d'erreur, qui sont écrits dans les logs. L'en-tête est posé via `auth=`, car un simple en-tête serait remplacé par une entrée de `~/.netrc`.
- **Une ligne `---` est ambiguë en Markdown :** elle ouvre un en-tête de carte seulement si le bloc qui suit contient un champ `title` ou `labels`, sans ligne vide contre ses lignes `---`. Sinon, c'est une ligne horizontale, conservée dans la description.
- **Idempotence par titre de carte :** l'import s'arrête quand un titre existe déjà dans le backlog. Il ne met à jour et ne fusionne jamais de cartes.

## Tests

`tests/conftest.py` remplace la couche HTTP de `requests` par une API Trello en mémoire, active dans tous les tests. Le vrai code du client et de l'import s'exécute, sans accès réseau ni identifiants.

## Compromis connus

- Toutes les cartes arrivent dans la liste backlog.
- Un exemple complet de carte dans un bloc de code, avec ses lignes `---`, est lu comme une vraie carte.
- Pas de nouvel essai quand Trello limite le débit des requêtes : la carte concernée est comptée en erreur.
