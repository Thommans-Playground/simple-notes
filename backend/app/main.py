"""Connects the adapters to the application. The only place that knows them all."""

from fastapi import FastAPI

from app.adapters.api.routes import router
from app.adapters.keycloak import KeycloakProvider
from app.adapters.redis_store import RedisSessionStore
from app.application.auth import AuthService
from app.config import Settings, load_settings


def create_app(settings: Settings | None = None, auth: AuthService | None = None) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(title="Simple Notes")
    app.state.settings = settings
    # Neither adapter connects until it is used, so tests need no services.
    app.state.auth = auth or AuthService(
        KeycloakProvider(settings),
        RedisSessionStore(settings.redis_url, settings.redis_password),
    )
    app.include_router(router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
