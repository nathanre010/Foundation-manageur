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
                ("Serveurs", "Architecture multi-serveurs prévue", True),
                ("Modules", "Personnel, départements, recrutements, formations et SCP",
                 False),
                ("Disponibilité", "Les commandes métier sont en cours de développement.",
                 False),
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
        embed = create_dashboard_embed(
            self.bot,
            title="Foundation Protect",
            description="Centre de contrôle de sécurité de Foundation Roleplay.",
            fields=[
                ("État", "Socle connecté · protections automatiques inactives", False),
                ("Mode d'urgence", "Inactif", True),
                ("Alertes", "Aucune protection n'est encore activée", True),
                ("Disponible", "Analyse en lecture seule des rôles : `/security scan`",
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
