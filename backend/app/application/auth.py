"""Log in, stay logged in, log out. No FastAPI, Redis or Keycloak here."""

import base64
import hashlib
import secrets
import time
from collections.abc import Callable

from app.application.ports import (
    Authenticated,
    IdentityProvider,
    LoginRejected,
    PendingLogin,
    Session,
    SessionStore,
)
from app.domain.user import User

LOGIN_TTL = 5 * 60
IDLE_TTL = 30 * 60
MAX_TTL = 8 * 60 * 60


def _challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


class AuthService:
    def __init__(
        self,
        provider: IdentityProvider,
        store: SessionStore,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.provider = provider
        self.store = store
        self.clock = clock

    def start_login(self) -> tuple[str, str]:
        """Return the state (for the browser's cookie) and the URL to send it to."""
        state = secrets.token_urlsafe(32)
        login = PendingLogin(verifier=secrets.token_urlsafe(48), nonce=secrets.token_urlsafe(32))
        self.store.save_login(state, login, LOGIN_TTL)
        url = self.provider.authorization_url(state, login.nonce, _challenge(login.verifier))
        return state, url

    def finish_login(self, code: str, state: str, browser_state: str | None) -> str:
        """Check the reply belongs to this browser, then create a session."""
        if not browser_state or not secrets.compare_digest(state, browser_state):
            raise LoginRejected("this login was not started by this browser")
        login = self.store.take_login(state)
        if login is None:
            raise LoginRejected("the login expired or was already used")
        result = self.provider.exchange_code(code, login.verifier, login.nonce)
        session_id = secrets.token_urlsafe(32)
        self._save(session_id, result, ends_at=self.clock() + MAX_TTL)
        return session_id

    def current_user(self, session_id: str) -> User | None:
        session = self.store.get_session(session_id)
        if session is None:
            return None
        now = self.clock()
        if now >= session.ends_at:
            self.store.delete_session(session_id)
            return None
        if now >= session.access_expires_at:
            # Ask Keycloak again: this picks up changed roles and disabled accounts.
            try:
                result = self.provider.refresh(session.tokens.refresh_token)
            except LoginRejected:
                self.store.delete_session(session_id)
                return None
            self._save(session_id, result, session.ends_at)
            return result.user
        self.store.save_session(session_id, session, self._ttl(session.ends_at))
        return session.user

    def user_from_bearer(self, access_token: str) -> User:
        return self.provider.verify_bearer(access_token)

    def logout(self, session_id: str) -> None:
        session = self.store.get_session(session_id)
        if session is None:
            return
        self.store.delete_session(session_id)
        self.provider.logout(session.tokens.refresh_token)

    def _ttl(self, ends_at: float) -> int:
        return max(1, min(IDLE_TTL, int(ends_at - self.clock())))

    def _save(self, session_id: str, result: Authenticated, ends_at: float) -> None:
        session = Session(result.user, result.tokens, result.access_expires_at, ends_at)
        self.store.save_session(session_id, session, self._ttl(ends_at))
