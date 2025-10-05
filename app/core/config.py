from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl
from functools import lru_cache
from typing import List, Optional
import secrets

class Settings(BaseSettings):
    app_name: str = "Sandbox API"
    environment: str = "dev"
    debug: bool = True
    root_path: str = "/rdfz-md-server"

    # Generic DB URL (override if provided). If empty we'll build from MYSQL_* variables
    database_url: str | None = None

    # MySQL specific
    mysql_host: str | None = None
    mysql_port: int = 3306
    mysql_user: str | None = None
    mysql_password: str | None = None
    mysql_db: str | None = None
    mysql_charset: str = "utf8mb4"

    jwt_secret_key: str = secrets.token_urlsafe(32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120  # 2h

    # CORS
    backend_cors_origins: List[str] = []

    class Config:
        env_file = ".env"
        case_sensitive = False

@lru_cache()
def get_settings() -> Settings:
    s = Settings()
    if not s.database_url:
        # Build mysql url if all required pieces present
        if all([s.mysql_host, s.mysql_user, s.mysql_password, s.mysql_db]):
            s.database_url = (
                f"mysql+aiomysql://{s.mysql_user}:{s.mysql_password}@{s.mysql_host}:{s.mysql_port}/{s.mysql_db}?charset={s.mysql_charset}"
            )
        else:
            # fallback to local sqlite
            s.database_url = "sqlite+aiosqlite:///./app.db"
    return s
