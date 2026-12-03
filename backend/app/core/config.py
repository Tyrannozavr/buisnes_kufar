from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# Load environment variables before anything else
load_dotenv()

from pydantic_settings import BaseSettings


def get_async_database_url(sync_url: str) -> str:
    """Convert sync database URL to async URL."""
    if sync_url is None:
        sync_url = "sqlite:///./database.db"
    if sync_url.startswith('sqlite:'):
        return sync_url.replace('sqlite:', 'sqlite+aiosqlite:', 1)
    elif sync_url.startswith('postgresql:'):
        return sync_url.replace('postgresql:', 'postgresql+asyncpg:', 1)
    # Add more cases for other database types as needed
    return sync_url  # Return original if no conversion is needed


class Settings(BaseSettings):
    PROJECT_NAME: str = "Business Trade API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    # Security
    SECRET_KEY: str = "your-secret-key-here"  # В продакшене заменить на безопасный ключ
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours

    # Cookie settings
    COOKIE_SECURE: bool = False  # Set to True in production with HTTPS
    COOKIE_HTTPONLY: bool = True
    COOKIE_SAMESITE: str = "lax"  # Options: "lax", "strict", "none"
    COOKIE_DOMAIN: Optional[str] = None
    COOKIE_PATH: str = "/"

    # Database
    POSTGRES_SERVER: str = "localhost"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "postgres"
    POSTGRES_DB: str = "business_trade"
    SQLALCHEMY_DATABASE_URL: Optional[str] = None
    
    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    # Настройки фронтенда
    FRONTEND_URL: str = "http://localhost:3000"
    BASE_IMAGE_URL: str = "http://localhost:8000"

    BASE_FILES_URL: str = "http://localhost:8000"

    def public_file_url(self, relative_path: str | None) -> str | None:
        """URL файла для браузера. Через nginx раздаётся /uploads — относительный путь надёжнее, чем localhost:8000."""
        if not relative_path:
            return None
        path = "/" + str(relative_path).lstrip("/")
        base = (self.BASE_FILES_URL or "").rstrip("/")
        # Dev/docker: backend порт снаружи недоступен/не тот — отдаём same-origin /uploads/...
        if not base or any(
            host in base
            for host in ("localhost:8000", "127.0.0.1:8000", "backend:8000", "0.0.0.0:8000")
        ):
            return path
        return f"{base}{path}"

    # CORS настройки
    BACKEND_CORS_ORIGINS: list[str] = [
        # Production домены
        "https://tradesynergy.ru",
        "https://www.tradesynergy.ru",
        "http://tradesynergy.ru",
        "http://www.tradesynergy.ru",
        # Development домены
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://0.0.0.0:3000",  # Для Docker dev окружения
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost",  # Для nginx прокси
        "http://127.0.0.1",  # Для nginx прокси
        "http://frontend:3000",  # Для Docker внутренней сети
    ]

    MAIL_USERNAME: str | None = "mock_email@example.com"
    MAIL_PASSWORD: str | None = "mock_password_here"
    MAIL_FROM: str | None = "mock_email@example.com"
    MAIL_PORT: int | None = 587
    MAIL_SERVER: str | None = "smtp.gmail.com"

    # Static files
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    STATIC_DIR: Path = BASE_DIR / "static"

    # Шаблоны docxtpl (.docx) для генерации документов по сделке
    DOCX_TEMPLATES_DIR: Path = BASE_DIR / "templates" / "docx"

    # Gotenberg: DOCX → PDF (LibreOffice). Пусто — эндпоинты *.pdf отвечают 503
    GOTENBERG_URL: Optional[str] = None
    GOTENBERG_TIMEOUT_SECONDS: float = 60.0
    GOTENBERG_MAX_DOCX_BYTES: int = 20 * 1024 * 1024

    # API ключ для сервиса локаций (htmlweb.ru)
    LOCATION_API_KEY: Optional[str] = None

    # reCAPTCHA v3 settings
    RECAPTCHA_SECRET_KEY: str = "6LdJHHorAAAAAEUE2R1s_QsmJPLR0PSCPnB1_TQy"  # Замените на ваш секретный ключ
    RECAPTCHA_SITE_KEY: str = "6LdJHHorAAAAAG2JB9CyOtRQbPJWrxbdRPy0dMHO"  # Замените на ваш публичный ключ
    RECAPTCHA_MIN_SCORE: float = 0.5  # Минимальный балл для прохождения проверки

    # Logging (файлы → /app/logging в контейнере, на хосте logs/backend)
    # Сейчас INFO; позже можно LOG_LEVEL=ERROR
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = "logging"
    LOG_BACKUP_DAYS: int = 14
    # CRITICAL → Telegram (модуль app_logging.Notifications). Пока выключено.
    LOG_CRITICAL_NOTIFY_ENABLED: bool = False
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    TELEGRAM_CRITICAL_CHAT_ID: Optional[str] = None

    # S3-compatible storage (Cloudflare R2, MinIO, AWS S3)
    S3_ENDPOINT_URL: Optional[str] = None  # R2: https://<ACCOUNT_ID>.r2.cloudflarestorage.com, MinIO: http://minio:9000
    S3_PUBLIC_ENDPOINT_URL: Optional[str] = None  # Для presigned URL: адрес, доступный из браузера. Docker: http://localhost:9000
    S3_ACCESS_KEY: Optional[str] = None
    S3_SECRET_KEY: Optional[str] = None
    S3_BUCKET: Optional[str] = None
    S3_REGION: str = "auto"  # R2 uses "auto", AWS uses e.g. us-east-1
    S3_DOCUMENTS_PREFIX: str = "documents"
    S3_PRESIGNED_EXPIRES: int = 3600  # seconds

    @property
    def S3_ENABLED(self) -> bool:
        return bool(self.S3_BUCKET and self.S3_ACCESS_KEY and self.S3_SECRET_KEY)

    @property
    def ASYNC_DATABASE_URL(self) -> str:
        return get_async_database_url(self.SQLALCHEMY_DATABASE_URL)

    class Config:
        case_sensitive = True


settings = Settings()
