import os


class Settings:
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg2://airport_user:airport_password@localhost:5432/airport_lost_found",
    )
    EMAIL_SERVICE_URL: str = os.getenv("EMAIL_SERVICE_URL", "http://localhost:8025/send")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "dev-secret-key")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "./uploads")
    MAX_PHOTO_BYTES: int = 5 * 1024 * 1024  # 5 MB per QAS-1
    ALLOWED_PHOTO_TYPES: set[str] = {"image/jpeg", "image/png"}
    OUTBOX_POLL_SECONDS: float = float(os.getenv("OUTBOX_POLL_SECONDS", "2"))
    OUTBOX_MAX_RETRIES: int = 10


settings = Settings()