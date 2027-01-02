from __future__ import annotations

from dataclasses import dataclass
import random
import logging

import discord
from discord import app_commands

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ContainmentScenario:
    prompt: str
    choices: tuple[str, str, str]
    safe_choice: int
    explanation: str


SCENARIOS = (
    ContainmentScenario(
        prompt="Une alarme signale une variation de pression dans le secteur de confinement.",
        choices=("Entrer seul pour vérifier", "Évacuer le secteur et prévenir le responsable", "Désactiver toutes les alarmes"),
        safe_choice=1,
        explanation="On sécurise le secteur et on prévient l'équipe responsable avant toute inspection.",
    ),
    ContainmentScenario(
        prompt="Un collègue signale une porte de confinement entrouverte.",
        choices=("La refermer sans vérifier la zone", "Filmer l'intérieur et publier la vidéo", "Garder ses distances et déclencher le protocole local"),
        safe_choice=2,
        explanation="On garde ses distances et on suit le protocole RP prévu pour le secteur.",
    ),
    ContainmentScenario(
        prompt="Une fiche d'accès contient des informations qui ne correspondent pas à votre niveau.",
        choices=("Ne pas la consulter et prévenir un responsable", "La copier sur son téléphone", "Partager une photo dans le chat général"),
        safe_choice=0,
        explanation="Les informations restreintes restent dans leur circuit d'accès RP autorisé.",
    ),
    ContainmentScenario(
        prompt="Le contact radio avec une équipe de recherche est interrompu.",
        choices=("Partir immédiatement seul à leur recherche", "Signaler la perte de contact et attendre les consignes", "Déclarer publiquement que le site est perdu"),
        safe_choice=1,
        explanation="Une perte de contact se signale selon la chaîne de communication du site.",
    ),
    ContainmentScenario(
        prompt="Un objet inconnu est trouvé dans un couloir sécurisé.",
        choices=("Le manipuler pour l'identifier", "Le déplacer dans un autre secteur", "Éloigner les personnes et prévenir l'équipe compétente"),
        safe_choice=2,
        explanation="On ne manipule pas un objet inconnu dans ce scénario RP; on sécurise et on alerte.",
    ),
)

class ContainmentGameView(discord.ui.View):
    def __init__(self, player_id: int, rounds: int = 3, title: str = "Exercice de confinement") -> None:
        super().__init__(timeout=180)
        self.player_id = player_id
        self.rounds = random.sample(SCENARIOS, k=rounds)
        self.title = title
        self.round_index = 0
        self.score = 0
        self.message: discord.InteractionMessage | None = None
        self._set_choices()

    def _set_choices(self) -> None:
        self.clear_items()
        scenario = self.rounds[self.round_index]
        select = discord.ui.Select(
            placeholder="Choisis une action RP sûre",
            options=[
                discord.SelectOption(label=choice, value=str(index))
                for index, choice in enumerate(scenario.choices)
            ],
            min_values=1,
            max_values=1,
        )
        select.callback = self._choose
        self.add_item(select)

    def create_embed(self, feedback: str | None = None) -> discord.Embed:
        scenario = self.rounds[self.round_index]
        embed = discord.Embed(
            title=f"{self.title} · manche {self.round_index + 1}/{len(self.rounds)}",
            description=scenario.prompt,
            colour=discord.Colour.from_rgb(31, 95, 145),
        )
        embed.set_footer(text=f"Score : {self.score}/{len(self.rounds)} · Scénario fictif Foundation Roleplay")
        if feedback:
            embed.add_field(name="Débrief RP", value=feedback, inline=False)
        return embed

    async def _choose(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.player_id:
            await interaction.response.send_message(
                "Cette session de jeu appartient à un autre membre.",
                ephemeral=True,
            )
            return

        scenario = self.rounds[self.round_index]
        choice = int(interaction.data["values"][0])
        correct = choice == scenario.safe_choice
        self.score += int(correct)
        feedback = ("Bonne décision. " if correct else "Cette action est à éviter. ") + scenario.explanation
        self.round_index += 1

        if self.round_index >= len(self.rounds):
            self.clear_items()
            result = discord.Embed(
                title="Exercice terminé",
                description=f"Résultat : **{self.score}/{len(self.rounds)}**.",
                colour=discord.Colour.green() if self.score == len(self.rounds) else discord.Colour.orange(),
            )
            result.add_field(name="Dernier débrief", value=feedback, inline=False)
            result.set_footer(text="Exercice fictif de Foundation Roleplay · aucun effet sur le serveur")
            await interaction.response.edit_message(embed=result, view=None)
            self.stop()
            return

        self._set_choices()
        await interaction.response.edit_message(embed=self.create_embed(feedback), view=self)

    async def on_timeout(self) -> None:
        for item in self.children:
            if hasattr(item, "disabled"):
                item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException as exc:
                logger.debug("Impossible de désactiver l'exercice expiré (%s).", type(exc).__name__)


def create_game_group() -> app_commands.Group:
    games = app_commands.Group(name="scp-game", description="Mini-jeux RP fictifs de Foundation Roleplay")

    @games.command(name="containment", description="Jouer à un exercice interactif de confinement RP")
    async def containment(interaction: discord.Interaction) -> None:
        view = ContainmentGameView(interaction.user.id)
        await interaction.response.send_message(embed=view.create_embed(), view=view, ephemeral=True)
        view.message = await interaction.original_response()

    @games.command(name="quiz", description="Répondre à une question de sécurité SCP RP")
    async def quiz(interaction: discord.Interaction) -> None:
        view = ContainmentGameView(interaction.user.id, rounds=1, title="Quiz SCP")
        await interaction.response.send_message(embed=view.create_embed(), view=view, ephemeral=True)
        view.message = await interaction.original_response()

    return games
