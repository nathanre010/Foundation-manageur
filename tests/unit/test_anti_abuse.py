from core.anti_abuse import AntiRaidMonitor, AntiSpamMonitor, contains_discord_invite


def test_anti_raid_requires_both_join_burst_and_new_accounts() -> None:
    monitor = AntiRaidMonitor(window_seconds=30, join_threshold=4)

    assert monitor.record_join(60, now=0) is None
    assert monitor.record_join(60 * 60 * 24 * 90, now=1) is None
    assert monitor.record_join(60 * 60 * 24 * 90, now=2) is None
    signal = monitor.record_join(60, now=3)

    assert signal is not None
    assert signal.arrivals == 4
    assert signal.recently_created_accounts == 2
    assert monitor.record_join(60, now=4) is None


def test_anti_spam_alerts_on_repetition_without_storing_plaintext() -> None:
    monitor = AntiSpamMonitor(window_seconds=8, message_threshold=6, mention_threshold=5)

    assert monitor.record_message(42, "Répété  ", 0, now=0) is None
    assert monitor.record_message(42, "répété", 0, now=1) is None
    signal = monitor.record_message(42, "RÉPÉTÉ", 0, now=2)

    assert signal is not None
    assert signal.reasons == ("messages répétés",)
    assert not hasattr(monitor, "content")


def test_anti_spam_detects_mentions_and_ignores_messages_after_cooldown() -> None:
    monitor = AntiSpamMonitor(window_seconds=8, message_threshold=6, mention_threshold=4)

    assert monitor.record_message(42, "un", 2, now=0) is None
    signal = monitor.record_message(42, "deux", 2, now=1)
    assert signal is not None
    assert signal.reasons == ("mentions excessives",)
    assert monitor.record_message(42, "trois", 2, now=2) is None


def test_phishing_module_only_flags_discord_invitation_urls() -> None:
    assert contains_discord_invite("Rejoins https://discord.gg/abc123")
    assert contains_discord_invite("https://discord.com/invite/example")
    assert not contains_discord_invite("https://example.org/page")
