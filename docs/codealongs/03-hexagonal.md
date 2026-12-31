# Chapter 3: The hexagonal skeleton

**You will build:** the rules for logging in, staying logged in and logging out, test first. No Keycloak, Redis or web framework is involved.

**You need:** [chapter 1](01-setup.md).

## Steps at a glance

| Step | You do | Test it: what you should see |
|---|---|---|
| 1 | Who is a user | Prints `True` |
| 2 | The ports | No test: definitions only |
| 3 | Fakes | No test yet |
| 4 | Log in | Fails, then `1 passed` |
| 5 | Attack your own login | `2 failed`, then `3 passed` |
| 6 | Sessions expire and refresh | `3 failed`, then `6 passed` |
| 7 | Log out | `1 failed`, then `7 passed` |

[The big picture](00-overview.md) shows where this chapter fits.

## The problem this solves

The obvious way to write a login is one function inside a web route that talks to Keycloak, saves to Redis and checks the rules, all together. It works, but:

- To test "a session ends after 8 hours" you need Keycloak and Redis running, and 8 hours.
- A change to how you store sessions means editing the same code as the security rules.
- You can't read the rules without reading HTTP and database code around them.

**Hexagonal architecture** fixes this by putting the rules in the middle and everything else around the edge.

### The laptop example

Your laptop needs electricity. It doesn't care whether that comes from a power station, a solar panel or a generator. All it asks for is a plug of the right shape.

```mermaid
flowchart LR
  L["Laptop<br/>does your work"] --> S["Socket<br/>the agreed shape"]
  P["Power station"] -.fits.-> S
  G["Generator"] -.fits.-> S
```

Now the same picture for this app:

```mermaid
flowchart LR
  L["Login rules<br/>auth.py"] --> S["Port<br/>IdentityProvider"]
  K["Keycloak adapter<br/>real use"] -.fits.-> S
  F["FakeProvider<br/>tests"] -.fits.-> S
```

| Laptop | This app | Word for it | File |
|---|---|---|---|
| The laptop doing your work | The login rules | **Application** | `identity/application/auth.py` |
| The shape of the socket | "I need something that can check a login" | **Port** | `identity/ports/identity_provider.py` |
| The power station | Keycloak | **Adapter** | chapter 4 |
| The generator you test with | A fake that says yes or no on demand | **Adapter** | `tests/fakes.py` |

The fourth word, **domain**, is the plain facts the rules talk about, here what a user is (`identity/domain/user.py`). On the laptop, think of your documents: they stay the same whatever powers it.

The point to take away: **you can swap what is behind the socket without opening the laptop.** Your tests plug in the fake, the running app plugs in Keycloak, and `auth.py` is the same in both.

There is a second socket, `SessionStore`, for remembering sessions. Redis plugs into it in the running app, and a dictionary does in tests.

### Where the files go

The app is split by **context** first, meaning a part of the app with its own language, and then by layer. `identity` is who you are. `notes` (chapter 5) is what you do.

```
backend/app/
  identity/
    domain/        what a user is
    ports/         what the login rules need from outside
    application/   the login rules
    adapters/      Keycloak, Redis, web routes (chapter 4)
  notes/           chapter 5, with the same four folders
  main.py          plugs adapters into ports (chapter 4)
```

Imports point one way: adapters use the application, ports and domain; the application uses ports and domain; ports use only the domain; the domain uses none of them.

## The login you are about to write

Keep this picture in mind. This chapter writes the middle column.

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as Your rules
  participant K as Keycloak
  B->>A: log me in
  A->>A: invent state, nonce, verifier and remember them
  A->>B: go to Keycloak
  B->>K: username and password
  K->>B: come back with a code
  B->>A: here is the code and the state
  A->>K: swap the code for tokens
  A->>B: here is your session ID
```

## How this works

Each step is the same loop: **write a test, run it, watch it fail, add code, watch it pass.** Type the code rather than pasting it, and guess the result before each run.

```mermaid
flowchart LR
  A["application<br/>the rules"] --> D["domain<br/>who a user is"]
  A --> P["ports<br/>what the rules need"]
  P --> D
  K["Keycloak, Redis<br/>(chapter 4)"] -.implement.-> P
  F["fakes<br/>(this chapter)"] -.implement.-> P
```

You build this straight into your app, on its own branch:

```bash
git switch -c feat/chapter-3
cd backend
uv add "pyjwt[crypto]" redis httpx
mkdir -p app/identity/{domain,ports,application}
touch app/identity/__init__.py app/identity/{domain,ports,application}/__init__.py
```

Run the chapter's commands from `backend`. File paths below start at the top of the repository. After each test run you'll also see an acceptance criteria table. The tests in this chapter aren't tagged for it, so it says `not tested`; ignore it here.

If you get badly stuck, `git show ec3fa6d:backend/app/identity/application/auth.py` shows a finished version. It uses older, flat folders, so its import lines differ. Try for a while first.

## Step 1: who is a user?

The smallest thing in the app. After login, this is all your code needs to know about a person: a permanent ID, a name to show, and their roles. No password, because your app never has it.

**New file: `backend/app/identity/domain/user.py`**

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

Try it:

```bash
uv run python -c "from app.identity.domain.user import User; print(User('1', 'bob', frozenset({'admin'})).is_admin)"
```

It prints `True`.

| In the code | What it means |
|---|---|
| `@dataclass` | Python writes the constructor and comparison for you from the listed fields |
| `frozen=True` | A `User` can't be changed after it is made, so no code can quietly give itself the `admin` role |
| `id` | Keycloak's `sub` claim. Usernames and emails can change; this doesn't, so notes will be owned by it |
| `frozenset` | A set that can't be changed. You only ever ask "is this role in it?" |
| `is_admin` | The one question the app asks about roles, written in one place |

## Step 2: what do the rules need from outside?

Logging in needs someone to check passwords, and somewhere to remember sessions. Write down **what** you need, not **who** provides it. These are the ports.

There are two needs, so two ports, one file each. Each file holds the port and the small bundles of data that pass through it.

| File | Port | What the app can ask | Data in the same file |
|---|---|---|---|
| `identity_provider.py` | `IdentityProvider` | Send people to log in, swap codes for tokens, refresh, log out | `Tokens`, `Authenticated`, `LoginRejected` |
| `session_store.py` | `SessionStore` | Remember things for a while | `PendingLogin`, `Session` |

| Data | What it carries | Lives for |
|---|---|---|
| `Tokens` | The access and refresh tokens | As long as the session |
| `Authenticated` | What Keycloak told us: the user, the tokens, when they expire | Passed along, not stored |
| `LoginRejected` | The one error for "no" | |
| `PendingLogin` | The `verifier` and `nonce` for one login in progress | 5 minutes |
| `Session` | A logged-in person, their tokens and a hard end time | Up to 8 hours |

**New file: `backend/app/identity/ports/identity_provider.py`**

```python
"""What the application needs from whoever checks logins."""

from dataclasses import dataclass
from typing import Protocol

from app.identity.domain.user import User


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str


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
```

**New file: `backend/app/identity/ports/session_store.py`**

```python
"""What the application needs from wherever sessions are kept."""

from dataclasses import dataclass
from typing import Protocol

from app.identity.domain.user import User
from app.identity.ports.identity_provider import Tokens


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


class SessionStore(Protocol):
    def save_login(self, state: str, login: PendingLogin, ttl: int) -> None: ...

    def take_login(self, state: str) -> PendingLogin | None:
        """Return the pending login and delete it, so a state works only once."""
        ...

    def save_session(self, session_id: str, session: Session, ttl: int) -> None: ...

    def get_session(self, session_id: str) -> Session | None: ...

    def delete_session(self, session_id: str) -> None: ...
```

A `Protocol` is a list of method names and their inputs, with `...` where the code would be. Any class that has those methods fits, without inheriting from anything. That is the socket shape.

The two tokens are different things:

- The **access token** is short-lived (5 minutes) and says who you are and your roles.
- The **refresh token** is used to get a new access token without asking for the password again. It is the more valuable one, which is why both stay on the server.

## Step 3: stand-ins

To test without Keycloak and Redis, write small fakes that fit the ports. They are adapters too, only very simple ones.

| Fake | Stands in for | What it lets a test do |
|---|---|---|
| `FakeProvider` | Keycloak | Accept only `good-code`, change the user, or refuse a refresh on demand |
| `MemoryStore` | Redis | Keep things in two dictionaries you can look inside |
| `Clock` | The real time | Jump 8 hours forward instantly |

`ALICE` has no roles and `BOB` is an admin.

**New file: `backend/tests/fakes.py`**

```python
"""Stand-ins for Keycloak and Redis, so the application can be tested alone."""

from app.identity.domain.user import User
from app.identity.ports.identity_provider import Authenticated, LoginRejected, Tokens
from app.identity.ports.session_store import PendingLogin, Session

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

## Step 4: log in

Write the test first. `start_login` is what happens when you click "log in"; `finish_login` is what happens when Keycloak sends you back.

In the test, `world` is a **fixture**: pytest builds a fresh service, fake provider, store and clock for each test that asks for it. `log_in` is a shortcut for "start, then come back with a good code". `_` means "a value I don't need".

**New file: `backend/tests/test_auth_service.py`**

```python
import pytest

from app.identity.application.auth import AuthService
from tests.fakes import Clock, FakeProvider, MemoryStore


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
```

```bash
uv run pytest tests/test_auth_service.py -q
```

It fails with `ModuleNotFoundError`: there is no `app.identity.application.auth` yet. Now write it, with just enough to pass.

**New file: `backend/app/identity/application/auth.py`**

```python
"""Log in, stay logged in, log out. No FastAPI, Redis or Keycloak here."""

import base64
import hashlib
import secrets
import time
from collections.abc import Callable

from app.identity.domain.user import User
from app.identity.ports.identity_provider import Authenticated, IdentityProvider
from app.identity.ports.session_store import PendingLogin, Session, SessionStore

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
        login = self.store.take_login(state)
        result = self.provider.exchange_code(code, login.verifier, login.nonce)
        session_id = secrets.token_urlsafe(32)
        self._save(session_id, result, ends_at=self.clock() + MAX_TTL)
        return session_id

    def current_user(self, session_id: str) -> User | None:
        session = self.store.get_session(session_id)
        return session.user if session else None

    def _ttl(self, ends_at: float) -> int:
        return max(1, min(IDLE_TTL, int(ends_at - self.clock())))

    def _save(self, session_id: str, result: Authenticated, ends_at: float) -> None:
        session = Session(result.user, result.tokens, result.access_expires_at, ends_at)
        self.store.save_session(session_id, session, self._ttl(ends_at))
```

```bash
uv run pytest tests/test_auth_service.py -q
```

`1 passed`.

**`start_login`** makes three random values:

| Value | Where it goes | What it is for |
|---|---|---|
| `state` | The browser and Keycloak | Finding this login again when the reply comes back |
| `verifier` | Stays on your server | PKCE: proves that whoever swaps the code is whoever started the login |
| `nonce` | Written by Keycloak into the ID token | Proves the ID token was made for this login |

Only a **hash** of the verifier (the *challenge*) is sent out. Keycloak keeps the hash, and later hashes the verifier you send to see that they match. Someone who steals the code on the way has no verifier, so the code is useless to them.

**`finish_login`** looks up what was saved, swaps the code for tokens, and saves a session under a new random `session_id`. That ID is all the browser will ever hold. It means nothing by itself, unlike a token, which anyone can read.

**`_ttl`** says how long Redis should keep a session: 30 minutes, or less if the 8-hour limit is closer. A leading `_` marks a helper used only inside the class.

**`clock`** is passed in so tests can control time. In the real app it is `time.time`.

## Step 5: attack your own login

Two attacks. In the first, someone sends you *their* half-finished login, so you end up in their account. In the second, someone replays a used one. **Guess:** will the code from step 4 stop them?

The first attack is easy to miss. An attacker starts a login as themselves, stops before the last step, and gets you to open their callback link. Without a check, your browser is now logged in as the attacker, and every note you write goes into their account.

The defence: when a login starts, the web layer also puts `state` in a cookie in **that** browser. On return, the two must match. Your browser never got the attacker's cookie.

**In `backend/tests/test_auth_service.py`, replace the `AuthService` import line with these two:**

```python
from app.identity.application.auth import AuthService
from app.identity.ports.identity_provider import LoginRejected
```

**Add to the end of `backend/tests/test_auth_service.py`:**

```python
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
```

```bash
uv run pytest tests/test_auth_service.py -q
```

`2 failed, 1 passed`. It stops neither. `pytest.raises` means "this must raise that error", and nothing was raised. Add the checks.

**In `backend/app/identity/application/auth.py`, replace the `identity_provider` import line:**

```python
from app.identity.ports.identity_provider import Authenticated, IdentityProvider, LoginRejected
```

**In `backend/app/identity/application/auth.py`, replace the whole `finish_login` method:**

```python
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
```

```bash
uv run pytest tests/test_auth_service.py -q
```

`3 passed`. Three checks now happen before Keycloak is even asked:

| Line | Stops |
|---|---|
| `not browser_state` | A callback from a browser that never started a login |
| `secrets.compare_digest(state, browser_state)` | The attacker's link. It compares in a way whose timing gives nothing away |
| `login is None` | A replay or an expired login, because `take_login` deletes as it reads |

## Step 6: time passes

An access token lasts minutes and a session lasts hours. What should happen in between? Three rules:

1. When the access token expires, ask Keycloak again, so changed roles show up.
2. If Keycloak refuses, the session is over.
3. After 8 hours it ends, however busy you are.

Rule 1 matters more than it looks. Your app reads roles from the session, not from Keycloak on every request. If an admin removes someone's role or disables them, the app finds out at the next refresh, so within about 5 minutes. A shorter token life means faster effect and more calls to Keycloak.

**In `backend/tests/test_auth_service.py`, change the `AuthService` import to include `MAX_TTL`:**

```python
from app.identity.application.auth import MAX_TTL, AuthService
```

**In `backend/tests/test_auth_service.py`, add `BOB` to the fakes import:**

```python
from tests.fakes import BOB, Clock, FakeProvider, MemoryStore
```

**Add to the end of `backend/tests/test_auth_service.py`:**

```python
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
```

```bash
uv run pytest tests/test_auth_service.py -q
```

`3 failed, 3 passed`. `current_user` only reads what was saved at login.

**In `backend/app/identity/application/auth.py`, replace the whole `current_user` method:**

```python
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
```

```bash
uv run pytest tests/test_auth_service.py -q
```

`6 passed`. Read `current_user` from the top. It runs on every request, and each `if` is one way out:

```mermaid
flowchart TD
  S{"Session found?"} -->|no| N["not logged in"]
  S -->|yes| E{"Past 8 hours?"}
  E -->|yes| D["delete it: not logged in"]
  E -->|no| X{"Access token expired?"}
  X -->|no| K["save again, restarting the idle timer"]
  X -->|yes| R{"Keycloak agrees to refresh?"}
  R -->|no| D
  R -->|yes| U["save the new roles and tokens"]
```

There is no code for "30 minutes idle": Redis deletes the session by itself when its time runs out, and each request sets the time again.

## Step 7: log out

Forgetting the session in your app is not enough. Keycloak still has one, so the next "log in" would let you straight back in.

So there are two sessions to end:

| Session | Kept in | Ended by |
|---|---|---|
| Yours | Redis, found by the session ID | `store.delete_session` |
| Keycloak's | Keycloak, found by a cookie on its own pages | `provider.logout(refresh_token)` |

**Add to the end of `backend/tests/test_auth_service.py`:**

```python
def test_logout_ends_both_sessions(world) -> None:
    auth, provider, store, _ = world
    session_id = log_in(auth)

    auth.logout(session_id)

    assert store.sessions == {}
    assert provider.logged_out == ["refresh"]
```

```bash
uv run pytest tests/test_auth_service.py -q
```

`1 failed, 6 passed`. Add `logout`, and `user_from_bearer`, which chapter 4 uses for Postman.

**In `backend/app/identity/application/auth.py`, add these two methods above `_ttl`:**

```python
    def user_from_bearer(self, access_token: str) -> User:
        return self.provider.verify_bearer(access_token)

    def logout(self, session_id: str) -> None:
        session = self.store.get_session(session_id)
        if session is None:
            return
        self.store.delete_session(session_id)
        self.provider.logout(session.tokens.refresh_token)
```

```bash
uv run pytest tests/test_auth_service.py -q
```

`7 passed`, in well under a second, with nothing else running (NFR-011).

`logout` deletes your session **first**. If Keycloak then can't be reached, you are still logged out of the app.

`user_from_bearer` is one line: there is no session, so it just asks the provider to check the token. The checking itself is Keycloak-specific, so it belongs in the adapter.

## Break it

Make one change, guess which test fails, run the tests, then undo it.

| Change in `auth.py` | What you would have shipped |
|---|---|
| Delete the `compare_digest` condition, keeping `not browser_state` | Login forgery |
| Delete the `if now >= session.ends_at` block | Sessions that never end |
| In `logout`, delete the last line | A user who is logged straight back in |

## On your own

No code is given for this one. Write a test that an unknown session ID returns no user, and that logging it out does not crash. Run it. Did you need to change `auth.py`?

## Finish

Look at the imports at the top of `auth.py`: Python's own modules, your ports and your `User`. No FastAPI, no `redis`, no `httpx`. `AuthService` has never heard of Keycloak or Redis. Chapter 4 writes the two real adapters, and none of this code changes.

Commit your work on the branch and merge it into `main`.

Then type `/vbench:tutor chapter 3`.

Next: [chapter 4](04-login.md)
