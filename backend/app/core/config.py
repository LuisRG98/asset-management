
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Configuración general de la aplicación.

    Los valores se cargan desde variables de entorno
    o desde el archivo .env.
    """

    app_name: str = "Asset Management System"
    app_env: str = "development"
    app_debug: bool = False

    database_url: str

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30

    cors_origins: str = "http://localhost:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """
        Convierte la variable CORS_ORIGINS en una lista.
        """
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """
    Devuelve una única instancia de configuración.

    El caché evita volver a leer el archivo .env
    en cada petición.
    """
    return Settings()


settings = get_settings()
