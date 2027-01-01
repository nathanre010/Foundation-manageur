import logging
from collections.abc import Awaitable, Callable

import discord
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)
AuthorizationCheck = Callable[[discord.Interaction], Awaitable[bool]]


class ConfirmationView(discord.ui.View):
    def __init__(
        self,
        *,
        actor_id: int,
        action: Callable[[], Awaitable[str]],
        authorize: AuthorizationCheck | None = None,
        timeout: float = 60,
    ) -> None:
        super().__init__(timeout=timeout)
        self.actor_id = actor_id
        self.action = action
        self.authorize = authorize
        self.message: discord.Message | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.actor_id:
            await interaction.response.send_message(
                "Seule la personne qui a demandé cette opération peut la confirmer.",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(label="Confirmer", style=discord.ButtonStyle.danger)
    async def confirm_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ) -> None:
        if self.authorize is not None and not await self.authorize(interaction):
            self.disable_all_items()
            await interaction.response.edit_message(
                content="Vos autorisations ont changé. L'opération a été annulée.",
                embed=None,
                view=self,
            )
            return
        try:
            result = await self.action()
        except SQLAlchemyError:
            logger.exception("Échec de la base de données lors d'une action administrative confirmée")
            result = "L'opération n'a pas pu être enregistrée. Aucune réussite n'est confirmée."
        self.disable_all_items()
        await interaction.response.edit_message(content=result, embed=None, view=self)

    @discord.ui.button(label="Annuler", style=discord.ButtonStyle.secondary)
    async def cancel_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ) -> None:
        self.disable_all_items()
        await interaction.response.edit_message(
            content="Opération annulée.",
            embed=None,
            view=self,
        )

    async def on_timeout(self) -> None:
        self.disable_all_items()
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                logger.info("La confirmation expirée n'a pas pu être mise à jour dans Discord")


async def ask_confirmation(
    interaction: discord.Interaction,
    *,
    description: str,
    action: Callable[[], Awaitable[str]],
    authorize: AuthorizationCheck | None = None,
) -> None:
    view = ConfirmationView(
        actor_id=interaction.user.id,
        action=action,
        authorize=authorize,
    )
    await interaction.response.send_message(
        description,
        view=view,
        ephemeral=True,
    )
    view.message = await interaction.original_response()
