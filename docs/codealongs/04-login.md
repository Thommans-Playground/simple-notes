# Chapter 4: Login, sessions and Postman

**You will build:** the Keycloak adapter, the Redis adapter and the web routes, then log in for real from a browser and from Postman.

**You need:** [chapter 3](03-hexagonal.md), and [chapter 2](02-keycloak-basics.md) for what a realm and a client are.

## Steps at a glance

| Step | You do | Test it: what you should see |
|---|---|---|
| 1 | Settings | No test yet |
| 2 | What is in a token | Reading only |
| 3 | Token checks | `2 failed`, then `6 passed` |
| 4 | Talk to Keycloak | Still `6 passed` |
| 5 | Redis sessions | A login printed once, then `None` |
| 6 | Web routes | `3 failed`, then up to `17 passed` |
| 7 | The Postman client | Reading only |
| 8 | Run it for real | Log in from the browser and Postman |

[The big picture](00-overview.md) shows where this chapter fits.

## Where we are

Chapter 3 wrote the rules and plugged fakes into them. Now you write the real things to plug in.

```mermaid
flowchart LR
  W["routes.py<br/>HTTP"] --> S["AuthService<br/>(chapter 3)"]
  S --> P1["IdentityProvider"]
  S --> P2["SessionStore"]
  KC["keycloak.py"] -.-> P1
  RD["redis_store.py"] -.-> P2
  M["main.py"] -->|connects| W
```

Nothing in `identity/application` or `identity/domain` changes. If you find yourself editing them, something has leaked.

After each test run, `tests/conftest.py` prints a table of **acceptance criteria** from `docs/usecases`. A test joins the table through its `@pytest.mark.acceptance(...)` line. Use `--uc UC-001` to run one use case, or `--ac AC-001-09` for one criterion.

## Set up

Start from your finished chapter 3, on a new branch:

```bash
git switch -c feat/chapter-4
cd backend
mkdir -p app/identity/adapters/api
touch app/identity/adapters/__init__.py app/identity/adapters/api/__init__.py
```

Run this chapter's commands from `backend`. If you get badly stuck, `git show ec3fa6d:backend/app/identity/adapters/keycloak.py` shows a finished version. It uses older, flat folders, so its import lines differ.

## Step 1: settings

The adapters need addresses and secrets. These come from environment variables, so no secret is written in code (NFR-007).

**New file: `backend/app/config.py`**

```python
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
```

One setting needs explaining: there are **two** Keycloak addresses.

| Setting | Value in Docker | Used by |
|---|---|---|
| `keycloak_public_url` | `http://localhost:8081` | Your browser, and the issuer written in every token |
| `keycloak_internal_url` | `http://keycloak:8080` | The API container. Inside a container, `localhost` means the container itself |

The defaults are the safe choices: cookies are `Secure`, and bearer tokens are refused unless you switch them on.

## Step 2: what is in a token?

A token from Keycloak is a **JWT**: three parts joined by dots.

```
header . claims . signature
```

The header and claims are only base64, so **anyone can read them and anyone can write them**. What makes a token trustworthy is the signature. Keycloak signs with a private key that only it holds, and publishes the matching public key for checking.

Think of a sealed letter: anyone can write "I am the admin" on paper, but they can't copy the seal.

Before your app believes a token, it asks five questions:

| Question | Claim | Without it |
|---|---|---|
| Did Keycloak really write this? | signature | Anyone can invent a token |
| Was it our realm? | `iss` | A token from another realm works |
| Is it still valid? | `exp` | A stolen token works for ever |
| Was it meant for us? | `aud` or `azp` | A token for another app works here |
| Is it the right kind? | `typ` | An ID token is used as an access token |

## Step 3: test the checks first

The test makes its own signing key, so it needs no Keycloak. `OTHER_KEY` plays the attacker. Each entry in `parametrize` is one forged or wrong token.

**New file: `backend/tests/test_token_checks.py`**

```python
"""The token checks, using a key made here instead of Keycloak's."""

import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.config import Settings
from app.identity.adapters.keycloak import KeycloakProvider
from app.identity.ports.identity_provider import LoginRejected

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class Keys:
    def get_signing_key_from_jwt(self, token: str):
        return SimpleNamespace(key=KEY.public_key())


def token(key=KEY, **changes) -> str:
    claims = {
        "sub": "id-alice",
        "iss": "http://localhost:8081/realms/simple-notes",
        "aud": "notes-backend",
        "typ": "Bearer",
        "exp": time.time() + 60,
    } | changes
    return jwt.encode(claims, key, algorithm="RS256")


provider = KeycloakProvider(Settings(), signing_keys=Keys())


def test_a_good_token_is_accepted() -> None:
    assert provider.verify_bearer(token()).id == "id-alice"


@pytest.mark.parametrize(
    "bad",
    [
        token(key=OTHER_KEY),
        token(iss="http://evil.test/realms/simple-notes"),
        token(aud="another-app"),
        token(exp=time.time() - 60),
        token(typ="ID"),
    ],
    ids=["wrong signature", "wrong issuer", "wrong audience", "expired", "not an access token"],
)
@pytest.mark.acceptance("AC-001-09")
def test_a_bad_token_is_refused(bad: str) -> None:
    with pytest.raises(LoginRejected):
        provider.verify_bearer(bad)
```

```bash
uv run pytest tests/test_token_checks.py -q
```

It fails because there is no Keycloak adapter yet. Write a first version that checks only the signature, issuer and expiry.

**New file: `backend/app/identity/adapters/keycloak.py`**

```python
"""Keycloak, spoken to over OpenID Connect. Implements IdentityProvider."""

import time
from urllib.parse import urlencode

import httpx
import jwt

from app.config import Settings
from app.identity.domain.user import User
from app.identity.ports.identity_provider import Authenticated, LoginRejected, Tokens


class KeycloakProvider:
    def __init__(self, settings: Settings, signing_keys=None, http: httpx.Client | None = None) -> None:
        self.settings = settings
        # The browser uses the public address; this container uses the internal one.
        self.issuer = f"{settings.keycloak_public_url}/realms/{settings.realm}"
        self.public = f"{self.issuer}/protocol/openid-connect"
        self.internal = f"{settings.keycloak_internal_url}/realms/{settings.realm}/protocol/openid-connect"
        self.keys = signing_keys or jwt.PyJWKClient(f"{self.internal}/certs")
        self.http = http or httpx.Client(timeout=10)

    def verify_bearer(self, access_token: str) -> User:
        claims = self._decode(access_token, audience=None)
        return self._user(claims)

    def _decode(self, token: str, audience: str | None) -> dict:
        """Check signature, issuer, expiry and, when given, audience."""
        try:
            key = self.keys.get_signing_key_from_jwt(token).key
            return jwt.decode(
                token,
                key,
                algorithms=["RS256"],  # fixed here: never taken from the token
                issuer=self.issuer,
                audience=audience,
                options={"require": ["exp", "iss", "sub"], "verify_aud": audience is not None},
            )
        except jwt.PyJWTError as error:
            raise LoginRejected(f"invalid token: {error}") from error

    def _user(self, claims: dict) -> User:
        return User(
            id=claims["sub"],
            username=claims.get("preferred_username", ""),
            roles=frozenset(claims.get("realm_access", {}).get("roles", [])),
        )
```

**Guess:** which of the five bad tokens still get in?

```bash
uv run pytest tests/test_token_checks.py -q
```

`2 failed, 4 passed`. The token for **another app** and the **ID token** were accepted. Both are genuinely signed by Keycloak, which is why a signature alone is not enough.

In `_decode`, notice `algorithms=["RS256"]`. A token's header names its own algorithm, and trusting that has let attackers pass unsigned tokens in other apps. You fix the choice in code.

`PyJWKClient` downloads Keycloak's public keys and caches them. The token's header says which key to use.

**In `backend/app/identity/adapters/keycloak.py`, replace `verify_bearer`:**

```python
    def verify_bearer(self, access_token: str) -> User:
        """For callers such as Postman. The token must be meant for this API."""
        claims = self._decode(access_token, audience=self.settings.client_id)
        if claims.get("typ") != "Bearer":
            raise LoginRejected("this is not an access token")
        return self._user(claims)
```

```bash
uv run pytest tests/test_token_checks.py -q
```

`6 passed`. All five forgeries are refused, and the good token still works.

## Step 4: talk to Keycloak

Now the rest of the `IdentityProvider` port. Four of these are web requests or web addresses.

| Method | What it sends | Where |
|---|---|---|
| `authorization_url` | Nothing: it builds the address your browser visits | Public |
| `exchange_code` | The code, the verifier and the client secret | Internal `/token` |
| `refresh` | The refresh token and the client secret | Internal `/token` |
| `logout` | The refresh token and the client secret | Internal `/logout` |

The **client secret** proves to Keycloak that the request comes from your backend. It never goes to the browser.

**In `backend/app/identity/adapters/keycloak.py`, add these four methods above `verify_bearer`:**

```python
    def authorization_url(self, state: str, nonce: str, challenge: str) -> str:
        query = urlencode({
            "client_id": self.settings.client_id,
            "redirect_uri": self.settings.redirect_uri,
            "response_type": "code",
            "scope": "openid",
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        })
        return f"{self.public}/auth?{query}"

    def exchange_code(self, code: str, verifier: str, nonce: str) -> Authenticated:
        body = self._token_request({
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.settings.redirect_uri,
            "code_verifier": verifier,
        })
        identity = self._decode(body.get("id_token", ""), audience=self.settings.client_id)
        if identity.get("nonce") != nonce:
            raise LoginRejected("the ID token was not issued for this login")
        return self._authenticated(body)

    def refresh(self, refresh_token: str) -> Authenticated:
        return self._authenticated(
            self._token_request({"grant_type": "refresh_token", "refresh_token": refresh_token})
        )

    def logout(self, refresh_token: str) -> None:
        self.http.post(f"{self.internal}/logout", data=self._client({"refresh_token": refresh_token}))
```

**In `backend/app/identity/adapters/keycloak.py`, add these two helpers above `_decode`:**

```python
    def _client(self, data: dict) -> dict:
        return data | {"client_id": self.settings.client_id, "client_secret": self.settings.client_secret}

    def _token_request(self, data: dict) -> dict:
        response = self.http.post(f"{self.internal}/token", data=self._client(data))
        if response.status_code != 200:
            raise LoginRejected(response.json().get("error", "token request failed"))
        return response.json()
```

**In `backend/app/identity/adapters/keycloak.py`, add this above `_user`:**

```python
    def _authenticated(self, body: dict) -> Authenticated:
        # Keycloak does not list the client in this token's audience; check `azp` instead.
        claims = self._decode(body["access_token"], audience=None)
        if claims.get("azp") != self.settings.client_id:
            raise LoginRejected("the token was issued to another client")
        return Authenticated(
            user=self._user(claims),
            tokens=Tokens(body["access_token"], body["refresh_token"]),
            access_expires_at=time.time() + body["expires_in"] - 10,
        )
```

Read `exchange_code` and `_authenticated` together. Two tokens come back and each is checked differently:

| Token | Meant for | Checks beyond signature, issuer and expiry |
|---|---|---|
| ID token | Your app, to say "this person logged in" | Audience is `notes-backend`, and the `nonce` is the one you made |
| Access token | An API, to say "this person may call you" | `azp` (who it was issued to) is `notes-backend` |

The roles are read from the access token, under `realm_access.roles`. `expires_in - 10` refreshes a little early, so a token doesn't die in the middle of a request.

```bash
uv run pytest tests/test_token_checks.py -q
```

`6 passed`: nothing you added has broken the checks.

## Step 5: remember things in Redis

Redis stores a value under a name (a **key**) and can delete it by itself after a set time. That suits sessions exactly.

**New file: `backend/app/identity/adapters/redis_store.py`**

```python
"""Pending logins and sessions in Redis. Implements SessionStore."""

import hashlib
import json
from dataclasses import asdict

import redis

from app.identity.domain.user import User
from app.identity.ports.identity_provider import Tokens
from app.identity.ports.session_store import PendingLogin, Session


def _key(kind: str, secret: str) -> str:
    # Store a hash, so reading Redis does not give away usable session IDs.
    return f"{kind}:{hashlib.sha256(secret.encode()).hexdigest()}"


class RedisSessionStore:
    def __init__(self, url: str, password: str | None) -> None:
        self.redis = redis.Redis.from_url(url, password=password, decode_responses=True)

    def save_login(self, state: str, login: PendingLogin, ttl: int) -> None:
        self.redis.set(_key("login", state), json.dumps(asdict(login)), ex=ttl)

    def take_login(self, state: str) -> PendingLogin | None:
        raw = self.redis.getdel(_key("login", state))
        return PendingLogin(**json.loads(raw)) if raw else None

    def save_session(self, session_id: str, session: Session, ttl: int) -> None:
        data = asdict(session)
        data["user"]["roles"] = sorted(session.user.roles)
        self.redis.set(_key("session", session_id), json.dumps(data), ex=ttl)

    def get_session(self, session_id: str) -> Session | None:
        raw = self.redis.get(_key("session", session_id))
        if not raw:
            return None
        data = json.loads(raw)
        user = data["user"]
        return Session(
            user=User(user["id"], user["username"], frozenset(user["roles"])),
            tokens=Tokens(**data["tokens"]),
            access_expires_at=data["access_expires_at"],
            ends_at=data["ends_at"],
        )

    def delete_session(self, session_id: str) -> None:
        self.redis.delete(_key("session", session_id))
```

| Line | Why |
|---|---|
| `ex=ttl` | Redis deletes the entry when the time is up. This is the 30-minute idle limit |
| `getdel` | Read and delete in one step, so two requests can't both use one login |
| `_key` hashes the ID | Someone who can read Redis sees hashes, not IDs they could put in a cookie |
| `sorted(session.user.roles)` | JSON has no sets, so roles are saved as a list and turned back on reading |

Try it against your running Redis. A pending login should come back once, then never again:

```bash
REDIS_PASSWORD=$(grep '^REDIS_PASSWORD=' ../.env | cut -d= -f2) uv run python -c "
import os
from app.identity.adapters.redis_store import RedisSessionStore
from app.identity.ports.session_store import PendingLogin
store = RedisSessionStore('redis://localhost:6379/0', os.environ['REDIS_PASSWORD'])
store.save_login('demo', PendingLogin('v', 'n'), 60)
print(store.take_login('demo'))
print(store.take_login('demo'))
"
```

It prints the login, then `None`.

## Step 6: the web routes

Routes turn HTTP into calls on `AuthService`, and answers back into HTTP. They decide nothing about security rules; they only carry cookies and status codes.

Two cookies are used, each with these flags:

| Flag | Effect |
|---|---|
| `HttpOnly` | JavaScript can't read it, so an injected script can't steal the session |
| `SameSite=Lax` | Other sites can't make your browser send it with their form posts |
| `Secure` | Sent over HTTPS only. Off here, because local development is plain HTTP |

Write the tests first. They use the fakes from chapter 3, so no services are needed.

**New file: `backend/tests/test_api.py`**

```python
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.identity.application.auth import AuthService
from app.main import create_app
from tests.fakes import BOB, Clock, FakeProvider, MemoryStore


def build(allow_bearer: bool = False):
    clock = Clock()
    provider = FakeProvider(clock)
    auth = AuthService(provider, MemoryStore(), clock)
    app = create_app(Settings(cookie_secure=False, allow_bearer=allow_bearer), auth)
    return TestClient(app, follow_redirects=False), provider


def log_in(client: TestClient) -> None:
    client.get("/auth/login")
    state = client.cookies["login_state"]
    client.get(f"/auth/callback?code=good-code&state={state}")


@pytest.mark.acceptance("AC-001-08")
def test_me_needs_a_login() -> None:
    client, _ = build()

    assert client.get("/auth/me").status_code == 401


@pytest.mark.acceptance("AC-001-01", "AC-001-07")
def test_login_then_me_then_logout() -> None:
    client, _ = build()
    log_in(client)

    assert client.get("/auth/me").json()["username"] == "alice"
    client.post("/auth/logout")
    assert client.get("/auth/me").status_code == 401


@pytest.mark.acceptance("AC-002-01")
def test_only_an_admin_passes_the_admin_check() -> None:
    client, provider = build()
    log_in(client)
    assert client.get("/admin/check").status_code == 403

    provider.user = BOB
    log_in(client)
    assert client.get("/admin/check").status_code == 200


@pytest.mark.acceptance("AC-001-10")
def test_bearer_tokens_are_ignored_unless_switched_on() -> None:
    headers = {"Authorization": "Bearer good-token"}

    assert build()[0].get("/auth/me", headers=headers).status_code == 401
    assert build(allow_bearer=True)[0].get("/auth/me", headers=headers).status_code == 200
```

`main.py` is the one place that knows every adapter and plugs them together.

**Replace the whole of `backend/app/main.py`:**

```python
"""Connects the adapters to the application. The only place that knows them all."""

from fastapi import FastAPI

from app.config import Settings, load_settings
from app.identity.adapters.api.routes import router
from app.identity.adapters.keycloak import KeycloakProvider
from app.identity.adapters.redis_store import RedisSessionStore
from app.identity.application.auth import AuthService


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
```

Now a first version of the routes: log in, come back, and say who you are.

**New file: `backend/app/identity/adapters/api/routes.py`**

```python
"""HTTP in, HTTP out. Decisions belong to the application layer."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.identity.application.auth import LOGIN_TTL, AuthService
from app.identity.domain.user import User
from app.identity.ports.identity_provider import LoginRejected

SESSION_COOKIE = "session"
STATE_COOKIE = "login_state"

router = APIRouter()


def auth_service(request: Request) -> AuthService:
    return request.app.state.auth


Auth = Annotated[AuthService, Depends(auth_service)]


def current_user(
    auth: Auth,
    session: Annotated[str | None, Cookie()] = None,
) -> User:
    user = auth.current_user(session) if session else None
    if user is None:
        raise HTTPException(401, "not logged in")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def _cookie_options(request: Request) -> dict:
    return {"httponly": True, "samesite": "lax", "secure": request.app.state.settings.cookie_secure}


@router.get("/auth/login")
def login(request: Request, auth: Auth) -> RedirectResponse:
    state, url = auth.start_login()
    response = RedirectResponse(url, status_code=302)
    response.set_cookie(STATE_COOKIE, state, max_age=LOGIN_TTL, **_cookie_options(request))
    return response


@router.get("/auth/callback")
def callback(
    request: Request,
    auth: Auth,
    code: str = "",
    state: str = "",
    login_state: Annotated[str | None, Cookie()] = None,
) -> RedirectResponse:
    try:
        session_id = auth.finish_login(code, state, login_state)
    except LoginRejected as error:
        raise HTTPException(400, str(error)) from error
    response = RedirectResponse("/auth/me", status_code=302)
    response.set_cookie(SESSION_COOKIE, session_id, **_cookie_options(request))
    response.delete_cookie(STATE_COOKIE)
    return response


@router.get("/auth/me")
def me(user: CurrentUser) -> dict:
    return {"id": user.id, "username": user.username, "is_admin": user.is_admin, "roles": sorted(user.roles)}
```

`Depends(current_user)` means "run `current_user` first, and give me its result". Any route that asks for `CurrentUser` is protected, and one that doesn't is open to everyone.

```bash
uv run pytest tests/test_api.py -q
```

`3 failed, 1 passed`. Logout, the admin check and bearer tokens are still missing. Add them one at a time.

### Logout

It is a `POST`, not a `GET`, so that a link or image on another site can't log you out.

**Add to the end of `backend/app/identity/adapters/api/routes.py`:**

```python
@router.post("/auth/logout")
def logout(auth: Auth, session: Annotated[str | None, Cookie()] = None) -> JSONResponse:
    if session:
        auth.logout(session)
    response = JSONResponse({"status": "logged out"})
    response.delete_cookie(SESSION_COOKIE)
    return response
```

```bash
uv run pytest tests/test_api.py -q
```

`2 failed, 2 passed`.

### Admin only

Two different refusals: **401** means "I don't know who you are", and **403** means "I know, and you may not".

**In `backend/app/identity/adapters/api/routes.py`, add this above `_cookie_options`:**

```python
def require_admin(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "admin role required")
    return user
```

**Add to the end of `backend/app/identity/adapters/api/routes.py`:**

```python
@router.get("/admin/check")
def admin_check(user: Annotated[User, Depends(require_admin)]) -> dict[str, str]:
    return {"status": "you are an admin", "username": user.username}
```

```bash
uv run pytest tests/test_api.py -q
```

`1 failed, 3 passed`.

### Bearer tokens, for Postman

Postman is not a browser and holds its own token, which it sends in a header: `Authorization: Bearer <token>`. This is allowed only when `ALLOW_BEARER_TOKENS` is on. Notice that the route changes and `AuthService` doesn't.

**In `backend/app/identity/adapters/api/routes.py`, replace the whole `current_user` function:**

```python
def current_user(
    request: Request,
    auth: Auth,
    session: Annotated[str | None, Cookie()] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    """The session cookie, or a bearer token where that is switched on."""
    user = None
    if authorization and request.app.state.settings.allow_bearer:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() == "bearer":
            try:
                user = auth.user_from_bearer(token)
            except LoginRejected:
                user = None
    elif session:
        user = auth.current_user(session)
    if user is None:
        raise HTTPException(401, "not logged in")
    return user
```

```bash
uv run pytest tests/test_api.py tests/test_token_checks.py tests/test_auth_service.py -q
```

`17 passed`: the whole login, tested with nothing running.

## Step 7: tell Keycloak about Postman

Two files change. Postman can't keep a secret safely, so it gets its own **public** client that relies on PKCE alone. In `infra/keycloak/simple-notes-realm.json`, add a comma after the `notes-backend` client and put this after it, inside `clients`:

```json
    {
      "clientId": "postman",
      "protocol": "openid-connect",
      "publicClient": true,
      "standardFlowEnabled": true,
      "directAccessGrantsEnabled": false,
      "redirectUris": ["http://localhost:8001/postman/callback"],
      "attributes": { "pkce.code.challenge.method": "S256" },
      "protocolMappers": [
        {
          "name": "notes-api-audience",
          "protocol": "openid-connect",
          "protocolMapper": "oidc-audience-mapper",
          "config": { "included.client.audience": "notes-backend", "access.token.claim": "true" }
        }
      ]
    }
```

The **mapper** writes `notes-backend` into the token's audience. Without it, your API would refuse Postman's tokens: they would not be meant for it. This is the check you wrote in step 3.

Now make `compose.yaml` match this. The `api` service passes in the settings from step 1 and waits for Keycloak, and Keycloak gets two new settings:

```yaml
name: simple-notes

services:
  api:
    build: ./backend
    environment:
      KEYCLOAK_PUBLIC_URL: http://localhost:8081 # what your browser uses
      KEYCLOAK_INTERNAL_URL: http://keycloak:8080 # what this container uses
      NOTES_CLIENT_SECRET: ${NOTES_CLIENT_SECRET:?set it in .env}
      REDIRECT_URI: http://localhost:8001/auth/callback
      REDIS_URL: redis://redis:6379/0
      REDIS_PASSWORD: ${REDIS_PASSWORD}
      COOKIE_SECURE: "false" # local HTTP only
      ALLOW_BEARER_TOKENS: "true" # for Postman
    volumes:
      - ./backend/app:/app/app:ro
      - ./backend/tests:/app/tests:ro
      - ./docs/usecases:/app/docs/usecases:ro
    ports:
      - "127.0.0.1:8001:8001"
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
      keycloak:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/health')"]
      interval: 5s
      retries: 20

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: notes
      POSTGRES_DB: notes
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?set it in .env}
      KEYCLOAK_DB_PASSWORD: ${KEYCLOAK_DB_PASSWORD:?set it in .env}
    volumes:
      - db-data:/var/lib/postgresql/data
      - ./infra/postgres/init.sql:/docker-entrypoint-initdb.d/init.sql:ro
    ports:
      - "127.0.0.1:5432:5432"
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "127.0.0.1", "-U", "notes", "-d", "notes"]
      interval: 5s
      retries: 20

  redis:
    image: redis:7-alpine
    command: ["redis-server", "--requirepass", "${REDIS_PASSWORD:?set it in .env}"]
    environment:
      REDISCLI_AUTH: ${REDIS_PASSWORD}
    ports:
      - "127.0.0.1:6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      retries: 20

  keycloak:
    image: quay.io/keycloak/keycloak:26.8.4
    command: ["start-dev", "--import-realm"]
    environment:
      KC_BOOTSTRAP_ADMIN_USERNAME: admin
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KEYCLOAK_ADMIN_PASSWORD:?set it in .env}
      KC_DB: postgres
      KC_DB_URL_HOST: db
      KC_DB_URL_DATABASE: keycloak
      KC_DB_USERNAME: keycloak
      KC_DB_PASSWORD: ${KEYCLOAK_DB_PASSWORD}
      KC_HEALTH_ENABLED: "true"
      KC_HOSTNAME: http://localhost:8081 # the issuer written into tokens
      KC_HOSTNAME_BACKCHANNEL_DYNAMIC: "true" # lets the api call keycloak:8080
      NOTES_CLIENT_SECRET: ${NOTES_CLIENT_SECRET:?set it in .env}
    volumes:
      - ./infra/keycloak:/opt/keycloak/data/import:ro
    ports:
      - "127.0.0.1:8081:8080"
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - bash
        - -c
        - >-
          exec 3<>/dev/tcp/127.0.0.1/9000 &&
          printf 'GET /health/ready HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n' >&3 &&
          grep -q '"status": "UP"' <&3
      interval: 5s
      retries: 40

volumes:
  db-data:
```


| Keycloak setting | Why |
|---|---|
| `KC_HOSTNAME=http://localhost:8081` | Every token names this as its issuer, whoever asked for it |
| `KC_HOSTNAME_BACKCHANNEL_DYNAMIC=true` | The API may still call it as `keycloak:8080` |

## Step 8: run it for real

Keycloak skips a realm that already exists. If yours lacks the `postman` client (look under **Clients**), delete the realm: `simple-notes`, **Realm settings**, **Action**, **Delete**. **This removes its users.**

From the top of the repository:

```bash
cd ..
docker compose up -d --build --wait --force-recreate
```

Create `alice` and `bob` as in [chapter 2](02-keycloak-basics.md), section 2.5, and give `bob` the `admin` role.

### In the browser

Open <http://localhost:8001/auth/login> with the developer tools open on the **Network** tab, with **Preserve log** ticked. Follow the requests:

| Request | What happened |
|---|---|
| `/auth/login` → 302 | Your app set the `login_state` cookie and sent you to Keycloak |
| Keycloak's pages | You typed your password there, not into your app |
| `/auth/callback?code=…` → 302 | Code swapped for tokens, session saved, `session` cookie set |
| `/auth/me` → 200 | Who you are |

Then look under **Application**, **Cookies**: you'll find a random `session` value and **no token**. That is NFR-002.

### In Postman

1. **Import** `contracts/simple-notes.postman_collection.json`.
2. Open the folder **API with a token**, tab **Authorization**, and choose **Get New Access Token**. Leave **Authorize using browser** unticked.
3. Log in as `bob`, then choose **Use Token**.
4. Send **Who am I** and **Admin check**.

The token lasts 5 minutes; get a new one when you see `401`.

For the cookie requests, copy the value of the `session` cookie from your browser into the collection variable `session`. It works like a password until it expires, so don't share it.

## Break it

Guess each result before you try it.

| Try | What happens | What it protects against |
|---|---|---|
| Reload the `/auth/callback?...` address from your history | `400` | Replaying a login |
| Change one character of the bearer token | `401` | Forged tokens |
| Send the **ID token** as the bearer token | `401` | Using a token for the wrong purpose |
| As `alice`, open `/admin/check` | `403` | Users doing admin things |
| Remove `bob`'s `admin` role while logged in | `403` within 5 minutes | Old permissions living on |

## Not done yet

Cross-site request forgery protection for changing data, security headers and HTTPS come in chapter 8.

## Finish

Commit your work on the branch and merge it into `main`.

Then type `/vbench:tutor chapter 4`.
