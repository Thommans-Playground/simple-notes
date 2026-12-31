# Chapter 3: The hexagonal skeleton

**You will build:** the rules of logging in, with no Keycloak, Redis or web framework in them, and tests that run in under a second.

**You need:** [chapter 1](01-setup.md). The files are already in the repository: read along, or delete them and type them yourself.

## The idea

```mermaid
flowchart LR
  H["HTTP routes"] --> A["application<br/>AuthService"]
  A --> D["domain<br/>User"]
  A --> P1["port: IdentityProvider"]
  A --> P2["port: SessionStore"]
  K["Keycloak adapter"] -.implements.-> P1
  R["Redis adapter"] -.implements.-> P2
```

A **port** says what the application needs. An **adapter** provides it. The arrows point inwards: the middle never imports the outside (NFR-008).

| Folder | Holds | May import |
|---|---|---|
| `domain` | What a user is | Nothing of yours |
| `application` | Login, session and logout rules, and the ports | `domain` |
| `adapters` | Keycloak, Redis, HTTP | `application`, `domain`, libraries |
| `main.py` | Connects them | Everything |

## 3.1 Packages

```bash
cd backend
uv add "pyjwt[crypto]" redis httpx
mkdir -p app/domain app/application app/adapters/api tests
touch app/domain/__init__.py app/application/__init__.py app/adapters/__init__.py app/adapters/api/__init__.py
cd ..
```

## 3.2 The domain

**File: `backend/app/domain/user.py`**

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    """The person making a request. Built only from a verified token."""

    id: str  # the token's `sub`: permanent, even if the username changes
    username: str
    roles: frozenset[str] = frozenset()

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles
```

## 3.3 The ports

**File: `backend/app/application/ports.py`**

```python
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
```

## 3.4 The rules

**File: `backend/app/application/auth.py`**

```python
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
```

Read these lines closely:

| In the code | Why |
|---|---|
| `compare_digest(state, browser_state)` | The reply must come back to the browser that started the login. Otherwise an attacker could log you in as them. |
| `take_login` | It reads and deletes, so a reply can't be replayed. |
| `refresh` when the access token expires | This is how changed roles and disabled accounts reach a live session. |
| `ends_at` and `IDLE_TTL` | 8 hours at most, 30 minutes without use (NFR-006). |

## 3.5 Fakes and tests

**File: `backend/tests/fakes.py`**

```python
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
```

**File: `backend/tests/test_auth_service.py`**

```python
import pytest

from app.application.auth import MAX_TTL, AuthService
from app.application.ports import LoginRejected
from tests.fakes import BOB, Clock, FakeProvider, MemoryStore


@pytest.fixture
def world():
    clock = Clock()
    provider = FakeProvider(clock)
    store = MemoryStore()
    return AuthService(provider, store, clock), provider, store, clock


def log_in(auth: AuthService) -> str:
    state, _ = auth.start_login()
    return auth.finish_login("good-code", state, state)


def test_login_creates_a_session(world) -> None:
    auth, *_ = world

    assert auth.current_user(log_in(auth)).username == "alice"


def test_a_login_from_another_browser_is_refused(world) -> None:
    auth, *_ = world
    state, _ = auth.start_login()

    with pytest.raises(LoginRejected):
        auth.finish_login("good-code", state, "someone-else")


def test_a_state_works_only_once(world) -> None:
    auth, *_ = world
    state, _ = auth.start_login()
    auth.finish_login("good-code", state, state)

    with pytest.raises(LoginRejected):
        auth.finish_login("good-code", state, state)


def test_refresh_picks_up_new_roles(world) -> None:
    auth, provider, _, clock = world
    session_id = log_in(auth)
    provider.user = BOB
    clock.now += 301

    assert auth.current_user(session_id).is_admin


def test_a_refused_refresh_ends_the_session(world) -> None:
    auth, provider, store, clock = world
    session_id = log_in(auth)
    provider.refuse_refresh = True
    clock.now += 301

    assert auth.current_user(session_id) is None
    assert session_id not in store.sessions


def test_a_session_has_a_hard_limit(world) -> None:
    auth, _, _, clock = world
    session_id = log_in(auth)
    clock.now += MAX_TTL

    assert auth.current_user(session_id) is None


def test_logout_ends_both_sessions(world) -> None:
    auth, provider, store, _ = world
    session_id = log_in(auth)

    auth.logout(session_id)

    assert store.sessions == {}
    assert provider.logged_out == ["refresh"]
```

## Checkpoint

```bash
cd backend && uv run pytest tests/test_auth_service.py && cd ..
```

Seven tests pass, with nothing else running (NFR-011).

## Break it

| Change in `auth.py` | Which test fails | What you'd have shipped |
|---|---|---|
| Replace `take_login` with a plain read in the fake store | `test_a_state_works_only_once` | Replayable logins |
| Remove the `browser_state` check | `test_a_login_from_another_browser_is_refused` | Login forgery |
| Remove the `ends_at` check | `test_a_session_has_a_hard_limit` | Sessions that never end |

Undo each change before the next.

## Check yourself

Type `/vbench:tutor chapter 3`.

Next: [chapter 4](04-login.md)
