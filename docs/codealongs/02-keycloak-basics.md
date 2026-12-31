# Chapter 2: Keycloak basics

**You will build:** a realm, a client, a role and two users. Then you will log in by hand and read the tokens.

**You need:** [chapter 1](01-setup.md) finished and its services running.

## Steps at a glance

| Step | You do | Test it: what you should see |
|---|---|---|
| 2.1 | Create the realm | `simple-notes` in the menu |
| 2.2 | Session limits and lockout | Settings saved |
| 2.3 | Create the client | A client secret to copy |
| 2.4 | Create the `admin` role | Listed under Realm roles |
| 2.5 | Create two users | Both listed under Users |
| 2.6 | Log in by hand | A token; only `bob` has `admin` |
| 2.7 | Save the setup as a file | The realm comes back after a reset |

The repository already has the file and settings from 2.7. It also has the `postman` client that chapter 4 adds.

[The big picture](00-overview.md) shows where this chapter fits.

## The words

| Word | Meaning here |
|---|---|
| Realm | A sealed space holding its own users, roles and apps. Yours is `simple-notes`. |
| Client | An application allowed to ask Keycloak to log people in. Yours is the FastAPI backend. |
| Confidential client | A client that can keep a secret. A backend can; code in a browser cannot. |
| Realm role | A label on a user, such as `admin`, sent to the app inside the token. |
| Access token | A short-lived signed statement of who you are and which roles you have. |
| ID token | A signed statement, for the client, that you logged in. |
| Refresh token | Used by the client to get new access tokens without another login. |

The `master` realm is for running Keycloak itself. Never put application users in it.

## 2.1 Create the realm

Open <http://localhost:8081> and log in as `admin`. A yellow banner says this is a temporary admin account. That is fine on your own machine.

1. Choose **Manage realms**, then **Create realm**.
2. **Realm name:** `simple-notes`. Choose **Create**.

Check that the top of the menu now shows `simple-notes`. All the steps below happen in this realm.

## 2.2 Set session limits and lockout

1. **Realm settings**, tab **Sessions**. Set **SSO Session Idle** to 30 minutes and **SSO Session Max** to 8 hours. Choose **Save**. These match NFR-006.
2. **Realm settings**, tab **Security defenses**, then **Brute force detection**. Set **Brute Force Mode** to **Lockout temporarily** and choose **Save**. Repeated wrong passwords now lock the account for a while.

## 2.3 Create the client

**Clients**, then **Create client**.

| Page | Setting | Value |
|---|---|---|
| General settings | Client type | OpenID Connect |
| | Client ID | `notes-backend` |
| Capability config | Client authentication | On |
| | Standard flow | checked |
| | Direct access grants | unchecked |
| | Require PKCE | On |
| | PKCE Method | S256 |
| Login settings | Valid redirect URIs | `http://localhost:8001/auth/callback` |
| | Valid post logout redirect URIs | `http://localhost:8001/` |

Choose **Save**.

| Setting | Why |
|---|---|
| Client authentication on | The backend proves itself with a secret when it swaps a code for tokens. |
| Standard flow only | This is the authorization code flow (NFR-001). |
| Direct access grants off | That flow has the app collect the password itself. Your app must never see it. |
| PKCE with S256 | A stolen authorization code is useless without a value only the backend holds. |
| Exact redirect URI | Keycloak sends the code only to this address. Never use `*`. |

Now open the client's **Credentials** tab and copy the **Client secret**. Add it to `.env`:

```bash
NOTES_CLIENT_SECRET=paste-the-secret-here
```

Add the same name to `.env.example`, with a placeholder value:

```bash
NOTES_CLIENT_SECRET=change-me-client-secret
```

## 2.4 Create the role

**Realm roles**, then **Create role**. **Role name:** `admin`. Choose **Save**.

This `admin` is a role in your application. It is not the Keycloak `admin` account you logged in with.

## 2.5 Create two users

This is what your account administrator will do (FR-001). For each user: **Users**, then **Add user**.

| Field | First user | Second user |
|---|---|---|
| Username | `alice` | `bob` |
| Email | `alice@example.com` | `bob@example.com` |
| First name | Alice | Bob |
| Last name | Example | Example |

Choose **Create**. Fill in every field, or Keycloak asks the person for the missing ones at first login.

Then, for each user, open the **Credentials** tab, choose **Set password**, enter a password, leave **Temporary** on, and save. Temporary forces a new password at first login (FR-002).

Give only `bob` the role: open `bob`, tab **Role mapping**, **Assign role**, choose **Realm roles**, tick `admin`, then **Assign**.

## 2.6 Log in by hand

No app code yet. This script does what your backend will do in chapter 4, so you can watch each step. It uses only Python's standard library.

```mermaid
sequenceDiagram
  participant S as Script
  participant B as Browser
  participant K as Keycloak
  S->>S: make a random verifier, hash it into a challenge
  S->>B: login URL with the challenge
  B->>K: you log in
  K->>B: redirect with a one-time code
  B->>S: you paste the address
  S->>K: code + verifier + client secret
  K->>S: access, ID and refresh tokens
```

**File: `scripts/try_login.py`**

```python
"""Walk through the authorization code flow with PKCE by hand. For learning only."""

import base64
import hashlib
import json
import secrets
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import urlopen

REALM = "http://localhost:8081/realms/simple-notes/protocol/openid-connect"
CLIENT_ID = "notes-backend"
REDIRECT_URI = "http://localhost:8001/auth/callback"


def client_secret() -> str:
    env = Path(__file__).parent.parent / ".env"
    for line in env.read_text().splitlines():
        if line.startswith("NOTES_CLIENT_SECRET="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("Add NOTES_CLIENT_SECRET to .env")


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def claims(token: str) -> dict:
    """Read a token's contents. This does NOT check the signature."""
    payload = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def main() -> None:
    verifier = b64(secrets.token_bytes(32))
    challenge = b64(hashlib.sha256(verifier.encode()).digest())
    state = b64(secrets.token_bytes(16))

    query = urlencode({
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "openid",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    print(f"\n1. Open this in a private browser window:\n\n{REALM}/auth?{query}\n")
    answer = input("2. Log in, then paste the whole address you land on:\n").strip()

    returned = parse_qs(urlparse(answer).query)
    if returned.get("state") != [state]:
        raise SystemExit("state does not match: this reply is not for your request")

    form = urlencode({
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "client_secret": client_secret(),
        "redirect_uri": REDIRECT_URI,
        "code": returned["code"][0],
        "code_verifier": verifier,
    }).encode()
    try:
        with urlopen(f"{REALM}/token", data=form) as response:
            tokens = json.load(response)
    except HTTPError as error:
        raise SystemExit(f"Keycloak refused: {error.read().decode()}")

    for name in ("id_token", "access_token"):
        print(f"\n--- {name} ---\n{json.dumps(claims(tokens[name]), indent=2)}")
    print(f"\nAccess token lives {tokens['expires_in']} seconds.")


if __name__ == "__main__":
    main()
```

```bash
python3 scripts/try_login.py
```

Log in as `alice`. Keycloak makes you set a new password. You then land on a `localhost:8001` page that says `Not Found`. That is expected, because your API has no callback route yet. Copy the address from the address bar and paste it into the script.

## Checkpoint

Run the script once as `alice` and once as `bob`, each in a new private window. Find these in the output:

| Claim | What it tells you |
|---|---|
| `sub` | The user's permanent ID. Your notes will be owned by this, not by the username, which can change. |
| `iss` | Who signed the token: your realm. |
| `exp` | When it stops being valid. |
| `realm_access.roles` | In the access token. `bob` has `admin`; `alice` does not. |

Your backend can read `sub` and the roles from these. It must check the signature, `iss` and `exp` first, which chapter 4 does. The script skips that, so never copy `claims()` into the app.

## Break it

Try each change on its own, then undo it.

| Change | What happens | What it protects against |
|---|---|---|
| Set `REDIRECT_URI` to `http://localhost:9999/steal` | Keycloak shows `Invalid parameter: redirect_uri` | Sending your code to an attacker's site |
| Put `verifier = "x" * 43` just before `form = ...` | `invalid_grant`, PKCE verification failed | Using a stolen code |
| Remove the two `code_challenge` lines | You are sent back with `error=invalid_request` in the address, so the script stops with a `KeyError` | Skipping PKCE |

## 2.7 Save the setup as a file

You clicked all of this together, and `docker compose down -v` would lose it. A realm file rebuilds it (NFR-010).

**File: `infra/keycloak/simple-notes-realm.json`**

```json
{
  "realm": "simple-notes",
  "displayName": "Simple Notes",
  "enabled": true,
  "bruteForceProtected": true,
  "ssoSessionIdleTimeout": 1800,
  "ssoSessionMaxLifespan": 28800,
  "roles": {
    "realm": [{ "name": "admin", "description": "Simple Notes administrator" }]
  },
  "clients": [
    {
      "clientId": "notes-backend",
      "protocol": "openid-connect",
      "publicClient": false,
      "secret": "${NOTES_CLIENT_SECRET}",
      "standardFlowEnabled": true,
      "directAccessGrantsEnabled": false,
      "redirectUris": ["http://localhost:8001/auth/callback"],
      "attributes": {
        "pkce.code.challenge.method": "S256",
        "post.logout.redirect.uris": "http://localhost:8001/"
      }
    }
  ]
}
```

The file holds no secret and no users. `${NOTES_CLIENT_SECRET}` is filled in from the container's environment. Do not commit a full Keycloak export instead: it contains the realm's private signing keys.

In `compose.yaml`, change the `keycloak` service in three places:

1. Replace the `command` line with `command: ["start-dev", "--import-realm"]`.
2. Add this under `environment`:

```yaml
      NOTES_CLIENT_SECRET: ${NOTES_CLIENT_SECRET:?set it in .env}
```

3. Add this below `environment`, at the same indentation as `ports`:

```yaml
    volumes:
      - ./infra/keycloak:/opt/keycloak/data/import:ro
```

Keycloak imports the file only when the realm does not exist. To see it work, delete everything and start again:

```bash
docker compose down -v
docker compose up -d --wait
```

The realm, client, role and settings come back. The users do not, so create `alice` and `bob` again as in 2.5. You will need them in chapter 4.

## Check yourself

Type `/vbench:tutor chapter 2` to be quizzed on this chapter.
