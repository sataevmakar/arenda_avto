import sys
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_resource_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "arenda_avto"
    env_mode: str = "production"
    database_url: str = f"sqlite:///{(get_base_dir() / 'arenda_avto.db').as_posix()}"
    upload_dir: str = str(get_base_dir() / "uploads")
    default_daily_subscription: float = 500.0
    car_daily_rate: float = 350.0
    scenario_daily_rate: float = 50.0
    sensor_daily_rate: float = 25.0

    def ensure_upload_path(self) -> Path:
        path = Path(self.upload_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
