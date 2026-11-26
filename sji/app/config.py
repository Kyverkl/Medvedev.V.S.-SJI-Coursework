# DATABASE_URL, SECRET_KEY, FILES_DIR. Сейчас SQLite.
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./sji.db"
    secret_key: str = "change-me"
    files_dir: str = "./files"
    token_expire_minutes: int = 60 * 12

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()