# Foundation Protect

Bot officiel de sécurité Discord de Foundation Roleplay. Ce projet est séparé de Foundation Manager : code, dépendances, configuration, migrations et base PostgreSQL distincts.

> **Important :** cette première version contient le socle technique et une commande de diagnostic en lecture seule. Les 14 protections décrites dans le cahier des charges ne sont pas encore implémentées ni actives. Ne déployez pas cette version comme protection de production.

## Prérequis

- Python 3.12+
- PostgreSQL 14+
- Un bot Discord et son token (ne jamais le partager ni le commiter)
- Une seule guild configurée avec `PROTECT_GUILD_ID`

Le socle n’active pas d’intents privilégiés. Les modules qui en auront besoin devront documenter et demander uniquement leurs intents/permissions Discord nécessaires.

## Démarrage avec les lanceurs

1. Copiez `.env.example` vers `.env`.
2. Créez la base et l’utilisateur PostgreSQL dédiés :

   ```sql
   CREATE USER foundation_protect WITH PASSWORD 'choisir-un-secret';
   CREATE DATABASE foundation_protect OWNER foundation_protect;
   ```

3. Renseignez `PROTECT_DISCORD_TOKEN`, `PROTECT_DATABASE_URL` et `PROTECT_GUILD_ID` dans `.env`.
4. Lancez au choix :

   - Windows : double-cliquez sur `lancer.bat` (Python 3.12 doit être disponible via `py -3.12`).
   - Windows, Linux ou macOS : `python launch.py`.

Le lanceur vérifie Python 3.12+, crée `.venv` si nécessaire, installe/met à jour les dépendances uniquement quand `requirements.txt` change, applique les migrations et démarre `main.py`. Les migrations sont idempotentes (`alembic upgrade head`) et s’exécutent à chaque lancement. En cas d’erreur, le processus s’arrête avec un code non nul.

Pour une installation manuelle :

```bash
python -m venv .venv
# Linux/macOS : source .venv/bin/activate
# Windows : .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python main.py
```

## Configuration

| Variable | Rôle |
| --- | --- |
| `PROTECT_DISCORD_TOKEN` | Token du bot, uniquement dans `.env` |
| `PROTECT_DATABASE_URL` | URL PostgreSQL asynchrone dédiée à Protect |
| `PROTECT_GUILD_ID` | ID du serveur unique à protéger |
| `PROTECT_OWNER_ID` | ID Discord du propriétaire technique, réservé aux futurs contrôles |
| `PROTECT_LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR` ou `CRITICAL` |

La configuration refuse la base nommée `foundation_manager` afin d’éviter la réutilisation accidentelle de la base de Manager. Le bot synchronise ses commandes dans la guild configurée. `/protect status` est une commande de diagnostic et ne modifie pas le serveur.

## Développement

```bash
pytest
alembic revision --autogenerate -m "description"
alembic upgrade head
```

L’URL de migration hors-ligne peut être fournie sans token Discord :

```bash
PROTECT_DATABASE_URL='postgresql+asyncpg://user:pass@localhost/foundation_protect' alembic upgrade head --sql
```

## Limites et prochaines étapes

Le projet n’effectue actuellement ni modération automatique, ni analyse de messages, ni sauvegarde/restauration du serveur. L’étape suivante est la persistance des événements et la gestion centrale des permissions, suivies des protections déterministes, chacune activée explicitement après tests sur un serveur de test. L’attribution d’un acteur via les journaux d’audit Discord peut être incertaine : une corrélation seule ne devra jamais entraîner une sanction automatique.

Les sauvegardes et journaux devront appliquer une rétention documentée et ne jamais contenir de tokens, mots de passe ou tokens de webhook. La restauration devra toujours avoir un aperçu et une confirmation autorisée.
