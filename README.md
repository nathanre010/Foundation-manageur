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
3. Ouvrez `.env` et remplacez `DISCORD_TOKEN` et le mot de passe dans `DATABASE_URL`. Sur un hébergeur, remplacez aussi `localhost` par le nom d'hôte PostgreSQL fourni dans son panneau : dans un conteneur, `localhost` pointe vers le conteneur du bot, pas vers le serveur PostgreSQL. Vérifiez que la base est créée et accessible depuis le bot. Renseignez `PROTECT_GUILD_ID` pour restreindre Protect à votre serveur. Les commandes Protect, sauvegardes et Panic Mode restent désactivées tant que ce serveur n'est pas configuré. Relancez ensuite le lanceur.
4. Invitez le bot dans Discord avec les scopes `bot` et `applications.commands`. `Guilds` est le seul intent requis par défaut. Pour activer la détection des arrivées, autorisez l'intent privilégié `Server Members` dans le portail Discord et mettez `PROTECT_MEMBER_INTENT=true`. Pour l'anti-spam et les liens, autorisez `Message Content` et mettez `PROTECT_MESSAGE_CONTENT_INTENT=true`.

Dans chaque serveur départemental, un administrateur doit ensuite exécuter `/department link-server CODE` et confirmer l'association. Les candidatures `/recruitment apply` ne sont acceptées que depuis le serveur associé au département choisi.

Ne publiez jamais `.env`. Le dépôt ne peut pas contenir votre token privé : le modèle prêt à copier se trouve dans [`.env.example`](.env.example), et le lanceur crée le fichier localement.

Sur un hébergeur qui démarre directement `main.py`, ajoutez aussi `DATABASE_URL` dans les variables d'environnement du panneau (nom exact, en majuscules); un `.env` local n'est pas toujours créé ni utilisé par l'hébergeur.

## Commandes

- `/foundation panel` : ouvre le menu de sélection Manager / Protect.
- `/foundation status` : vérifie la connexion PostgreSQL.
- `/department list|create|activate|deactivate|link-server` : consulter et gérer les départements et associations de serveurs.
- `/personnel create|list|view|history|promote|transfer|suspend|archive|reinstate` : gérer les fiches centrales; grade, transfert, suspension, archivage et réintégration demandent une confirmation interactive et un motif.
- `/recruitment apply|list|decide` : déposer une candidature depuis le serveur associé au département, la consulter et décider; toute acceptation/refus est confirmée, et une acceptation crée une fiche unique.
- `/scp create|list|view|report` : gérer les dossiers et rapports fictifs SCP.
- `/training create|list|enroll|validate|history` : gérer les formations et résultats RP; inscription et validation sont journalisées, résultat confirmé.
- `/security scan` : vérifie en lecture seule les permissions sensibles des rôles en cache; nécessite le serveur configuré dans `PROTECT_GUILD_ID` et PostgreSQL pour journaliser le résultat.
- `/security history` et `/security panic status|enable|disable` : consulter les alertes et gérer l'état d'urgence; activation/désactivation demande un motif et une confirmation interactive.
- `/backup create|list|compare` : enregistrer et comparer les rôles, salons, catégories et permissions du serveur Protect; aucune restauration automatique n'est effectuée.
- `/statistics global|department|recruitment|security|training` et `/logs recent` : consulter les agrégats PostgreSQL et le journal administratif.

## État réel des fonctions

Les deux panneaux sont réunis dans la même application et la même base. Les départements initiaux sont ajoutés par migration. Le personnel, les candidatures, les dossiers SCP, rapports RP, formations et inscriptions sont stockés dans PostgreSQL. Les sauvegardes enregistrent les structures et permissions Discord dans PostgreSQL, et permettent une comparaison en lecture seule; elles ne restaurent pas automatiquement les éléments. Les examens personnalisables ne sont pas encore disponibles. Le scan des rôles, l'historique et le Panic Mode confirmé sont également disponibles. Le Panic Mode enregistre un état d'urgence; il ne modifie pas automatiquement le serveur. Les détections journalisent des alertes sans bannir, expulser, supprimer ou modifier automatiquement quoi que ce soit. Les journaux de suppressions de salons/rôles et de mises à jour de webhooks sont enregistrés sans attribution automatique incertaine. **L'assistant IA, les questionnaires de recrutement personnalisés, la restauration automatique, les examens personnalisables, les sanctions automatiques et la synchronisation des rôles ne sont pas encore implémentés**; ne considérez pas le bot comme une protection de production complète.

Les informations de recrutement, SCP, personnel et sauvegarde peuvent être sensibles : gardez un accès strict au serveur et à la base. Les niveaux d'accès SCP ne sont pas encore appliqués séparément; les commandes de registres sont protégées par les rôles Manager configurés.

La base est commune et les tables Foundation Protect sont ajoutées par une migration sans effacer les données Manager existantes. Les migrations se lancent aussi manuellement avec `alembic upgrade head`. Les tests unitaires se lancent avec `pytest`.

## Identité visuelle

Les embeds reprennent l'avatar actuel du bot. `EMBED_BANNER_URL` permet d'ajouter une bannière. Les PNG d'emojis originaux sont disponibles dans `emoji/`.

`MANAGER_ADMIN_ROLE_IDS` et `PROTECT_ADMIN_ROLE_IDS` acceptent des IDs de rôles Discord séparés par des virgules. Quand ces IDs sont configurés, seuls les membres ayant ces rôles peuvent utiliser les commandes de gestion correspondantes; sinon le bot utilise la permission Discord « Gérer le serveur » comme mode de premier démarrage. Les noms de rôles ne sont jamais utilisés comme contrôle d'accès.

`BOT_OWNER_ID` accepte un ou plusieurs IDs Discord séparés par des virgules et les transmet au contrôle propriétaire intégré de `discord.py`.
