# Foundation Manager + Foundation Protect

Un bot Discord unique pour Foundation Roleplay, avec deux panneaux distincts : **Foundation Manager** pour l'administration RP et **Foundation Protect** pour la sécurité. `/foundation panel` affiche les boutons permettant de choisir un panneau. Le bouton change l'écran affiché, pas le nom, les permissions ou le comportement global du bot.

## Installation simple

Prérequis : Python 3.12+ et un bot Discord créé dans le [portail développeur](https://discord.com/developers/applications). SQLite est la seule base configurée; aucune base externe ni variable `DATABASE_URL` n'est nécessaire.

1. Lancez `lancer.bat` sur Windows ou `python launch.py` sur Linux/macOS. Au premier lancement, le script copie `.env.example` vers `.env`, prépare `.venv`, installe les dépendances, crée `foundation_manager.db`, applique les migrations et démarre le bot.
2. Ouvrez `.env` et renseignez `DISCORD_TOKEN` ainsi que `DISCORD_APPLICATION_ID` depuis la page **General Information** de l'application Discord. Le fichier SQLite `foundation_manager.db` est créé automatiquement dans le dossier du projet. Sur Bot-Hosting, vérifiez que le stockage du serveur persiste après redémarrage/réinstallation.
3. Renseignez `PROTECT_GUILD_ID` pour restreindre Protect à votre serveur. Invitez le bot avec les scopes `bot` et `applications.commands`. `Guilds` est le seul intent requis par défaut. Pour les détections d'arrivées, autorisez l'intent `Server Members` et mettez `PROTECT_MEMBER_INTENT=true`. Pour l'anti-spam et les liens, autorisez `Message Content` et mettez `PROTECT_MESSAGE_CONTENT_INTENT=true`.

Dans chaque serveur départemental, un administrateur doit ensuite exécuter `/department link-server CODE` et confirmer l'association. Les candidatures `/recruitment apply` ne sont acceptées que depuis le serveur associé au département choisi.

Ne publiez jamais `.env`. Le dépôt ne peut pas contenir votre token privé : le modèle prêt à copier se trouve dans [`.env.example`](.env.example), et le lanceur crée le fichier localement.

Sur un hébergeur qui démarre directement `main.py`, configurez `DISCORD_TOKEN` et `DISCORD_APPLICATION_ID` dans les variables d'environnement du panneau. Les migrations sont appliquées automatiquement au démarrage. `DATABASE_URL` est ignorée : la base est toujours le fichier SQLite local.

## Commandes

- `/foundation panel` : ouvre le menu de sélection Manager / Protect.
- `/foundation status` : vérifie l'accès à la base locale.
- `/department list|create|activate|deactivate|link-server` : consulter et gérer les départements et associations de serveurs.
- `/personnel create|list|view|history|promote|transfer|suspend|archive|reinstate` : gérer les fiches centrales; grade, transfert, suspension, archivage et réintégration demandent une confirmation interactive et un motif.
- `/recruitment apply|list|decide` : déposer une candidature depuis le serveur associé au département, la consulter et décider; toute acceptation/refus est confirmée, et une acceptation crée une fiche unique.
- `/scp create|list|view|report` : gérer les dossiers et rapports fictifs SCP.
- `/scp-game containment|quiz` : mini-jeux RP privés sans effet sur les données ou les rôles.
- `/training create|list|enroll|validate|history` : gérer les formations et résultats RP; inscription et validation sont journalisées, résultat confirmé.
- `/security scan` : vérifie en lecture seule les permissions sensibles des rôles en cache; nécessite le serveur configuré dans `PROTECT_GUILD_ID` et la base de données pour journaliser le résultat.
- `/member-check` : panneau réservé aux administrateurs pour suivre des arrivées réelles volontaires ou simuler localement des profils, statuts et actions afin d'exercer les détecteurs anti-raid/anti-spam. La simulation n'ajoute pas de membres, n'envoie rien sur Discord et n'est pas visible aux autres bots.
- `/presence cycle` : fait tourner le statut **En ligne → Absent → Ne pas déranger** selon l'intervalle choisi. Par défaut, l'activité publique indique **« Regarde Secure, Contain, Protect »**; le texte et le type d'activité restent personnalisables. `/presence set` choisit un statut fixe et `/presence stop` arrête la rotation. Ces commandes ne changent que la présence du bot officiel.
- `/security history` et `/security panic status|enable|disable` : consulter les alertes et gérer l'état d'urgence; activation/désactivation demande un motif et une confirmation interactive.
- `/backup create|list|compare` : enregistrer et comparer les rôles, salons, catégories et permissions du serveur Protect; aucune restauration automatique n'est effectuée.
- `/statistics global|department|recruitment|security|training` et `/logs recent` : consulter les agrégats de la base et le journal administratif.

## État réel des fonctions

Les deux panneaux sont réunis dans la même application et la même base SQLite locale. Les départements initiaux sont ajoutés par migration. Le personnel, les candidatures, les dossiers SCP, rapports RP, formations et inscriptions sont stockés dans le fichier SQLite. Les sauvegardes enregistrent les structures et permissions Discord, et permettent une comparaison en lecture seule; elles ne restaurent pas automatiquement les éléments. Les exercices SCP sont fictifs, interactifs et privés. `/member-check` propose une collecte temporaire des arrivées réelles volontaires et une simulation locale de profils, statuts et actions, transmise uniquement aux détecteurs anti-raid/anti-spam en mémoire. La simulation ne crée aucun compte, ne rejoint pas le serveur, n'envoie pas de messages Discord et n'est pas visible des autres bots. Le CAPTCHA, les rôles et les membres ne sont pas modifiés. La collecte des arrivées réelles nécessite `PROTECT_MEMBER_INTENT=true` et l'intent Server Members activé dans le portail Discord. Les examens personnalisables ne sont pas encore disponibles. Le scan des rôles, l'historique et le Panic Mode confirmé sont également disponibles. Le Panic Mode enregistre un état d'urgence; il ne modifie pas automatiquement le serveur. Les détections journalisent les incidents; la protection anti-invitation peut supprimer les invitations Discord si `PROTECT_DELETE_INVITES=true`, avec l'intent Message Content et la permission Gérer les messages. Les autres détections restent en alerte seulement; ce n'est pas un pare-feu réseau de l'hébergeur. **L'assistant IA, les questionnaires de recrutement personnalisés, la restauration automatique, les examens personnalisables, les sanctions anti-spam/anti-raid automatiques et la synchronisation des rôles ne sont pas encore implémentés**; ne considère pas le bot comme une protection de production complète.

Les informations de recrutement, SCP, personnel et sauvegarde peuvent être sensibles : gardez un accès strict au serveur et à la base. Les niveaux d'accès SCP ne sont pas encore appliqués séparément; les commandes de registres sont protégées par les rôles Manager configurés.

SQLite stocke les données dans un seul fichier local; sauvegardez `foundation_manager.db` et assurez-vous que le disque de l'hébergeur est persistant. Les données d'une ancienne base PostgreSQL ne sont pas transférées automatiquement. `DATABASE_URL` est ignorée pour éviter les démarrages accidentels vers `localhost`. Les migrations sont appliquées au démarrage et peuvent être lancées manuellement avec `alembic upgrade head`. Les tests unitaires se lancent avec `pytest`.

## Identité visuelle

Les embeds reprennent l'avatar actuel du bot. `EMBED_BANNER_URL` permet d'ajouter une bannière. Les PNG d'emojis originaux sont disponibles dans `emoji/`.

`MANAGER_ADMIN_ROLE_IDS` et `PROTECT_ADMIN_ROLE_IDS` acceptent des IDs de rôles Discord séparés par des virgules. Quand ces IDs sont configurés, seuls les membres ayant ces rôles peuvent utiliser les commandes de gestion correspondantes; sinon le bot utilise la permission Discord « Gérer le serveur » comme mode de premier démarrage. Les noms de rôles ne sont jamais utilisés comme contrôle d'accès.

`BOT_OWNER_ID` accepte un ou plusieurs IDs Discord séparés par des virgules et les transmet au contrôle propriétaire intégré de `discord.py`.

`DISCORD_APPLICATION_ID` est l'ID de l'application (pas le token ni l'ID du serveur); il est utilisé pour enregistrer les commandes slash. `PROTECT_DELETE_INVITES=true` active la suppression des invitations Discord détectées. Ce réglage nécessite `PROTECT_MESSAGE_CONTENT_INTENT=true`, l'intent privilégié activé dans le portail Discord et la permission **Gérer les messages** du bot.
