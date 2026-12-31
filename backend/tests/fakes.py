"""Stand-ins for Keycloak and Redis, so the application can be tested alone."""

from app.application.ports import Authenticated, LoginRejected, PendingLogin, Session, Tokens
from app.domain.user import User

ALICE = User("id-alice", "alice")
BOB = User("id-bob", "bob", frozenset({"admin"}))


class Clock:
    def __init__(self) -> None:
        self.now = 1_000.0

    def __call__(self) -> float:
        return self.now


class FakeProvider:
    def __init__(self, clock: Clock) -> None:
        self.clock = clock
        self.user = ALICE
        self.refuse_refresh = False
        self.logged_out: list[str] = []

    def _result(self) -> Authenticated:
        return Authenticated(self.user, Tokens("access", "refresh"), self.clock() + 300)

    def authorization_url(self, state: str, nonce: str, challenge: str) -> str:
        return f"http://keycloak.test/auth?state={state}"

    def exchange_code(self, code: str, verifier: str, nonce: str) -> Authenticated:
        if code != "good-code":
            raise LoginRejected("bad code")
        return self._result()

    def refresh(self, refresh_token: str) -> Authenticated:
        if self.refuse_refresh:
            raise LoginRejected("session ended")
        return self._result()

    def logout(self, refresh_token: str) -> None:
        self.logged_out.append(refresh_token)

    def verify_bearer(self, access_token: str) -> User:
        if access_token != "good-token":
            raise LoginRejected("bad token")
        return self.user


class MemoryStore:
    def __init__(self) -> None:
        self.logins: dict[str, PendingLogin] = {}
        self.sessions: dict[str, Session] = {}

    def save_login(self, state: str, login: PendingLogin, ttl: int) -> None:
        self.logins[state] = login

    def take_login(self, state: str) -> PendingLogin | None:
        return self.logins.pop(state, None)

    def save_session(self, session_id: str, session: Session, ttl: int) -> None:
        self.sessions[session_id] = session

    def get_session(self, session_id: str) -> Session | None:
        return self.sessions.get(session_id)

    def delete_session(self, session_id: str) -> None:
        self.sessions.pop(session_id, None)
