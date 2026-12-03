import logging
from pathlib import Path

from app_logging.Notifications import (
    NullCriticalNotifier,
    TelegramCriticalNotifier,
    build_default_critical_notifier,
    configure_critical_notifier,
    get_critical_notifier,
)
from app_logging.logger import setup_logging


def test_setup_logging_writes_info_and_error_files(tmp_path: Path):
    setup_logging(level="INFO", log_dir=str(tmp_path), backup_count=3, critical_notify_enabled=False)

    log = logging.getLogger("my_logger")
    log.info("hello-info")
    log.warning("hello-warn")
    log.error("hello-error")

    for h in logging.getLogger().handlers:
        if hasattr(h, "flush"):
            h.flush()

    app_log = (tmp_path / "app.log").read_text(encoding="utf-8")
    err_log = (tmp_path / "app_error.log").read_text(encoding="utf-8")

    assert "hello-info" in app_log
    assert "hello-warn" in app_log
    assert "hello-error" not in app_log
    assert "hello-error" in err_log
    assert "hello-info" not in err_log


def test_critical_notifier_stub_disabled_by_default():
    n = build_default_critical_notifier(enabled=False, telegram_bot_token="x", telegram_chat_id="1")
    assert isinstance(n, NullCriticalNotifier)
    configure_critical_notifier(n)
    get_critical_notifier().notify_critical("should-noop")


def test_telegram_notifier_noop_without_credentials():
    n = TelegramCriticalNotifier(None, None, enabled=True)
    assert n.enabled is False
    n.notify_critical("x")
