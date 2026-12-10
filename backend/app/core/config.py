"""Configuración desde entorno. Ningún secreto vive en el repositorio."""
import os


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Variable de entorno obligatoria: {name}")
    return value


class Settings:
    database_url: str = _required("DATABASE_URL")
    secret_key: str = _required("JWT_SECRET_KEY")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    access_ttl: int = int(os.getenv("JWT_ACCESS_TTL", "900"))
    refresh_ttl: int = int(os.getenv("JWT_REFRESH_TTL", "1209600"))
    public_app_url: str = os.getenv("PUBLIC_APP_URL", "http://localhost:4173").rstrip("/")
    cookie_secure: bool = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    cors_origins: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:4173,http://127.0.0.1:4173"
        ).split(",")
        if origin.strip()
    ]


settings = Settings()
