from types import SimpleNamespace

from core.embeds import create_embed


def test_embed_uses_current_bot_avatar_and_selected_banner() -> None:
    bot = SimpleNamespace(
        user=SimpleNamespace(display_avatar=SimpleNamespace(url="https://cdn.example/avatar.png"))
    )

    embed = create_embed(
        bot,
        title="Recrutement",
        banner_url="https://cdn.example/recruitment.png",
    )

    assert embed.thumbnail.url == "https://cdn.example/avatar.png"
    assert embed.image.url == "https://cdn.example/recruitment.png"
