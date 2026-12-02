"""Центральное логирование приложения.

Файлы (bind-mount → logs/backend на хосте):
  app.log       — INFO / WARNING (ротация в полночь)
  app_error.log — ERROR / CRITICAL (ротация в полночь)

Уровень задаётся LOG_LEVEL (сейчас INFO; позже можно ERROR).
CRITICAL дополнительно уходит в модуль уведомлений (Notifications).
"""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import TimedRotatingFileHandler
from typing import Optional

# Имя, которым пользуется весь бэкенд
LOGGER_NAME = "my_logger"

log_directory = os.environ.get("LOG_DIR", "logging")
_configured_once = False


class _ExcludeErrorLevelsFilter(logging.Filter):
    """В общий файл — только ниже ERROR."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno < logging.ERROR


class _OnlyErrorLevelsFilter(logging.Filter):
    """В error-файл — ERROR и выше."""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= logging.ERROR


class CriticalNotifyHandler(logging.Handler):
    """На CRITICAL вызывает канал уведомлений (Telegram и т.п.)."""

    def emit(self, record: logging.LogRecord) -> None:
        if record.levelno < logging.CRITICAL:
            return
        try:
            from app_logging.Notifications import get_critical_notifier

            exc_text = ""
            if record.exc_info:
                exc_text = self.formatter.formatException(record.exc_info) if self.formatter else ""
            get_critical_notifier().notify_critical(
                record.getMessage(),
                logger_name=record.name,
                exc_text=exc_text,
            )
        except Exception:  # noqa: BLE001
            self.handleError(record)


def _resolve_level(name: str) -> int:
    return getattr(logging, (name or "INFO").upper(), logging.INFO)


def _make_formatter() -> logging.Formatter:
    return logging.Formatter(
        "%(asctime)s - %(levelname)s - [%(name)s] %(message)s"
    )


def setup_logging(
    *,
    level: Optional[str] = None,
    log_dir: Optional[str] = None,
    backup_count: Optional[int] = None,
    critical_notify_enabled: Optional[bool] = None,
    telegram_bot_token: Optional[str] = None,
    telegram_chat_id: Optional[str] = None,
) -> logging.Logger:
    """Настраивает root + my_logger + uvicorn.*. Идемпотентно."""
    global log_directory

    # Settings могут быть ещё не готовы при раннем импорте — читаем env / аргументы
    try:
        from app.core.config import settings as _settings

        level_name = level or getattr(_settings, "LOG_LEVEL", None) or os.environ.get("LOG_LEVEL", "INFO")
        directory = log_dir or getattr(_settings, "LOG_DIR", None) or os.environ.get("LOG_DIR", "logging")
        backups = (
            backup_count
            if backup_count is not None
            else int(getattr(_settings, "LOG_BACKUP_DAYS", None) or os.environ.get("LOG_BACKUP_DAYS", "14"))
        )
        notify_enabled = (
            critical_notify_enabled
            if critical_notify_enabled is not None
            else bool(getattr(_settings, "LOG_CRITICAL_NOTIFY_ENABLED", False))
        )
        tg_token = telegram_bot_token if telegram_bot_token is not None else getattr(
            _settings, "TELEGRAM_BOT_TOKEN", None
        )
        tg_chat = telegram_chat_id if telegram_chat_id is not None else getattr(
            _settings, "TELEGRAM_CRITICAL_CHAT_ID", None
        )
    except Exception:  # noqa: BLE001
        level_name = level or os.environ.get("LOG_LEVEL", "INFO")
        directory = log_dir or os.environ.get("LOG_DIR", "logging")
        backups = backup_count if backup_count is not None else int(os.environ.get("LOG_BACKUP_DAYS", "14"))
        notify_enabled = (
            critical_notify_enabled
            if critical_notify_enabled is not None
            else os.environ.get("LOG_CRITICAL_NOTIFY_ENABLED", "").lower() in ("1", "true", "yes")
        )
        tg_token = telegram_bot_token or os.environ.get("TELEGRAM_BOT_TOKEN")
        tg_chat = telegram_chat_id or os.environ.get("TELEGRAM_CRITICAL_CHAT_ID")

    log_directory = directory
    os.makedirs(log_directory, exist_ok=True)

    from app_logging.Notifications import (
        build_default_critical_notifier,
        configure_critical_notifier,
    )

    configure_critical_notifier(
        build_default_critical_notifier(
            enabled=notify_enabled,
            telegram_bot_token=tg_token,
            telegram_chat_id=tg_chat,
        )
    )

    level_no = _resolve_level(level_name)
    formatter = _make_formatter()

    handlers: list[logging.Handler] = []

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(level_no)
    console.setFormatter(formatter)
    handlers.append(console)

    try:
        general = TimedRotatingFileHandler(
            filename=os.path.join(log_directory, "app.log"),
            when="midnight",
            interval=1,
            backupCount=backups,
            encoding="utf-8",
        )
        general.setLevel(logging.INFO)
        general.addFilter(_ExcludeErrorLevelsFilter())
        general.setFormatter(formatter)
        handlers.append(general)

        errors = TimedRotatingFileHandler(
            filename=os.path.join(log_directory, "app_error.log"),
            when="midnight",
            interval=1,
            backupCount=backups,
            encoding="utf-8",
        )
        errors.setLevel(logging.ERROR)
        errors.addFilter(_OnlyErrorLevelsFilter())
        errors.setFormatter(formatter)
        handlers.append(errors)
    except OSError as e:
        print(f"logging: cannot open {log_directory}/*.log: {e}; console only", file=sys.stderr)

    critical_h = CriticalNotifyHandler(level=logging.CRITICAL)
    critical_h.setFormatter(formatter)
    handlers.append(critical_h)

    root = logging.getLogger()
    root.setLevel(level_no)
    # Снимаем старые наши handlers, чтобы не плодить дубли при повторном setup
    for h in list(root.handlers):
        if getattr(h, "_tradesynergy_logging", False) or isinstance(
            h, (TimedRotatingFileHandler, CriticalNotifyHandler)
        ):
            root.removeHandler(h)
            h.close()
    for h in handlers:
        setattr(h, "_tradesynergy_logging", True)
        root.addHandler(h)

    app_logger = logging.getLogger(LOGGER_NAME)
    app_logger.setLevel(level_no)
    # Не дублируем: пишем через root
    app_logger.handlers.clear()
    app_logger.propagate = True

    # uvicorn после старта вешает свои handlers — добавляем файловые и к ним
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"):
        ul = logging.getLogger(name)
        ul.setLevel(level_no if name != "uvicorn.access" else logging.INFO)
        ul.propagate = True

    global _configured_once
    if not _configured_once:
        app_logger.info(
            "logging ready: level=%s dir=%s backups=%s critical_notify=%s",
            level_name,
            log_directory,
            backups,
            notify_enabled and bool(tg_token and tg_chat),
        )
        _configured_once = True
    return app_logger


# Экспорт для `from app_logging.logger import logger`
logger = logging.getLogger(LOGGER_NAME)

# Базовая инициализация при импорте (celery / scripts)
setup_logging()
