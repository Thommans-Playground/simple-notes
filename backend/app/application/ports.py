"""What the application needs from the outside world. Adapters implement these."""

from dataclasses import dataclass
from typing import Protocol

from app.domain.user import User


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str


@dataclass(frozen=True)
class PendingLogin:
    """What we remember between sending someone to log in and their return."""

    verifier: str
    nonce: str


@dataclass(frozen=True)
class Session:
    user: User
    tokens: Tokens
    access_expires_at: float
    ends_at: float  # the hard limit, however active the person is


@dataclass(frozen=True)
class Authenticated:
    user: User
    tokens: Tokens
    access_expires_at: float


class LoginRejected(Exception):
    """The identity provider or a token check said no."""


class IdentityProvider(Protocol):
    def authorization_url(self, state: str, nonce: str, challenge: str) -> str: ...

    def exchange_code(self, code: str, verifier: str, nonce: str) -> Authenticated: ...

    def refresh(self, refresh_token: str) -> Authenticated: ...

    def logout(self, refresh_token: str) -> None: ...

    def verify_bearer(self, access_token: str) -> User: ...


class SessionStore(Protocol):
    def save_login(self, state: str, login: PendingLogin, ttl: int) -> None: ...

    def take_login(self, state: str) -> PendingLogin | None:
        """Return the pending login and delete it, so a state works only once."""
        ...

    def save_session(self, session_id: str, session: Session, ttl: int) -> None: ...

    def get_session(self, session_id: str) -> Session | None: ...

    def delete_session(self, session_id: str) -> None: ...
