"""Каналы уведомлений для CRITICAL (заготовка под Telegram и др.).

Сейчас по умолчанию выключено: LOG_CRITICAL_NOTIFY_ENABLED=false.
Когда понадобится — задать TELEGRAM_BOT_TOKEN + TELEGRAM_CRITICAL_CHAT_ID
и включить флаг в env.
"""

from __future__ import annotations

import logging
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional, Protocol

_log = logging.getLogger("app_logging.notifications")


class CriticalNotifier(Protocol):
    def notify_critical(
        self,
        message: str,
        *,
        logger_name: str = "",
        exc_text: str = "",
    ) -> None: ...


class NullCriticalNotifier:
    """Ничего не отправляет (по умолчанию)."""

    def notify_critical(
        self,
        message: str,
        *,
        logger_name: str = "",
        exc_text: str = "",
    ) -> None:
        return


class TelegramCriticalNotifier:
    """Отправка CRITICAL в Telegram Bot API. Без токена/chat_id — no-op."""

    def __init__(
        self,
        bot_token: Optional[str],
        chat_id: Optional[str],
        *,
        enabled: bool = False,
        timeout_seconds: float = 5.0,
    ) -> None:
        self.bot_token = (bot_token or "").strip()
        self.chat_id = (chat_id or "").strip()
        self.enabled = bool(enabled) and bool(self.bot_token) and bool(self.chat_id)
        self.timeout_seconds = timeout_seconds

    def notify_critical(
        self,
        message: str,
        *,
        logger_name: str = "",
        exc_text: str = "",
    ) -> None:
        if not self.enabled:
            return
        text = f"🚨 CRITICAL [{logger_name or 'app'}]\n{message}"
        if exc_text:
            text = f"{text}\n\n{exc_text[:2500]}"
        # Telegram limit ~4096
        text = text[:4000]
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        data = urllib.parse.urlencode(
            {"chat_id": self.chat_id, "text": text, "disable_web_page_preview": "1"}
        ).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                if resp.status >= 400:
                    _log.warning("telegram critical notify HTTP %s", resp.status)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            # Не поднимаем исключение из handler'а логирования
            _log.warning("telegram critical notify failed: %s", e)


class CompositeCriticalNotifier:
    def __init__(self, notifiers: list[CriticalNotifier]) -> None:
        self._notifiers = list(notifiers)

    def notify_critical(
        self,
        message: str,
        *,
        logger_name: str = "",
        exc_text: str = "",
    ) -> None:
        for n in self._notifiers:
            try:
                n.notify_critical(message, logger_name=logger_name, exc_text=exc_text)
            except Exception as e:  # noqa: BLE001 — изоляция каналов
                _log.warning("critical notifier %s failed: %s", type(n).__name__, e)


_notifier: CriticalNotifier = NullCriticalNotifier()


def configure_critical_notifier(notifier: CriticalNotifier) -> None:
    global _notifier
    _notifier = notifier


def get_critical_notifier() -> CriticalNotifier:
    return _notifier


def build_default_critical_notifier(
    *,
    enabled: bool = False,
    telegram_bot_token: Optional[str] = None,
    telegram_chat_id: Optional[str] = None,
) -> CriticalNotifier:
    telegram = TelegramCriticalNotifier(
        telegram_bot_token,
        telegram_chat_id,
        enabled=enabled,
    )
    if telegram.enabled:
        return CompositeCriticalNotifier([telegram])
    return NullCriticalNotifier()


# Обратная совместимость со старым stub
class TelegramNotification:
    def __init__(self, bot, chat_id):
        self.bot = bot
        self.chat_id = chat_id

    def send(self, message):
        TelegramCriticalNotifier(
            str(self.bot) if self.bot not in (None, "test") else None,
            str(self.chat_id) if self.chat_id not in (None, "test") else None,
            enabled=True,
        ).notify_critical(str(message))


telegram_notification = TelegramNotification("test", "test")
