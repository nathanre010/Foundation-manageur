# Foundation Manager

Bot Discord multi-serveurs pour l’administration de Foundation Roleplay. Le projet est conçu pour centraliser les données de plusieurs serveurs dans PostgreSQL, sans confondre les rôles RP avec la propriété technique du bot.

## Foundation Protect

Le dépôt contient aussi l’application indépendante [`Foundation-Protect/`](Foundation-Protect/README.md), dédiée à la sécurité Discord. Elle possède son propre code, ses dépendances et sa base PostgreSQL `foundation_protect`; lancez-la avec `Foundation-Protect/launch.py` ou `Foundation-Protect/lancer.bat`. Elle n’utilise pas la base de Foundation Manager.

## État du projet

La fondation comprend le démarrage de `discord.py`, la configuration par variables d’environnement, la connexion asynchrone à PostgreSQL, les premières tables, Alembic, une commande d’état et des éléments visuels réutilisables. Les modules métier (personnel, départements, recrutements, formations, SCP, modération et IA) restent à développer : ils ne sont pas simulés par des commandes factices.

## Prérequis

- Python 3.12+
- PostgreSQL 14+
- Une application et un bot créés dans le [portail développeur Discord](https://discord.com/developers/applications)
- Les intents `Guilds` activés; aucun intent privilégié n’est nécessaire à cette fondation

## Installation

```bash
python -m venv .venv
source .venv/bin/activate  # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Renseignez `DISCORD_TOKEN` et `DATABASE_URL` dans `.env`. Exemple d’URL :

```text
postgresql+asyncpg://foundation_manager:mot_de_passe@localhost:5432/foundation_manager
```

Créez la base et son utilisateur PostgreSQL, puis appliquez le schéma :

```bash
alembic upgrade head
python main.py
```

Le bot vérifie la connexion à PostgreSQL avant de se connecter à Discord. En cas d’échec, il s’arrête avec une erreur journalisée sans révéler les secrets.

## Invitation Discord

Dans le portail développeur, générez une URL OAuth2 avec les scopes `bot` et `applications.commands`, puis invitez le bot sur chaque serveur à gérer. N’accordez que les permissions nécessaires aux fonctionnalités activées. Les vérifications d’autorisation des commandes métier et l’association des serveurs seront ajoutées avec leurs modules; la commande `/foundation status` ne réalise aucune action administrative.

## Identité visuelle et embeds

Les embeds partagent un constructeur dans `core/embeds.py`. L’avatar actuellement défini sur le profil du bot est lu à chaque construction, donc le changement d’avatar se répercute sans modifier les commandes. Une bannière peut être fournie pour un embed particulier (`banner_url`) ou par défaut via `EMBED_BANNER_URL`; laisser cette variable vide n’ajoute pas d’image.

Le dossier `emoji/` contient des PNG originaux de 128×128 prêts à être importés comme emojis Discord, ainsi que leur générateur Python autonome. Pour les régénérer :

```bash
python scripts/generate_emojis.py
```

## Base de données et migrations

Les premières tables couvrent les identités Discord, les départements, l’association des serveurs, leur configuration et les journaux d’audit. Les changements de schéma doivent être versionnés avec Alembic :

```bash
alembic revision --autogenerate -m "description"
alembic upgrade head
```

Sauvegarde manuelle :

```bash
pg_dump --format=custom --file=foundation_manager.dump "$DATABASE_URL"
pg_restore --dbname="$DATABASE_URL" foundation_manager.dump
```

Stockez les sauvegardes hors du dépôt et testez périodiquement leur restauration.

## Tests

```bash
pytest
```

Les tests unitaires n’utilisent pas de base de production. Les tests PostgreSQL d’intégration nécessiteront une base de test dédiée avant d’être ajoutés.

## Sécurité

- Ne commitez jamais `.env`, les tokens, ni les mots de passe.
- Le propriétaire technique du bot et la Direction RP sont des rôles distincts.
- Les données SCP sont fictives et propres à l’univers RP.
- Les journaux d’audit sont ajoutés par le code applicatif; PostgreSQL doit aussi être protégé par des sauvegardes et des droits d’accès appropriés.
