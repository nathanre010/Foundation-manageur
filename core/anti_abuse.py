from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
import hashlib
import re
import time


@dataclass(frozen=True, slots=True)
class RaidSignal:
    arrivals: int
    recently_created_accounts: int


class AntiRaidMonitor:
    def __init__(self, window_seconds: int, join_threshold: int) -> None:
        self.window_seconds = window_seconds
        self.join_threshold = join_threshold
        self._joins: deque[tuple[float, bool]] = deque()
        self._last_signal = float("-inf")

    def record_join(
        self,
        account_age_seconds: float,
        *,
        now: float | None = None,
    ) -> RaidSignal | None:
        timestamp = time.monotonic() if now is None else now
        cutoff = timestamp - self.window_seconds
        while self._joins and self._joins[0][0] < cutoff:
            self._joins.popleft()
        self._joins.append((timestamp, account_age_seconds < 24 * 60 * 60))

        arrivals = len(self._joins)
        recent_accounts = sum(young for _, young in self._joins)
        required_new_accounts = max(2, self.join_threshold // 2)
        if (
            arrivals >= self.join_threshold
            and recent_accounts >= required_new_accounts
            and timestamp - self._last_signal >= self.window_seconds
        ):
            self._last_signal = timestamp
            return RaidSignal(arrivals, recent_accounts)
        return None


@dataclass(frozen=True, slots=True)
class MessageSignal:
    reasons: tuple[str, ...]
    message_count: int
    duplicate_count: int
    mention_count: int


class AntiSpamMonitor:
    def __init__(
        self,
        window_seconds: int,
        message_threshold: int,
        mention_threshold: int,
        alert_cooldown_seconds: int = 20,
    ) -> None:
        self.window_seconds = window_seconds
        self.message_threshold = message_threshold
        self.mention_threshold = mention_threshold
        self.alert_cooldown_seconds = alert_cooldown_seconds
        self._messages: dict[int, deque[tuple[float, str, int]]] = defaultdict(deque)
        self._last_alert: dict[int, float] = {}
        self._calls = 0

    def record_message(
        self,
        author_id: int,
        content: str,
        mention_count: int,
        *,
        now: float | None = None,
    ) -> MessageSignal | None:
        timestamp = time.monotonic() if now is None else now
        self._calls += 1
        if self._calls % 256 == 0:
            stale_before = timestamp - max(self.window_seconds, self.alert_cooldown_seconds) * 2
            stale_users = [
                user_id
                for user_id, history in self._messages.items()
                if not history or history[-1][0] < stale_before
            ]
            for user_id in stale_users:
                self._messages.pop(user_id, None)
                self._last_alert.pop(user_id, None)
        if author_id not in self._messages and len(self._messages) >= 10_000:
            oldest_user = min(
                self._messages,
                key=lambda user_id: self._messages[user_id][-1][0] if self._messages[user_id] else float("-inf"),
            )
            self._messages.pop(oldest_user, None)
            self._last_alert.pop(oldest_user, None)
        messages = self._messages[author_id]
        cutoff = timestamp - self.window_seconds
        while messages and messages[0][0] < cutoff:
            messages.popleft()

        normalized = " ".join(content.casefold().split())
        digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        messages.append((timestamp, digest, mention_count))

        duplicate_count = sum(item_digest == digest for _, item_digest, _ in messages) if normalized else 0
        total_mentions = sum(count for _, _, count in messages)
        reasons: list[str] = []
        if len(messages) >= self.message_threshold:
            reasons.append("flood de messages")
        if duplicate_count >= 3:
            reasons.append("messages répétés")
        if total_mentions >= self.mention_threshold:
            reasons.append("mentions excessives")

        if not reasons or timestamp - self._last_alert.get(author_id, float("-inf")) < self.alert_cooldown_seconds:
            return None
        self._last_alert[author_id] = timestamp
        return MessageSignal(tuple(reasons), len(messages), duplicate_count, total_mentions)


_INVITE_PATTERN = re.compile(
    r"https?://(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/[A-Za-z0-9-]+",
    re.IGNORECASE,
)


def contains_discord_invite(content: str) -> bool:
    return _INVITE_PATTERN.search(content) is not None
