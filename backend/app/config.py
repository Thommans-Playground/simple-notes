"""Settings from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    keycloak_public_url: str = "http://localhost:8081"
    keycloak_internal_url: str = "http://localhost:8081"
    realm: str = "simple-notes"
    client_id: str = "notes-backend"
    client_secret: str = ""
    redirect_uri: str = "http://localhost:8001/auth/callback"
    redis_url: str = "redis://localhost:6379/0"
    redis_password: str | None = None
    cookie_secure: bool = True
    allow_bearer: bool = False


def load_settings(env=os.environ) -> Settings:
    d = Settings()
    return Settings(
        keycloak_public_url=env.get("KEYCLOAK_PUBLIC_URL", d.keycloak_public_url),
        keycloak_internal_url=env.get("KEYCLOAK_INTERNAL_URL", d.keycloak_internal_url),
        realm=env.get("KEYCLOAK_REALM", d.realm),
        client_id=env.get("KEYCLOAK_CLIENT_ID", d.client_id),
        client_secret=env.get("NOTES_CLIENT_SECRET", d.client_secret),
        redirect_uri=env.get("REDIRECT_URI", d.redirect_uri),
        redis_url=env.get("REDIS_URL", d.redis_url),
        redis_password=env.get("REDIS_PASSWORD"),
        cookie_secure=env.get("COOKIE_SECURE", "true").lower() != "false",
        allow_bearer=env.get("ALLOW_BEARER_TOKENS", "false").lower() == "true",
    )
