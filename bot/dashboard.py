import discord

from config.settings import Settings
from core.embeds import create_dashboard_embed


class FoundationDashboard(discord.ui.View):
    def __init__(self, bot: discord.Client, settings: Settings) -> None:
        super().__init__(timeout=300)
        self.bot = bot
        self.settings = settings

    async def show_manager(self, interaction: discord.Interaction) -> None:
        embed = create_dashboard_embed(
            self.bot,
            title="Foundation Manager",
            description="Centre d'administration de Foundation Roleplay.",
            fields=[
                ("État", "Socle connecté", True),
                ("Disponible", "`/department list|create`, `/personnel create|list|view`",
                 False),
                ("Actions confirmées", "Grades, transferts, archivages et réintégrations.",
                 False),
                ("Candidatures et SCP", "`/recruitment apply|list|decide`, `/scp create|list|view|report`",
                 False),
                ("Formations", "`/training create|list|enroll|validate|history`",
                 False),
                ("À venir", "Examens personnalisables et rôles Discord synchronisés.", False),
            ],
        )
        await interaction.response.edit_message(embed=embed, view=self)

    async def show_protect(self, interaction: discord.Interaction) -> None:
        if self.settings.protect_guild_id is None:
            await interaction.response.send_message(
                "Foundation Protect n'est pas configuré. Renseignez `PROTECT_GUILD_ID` "
                "dans le fichier `.env`, puis redémarrez le bot.",
                ephemeral=True,
            )
            return
        if interaction.guild_id != self.settings.protect_guild_id:
            await interaction.response.send_message(
                "Le panneau Foundation Protect est réservé au serveur configuré.",
                ephemeral=True,
            )
            return
        active_detections = []
        if self.settings.protect_member_intent:
            active_detections.append("anti-raid / ajout de bots")
        if self.settings.protect_message_content_intent:
            active_detections.append("anti-spam / invitations Discord")
        detection_status = (
            "Alertes activées : " + ", ".join(active_detections)
            if active_detections
            else "Détections désactivées : activez les intents requis dans `.env` et le portail Discord."
        )
        embed = create_dashboard_embed(
            self.bot,
            title="Foundation Protect",
            description="Centre de contrôle de sécurité de Foundation Roleplay.",
            fields=[
                ("État", "Surveillance en alerte uniquement; aucune sanction automatique.", False),
                ("Détections", detection_status, False),
                ("Mode d'urgence", "Consultez `/security panic status`", True),
                ("Alertes", "Événements enregistrés dans la base de données", True),
                ("Disponible", "Analyse en lecture seule des rôles : `/security scan`",
                 False),
                ("Mode d'urgence", "`/security panic enable|disable|status`",
                 False),
                ("Sauvegardes", "`/backup create|list|compare` · instantanés de configuration",
                 False),
                ("Rapports", "`/security history` · `/statistics security`",
                 False),
                ("Modules prévus", "Anti-Raid, Anti-Nuke, Anti-Spam, sauvegardes et rapports",
                 False),
                ("Sécurité", "Aucune sanction automatique n'est effectuée par ce socle.",
                 False),
            ],
            color=discord.Colour.from_rgb(31, 95, 145),
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(
        label="Foundation Manager",
        style=discord.ButtonStyle.primary,
        custom_id="foundation:open_manager",
        emoji="🏢",
    )
    async def manager_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ) -> None:
        await self.show_manager(interaction)

    @discord.ui.button(
        label="Foundation Protect",
        style=discord.ButtonStyle.secondary,
        custom_id="foundation:open_protect",
        emoji="🛡️",
    )
    async def protect_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ) -> None:
        await self.show_protect(interaction)


def create_landing_embed(bot: discord.Client) -> discord.Embed:
    return create_dashboard_embed(
        bot,
        title="FOUNDATION ROLEPLAY",
        description=(
            "Un seul bot, deux espaces complémentaires. Choisissez le panneau à ouvrir "
            "avec les boutons ci-dessous."
        ),
        fields=[
            ("🏢 Foundation Manager", "Administration, personnel et départements", True),
            ("🛡️ Foundation Protect", "Sécurité et suivi des incidents", True),
            ("Note", "Les fonctionnalités sont activées au fur et à mesure de leur implémentation.",
             False),
        ],
    )
