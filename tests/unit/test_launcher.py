from pathlib import Path

from launch import ensure_env_file


def test_launcher_copies_template_only_when_env_is_missing(tmp_path: Path) -> None:
    template = tmp_path / ".env.example"
    env_file = tmp_path / ".env"
    template.write_text("DISCORD_TOKEN=COLLER_ICI\n", encoding="utf-8")

    assert ensure_env_file(env_file, template)
    assert env_file.read_text(encoding="utf-8") == template.read_text(encoding="utf-8")

    env_file.write_text("DISCORD_TOKEN=secret-local\n", encoding="utf-8")
    assert not ensure_env_file(env_file, template)
    assert "secret-local" in env_file.read_text(encoding="utf-8")
