# Foundation Manager + Foundation Protect

Un bot Discord unique pour Foundation Roleplay, avec deux panneaux distincts : **Foundation Manager** pour l'administration RP et **Foundation Protect** pour la sécurité. `/foundation panel` affiche les boutons permettant de choisir un panneau. Le bouton change l'écran affiché, pas le nom, les permissions ou le comportement global du bot.

## Installation simple

Prérequis : Python 3.12+ et un bot Discord créé dans le [portail développeur](https://discord.com/developers/applications). SQLite est utilisé par défaut; aucune base externe ni variable `DATABASE_URL` n'est nécessaire.

1. Lancez `lancer.bat` sur Windows ou `python launch.py` sur Linux/macOS. Au premier lancement, le script copie `.env.example` vers `.env`, prépare `.venv`, installe les dépendances, crée `foundation_manager.db`, applique les migrations et démarre le bot.
2. Ouvrez `.env` et remplacez `DISCORD_TOKEN`. Le fichier SQLite `foundation_manager.db` est créé automatiquement dans le dossier du projet. Sur Bot-Hosting, vérifiez que le stockage du serveur persiste après redémarrage/réinstallation. `DATABASE_URL` reste facultative; si vous choisissez d'utiliser PostgreSQL, définissez-la avec l'adresse fournie par l'hébergeur.
3. Renseignez `PROTECT_GUILD_ID` pour restreindre Protect à votre serveur. Invitez le bot avec les scopes `bot` et `applications.commands`. `Guilds` est le seul intent requis par défaut. Pour les détections d'arrivées, autorisez l'intent `Server Members` et mettez `PROTECT_MEMBER_INTENT=true`. Pour l'anti-spam et les liens, autorisez `Message Content` et mettez `PROTECT_MESSAGE_CONTENT_INTENT=true`.

Dans chaque serveur départemental, un administrateur doit ensuite exécuter `/department link-server CODE` et confirmer l'association. Les candidatures `/recruitment apply` ne sont acceptées que depuis le serveur associé au département choisi.

Ne publiez jamais `.env`. Le dépôt ne peut pas contenir votre token privé : le modèle prêt à copier se trouve dans [`.env.example`](.env.example), et le lanceur crée le fichier localement.

Sur un hébergeur qui démarre directement `main.py`, configurez `DISCORD_TOKEN` dans les variables d'environnement du panneau. Les migrations sont appliquées automatiquement au démarrage.

## Commandes

- `/foundation panel` : ouvre le menu de sélection Manager / Protect.
- `/foundation status` : vérifie l'accès à la base locale.
- `/department list|create|activate|deactivate|link-server` : consulter et gérer les départements et associations de serveurs.
- `/personnel create|list|view|history|promote|transfer|suspend|archive|reinstate` : gérer les fiches centrales; grade, transfert, suspension, archivage et réintégration demandent une confirmation interactive et un motif.
- `/recruitment apply|list|decide` : déposer une candidature depuis le serveur associé au département, la consulter et décider; toute acceptation/refus est confirmée, et une acceptation crée une fiche unique.
- `/scp create|list|view|report` : gérer les dossiers et rapports fictifs SCP.
- `/training create|list|enroll|validate|history` : gérer les formations et résultats RP; inscription et validation sont journalisées, résultat confirmé.
- `/security scan` : vérifie en lecture seule les permissions sensibles des rôles en cache; nécessite le serveur configuré dans `PROTECT_GUILD_ID` et la base de données pour journaliser le résultat.
- `/security history` et `/security panic status|enable|disable` : consulter les alertes et gérer l'état d'urgence; activation/désactivation demande un motif et une confirmation interactive.
- `/backup create|list|compare` : enregistrer et comparer les rôles, salons, catégories et permissions du serveur Protect; aucune restauration automatique n'est effectuée.
- `/statistics global|department|recruitment|security|training` et `/logs recent` : consulter les agrégats de la base et le journal administratif.

## État réel des fonctions

Les deux panneaux sont réunis dans la même application et la même base SQLite locale. Les départements initiaux sont ajoutés par migration. Le personnel, les candidatures, les dossiers SCP, rapports RP, formations et inscriptions sont stockés dans le fichier SQLite. Les sauvegardes enregistrent les structures et permissions Discord, et permettent une comparaison en lecture seule; elles ne restaurent pas automatiquement les éléments. Les examens personnalisables ne sont pas encore disponibles. Le scan des rôles, l'historique et le Panic Mode confirmé sont également disponibles. Le Panic Mode enregistre un état d'urgence; il ne modifie pas automatiquement le serveur. Les détections journalisent des alertes sans bannir, expulser, supprimer ou modifier automatiquement quoi que ce soit. Les journaux de suppressions de salons/rôles et de mises à jour de webhooks sont enregistrés sans attribution automatique incertaine. **L'assistant IA, les questionnaires de recrutement personnalisés, la restauration automatique, les examens personnalisables, les sanctions automatiques et la synchronisation des rôles ne sont pas encore implémentés**; ne considérez pas le bot comme une protection de production complète.

Les informations de recrutement, SCP, personnel et sauvegarde peuvent être sensibles : gardez un accès strict au serveur et à la base. Les niveaux d'accès SCP ne sont pas encore appliqués séparément; les commandes de registres sont protégées par les rôles Manager configurés.

SQLite stocke les données dans un seul fichier local; sauvegardez `foundation_manager.db` et assurez-vous que le disque de l'hébergeur est persistant. Pour plusieurs instances de bot ou un déploiement à forte activité, configurez PostgreSQL avec `DATABASE_URL=postgresql+asyncpg://...`. Les migrations sont appliquées au démarrage et peuvent être lancées manuellement avec `alembic upgrade head`. Les tests unitaires se lancent avec `pytest`.

## Identité visuelle

Les embeds reprennent l'avatar actuel du bot. `EMBED_BANNER_URL` permet d'ajouter une bannière. Les PNG d'emojis originaux sont disponibles dans `emoji/`.

`MANAGER_ADMIN_ROLE_IDS` et `PROTECT_ADMIN_ROLE_IDS` acceptent des IDs de rôles Discord séparés par des virgules. Quand ces IDs sont configurés, seuls les membres ayant ces rôles peuvent utiliser les commandes de gestion correspondantes; sinon le bot utilise la permission Discord « Gérer le serveur » comme mode de premier démarrage. Les noms de rôles ne sont jamais utilisés comme contrôle d'accès.

`BOT_OWNER_ID` accepte un ou plusieurs IDs Discord séparés par des virgules et les transmet au contrôle propriétaire intégré de `discord.py`.
