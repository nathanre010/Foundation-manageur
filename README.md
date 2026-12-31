# Foundation Manager + Foundation Protect

Un bot Discord unique pour Foundation Roleplay, avec deux panneaux distincts : **Foundation Manager** pour l'administration RP et **Foundation Protect** pour la sécurité. `/foundation panel` affiche les boutons permettant de choisir un panneau. Le bouton change l'écran affiché, pas le nom, les permissions ou le comportement global du bot.

## Installation simple

Prérequis : Python 3.12+, PostgreSQL 14+ et un bot Discord créé dans le [portail développeur](https://discord.com/developers/applications).

1. Créez PostgreSQL et un compte réservés à ce bot :

   ```sql
   CREATE USER foundation_manager WITH PASSWORD 'CHOISIR_UN_MOT_DE_PASSE';
   CREATE DATABASE foundation_manager OWNER foundation_manager;
   ```

2. Lancez `lancer.bat` sur Windows ou `python launch.py` sur Linux/macOS. Au premier lancement, le script copie `.env.example` vers `.env`, prépare `.venv`, installe les dépendances, applique les migrations et démarre le bot.
3. Ouvrez `.env` et remplacez `DISCORD_TOKEN` et le mot de passe dans `DATABASE_URL`. Renseignez `PROTECT_GUILD_ID` pour restreindre le panneau Protect à votre serveur. Relancez ensuite le lanceur.
4. Invitez le bot dans Discord avec les scopes `bot` et `applications.commands`. Le socle ne demande que l'intent `Guilds`.

Ne publiez jamais `.env`. Le dépôt ne peut pas contenir votre token privé : le modèle prêt à copier se trouve dans [`.env.example`](.env.example), et le lanceur crée le fichier localement.

## Commandes

- `/foundation panel` : ouvre le menu de sélection Manager / Protect.
- `/foundation status` : vérifie la connexion PostgreSQL.
- `/security scan` : vérifie en lecture seule les permissions sensibles des rôles en cache; nécessite `Gérer le serveur`, le serveur configuré dans `PROTECT_GUILD_ID` et PostgreSQL pour journaliser le résultat.

## État réel des fonctions

Les deux panneaux sont réunis dans la même application et la même base, avec un schéma de journal d'audit et d'événements de sécurité. `/security scan` est un outil de vérification en lecture seule; son résultat est conservé dans PostgreSQL et ne déclenche aucune action sur les rôles. L'interface précise les éléments qui restent en développement. **Les protections Anti-Raid, Anti-Nuke, Anti-Spam, sanctions, sauvegardes, restauration et commandes d'administration métier ne sont pas encore opérationnelles**; ne considérez pas ce socle comme une protection de production. Le moteur de risque déterministe est explicatif uniquement et ne sanctionne personne.

La base est commune et les tables Foundation Protect sont ajoutées par une migration sans effacer les données Manager existantes. Les migrations se lancent aussi manuellement avec `alembic upgrade head`. Les tests unitaires se lancent avec `pytest`.

## Identité visuelle

Les embeds reprennent l'avatar actuel du bot. `EMBED_BANNER_URL` permet d'ajouter une bannière. Les PNG d'emojis originaux sont disponibles dans `emoji/`.
