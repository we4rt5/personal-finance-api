import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./finance.db")
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "")
    token_minutes: int = int(os.getenv("TOKEN_MINUTES", "30"))
    rates_url: str = "https://api.frankfurter.dev/v1/latest"
    http_timeout: float = 5.0
    currency: str = "EUR"

    def __post_init__(self):
        if len(self.jwt_secret_key) < 32 or self.jwt_secret_key.startswith(
            "replace-with-"
        ):
            raise RuntimeError(
                "Set JWT_SECRET_KEY to a random secret of at least 32 characters"
            )
        if self.token_minutes < 1:
            raise RuntimeError("TOKEN_MINUTES must be positive")


settings = Settings()
