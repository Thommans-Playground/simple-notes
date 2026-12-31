# The big picture

## What we are building

A notes app, built to learn Keycloak. People log in through Keycloak, write their own notes, and an admin can see how many notes each person has.

**One rule to remember:** Keycloak says **who you are**. Your app decides **what you may do**.

```mermaid
flowchart LR
  B["Browser<br/>Next.js pages"] -->|"session cookie"| A["FastAPI<br/>the rules"]
  P["Postman"] -->|"bearer token"| A
  B -->|"password"| K["Keycloak<br/>accounts and roles"]
  A -->|"code, refresh"| K
  A --> R[("Redis<br/>sessions")]
  A --> D[("PostgreSQL<br/>notes")]
  K --> D
```

| Piece | Holds | Built? |
|---|---|---|
| Keycloak | Accounts, passwords, roles | Set up |
| FastAPI | Login and permission rules | Only `/health`. You add login in chapters 3 and 4 |
| Redis | Sessions and tokens | Running, not yet used |
| PostgreSQL | Keycloak's data; later, notes | Keycloak's only |
| Next.js | The screens | No |

## Inside the backend

The `identity` context, as it will be after chapter 4:

```mermaid
flowchart LR
  IN["routes.py"] --> APP["application<br/>AuthService"] --> DOM["domain<br/>User"]
  APP --> PORTS["ports"]
  KC["keycloak.py"] -.-> PORTS
  RS["redis_store.py"] -.-> PORTS
```

The middle never imports the edges, so its rules are tested with nothing running. The code is split by context first (`identity`, then `notes`), and each has its own `domain`, `ports`, `application` and `adapters` folders.

## The road

```mermaid
flowchart LR
  C1["1 Setup"] --> C2["2 Keycloak"] --> C3["3 Rules"] --> C4["4 Login"] --> C5["5 Notes"] --> C6["6 Admin"] --> C7["7 Frontend"] --> C8["8 Hardening"]
```

| Chapter | You get | How you know it works | State |
|---|---|---|---|
| [1. Setup](01-setup.md) | Four services in Docker | `/health` answers, 1 test | Ready |
| [2. Keycloak basics](02-keycloak-basics.md) | Realm, client, role, users | Log in by hand and read a token | Ready |
| [3. Hexagonal skeleton](03-hexagonal.md) | Login rules | 7 tests, nothing running | Ready |
| [4. Login](04-login.md) | Real login, browser and Postman | 17 tests, then real requests | Ready |
| 5. Notes CRUD | Your own notes, stored | A user can't reach another's note | Not written |
| 6. Admin view | Note counts per person | Only admins; no note content | Not written |
| 7. Frontend | Next.js screens | Log in and manage notes in a browser | Not written |
| 8. Hardening | CSRF, headers, expiry, attack tests | The attacks fail | Not written |

## Tests

| Test file | Written in | Proves |
|---|---|---|
| `test_health.py` | Chapter 1 | The API answers |
| `test_auth_service.py` | Chapter 3 | Login, replay, expiry and logout rules |
| `test_token_checks.py` | Chapter 4 | Forged and misdirected tokens are refused |
| `test_api.py` | Chapter 4 | Cookies and status codes: 401, 403, 200 |

None of these talk to a real Keycloak or Redis. You check that by hand with the checkpoints in each chapter.

```bash
cd backend && uv run pytest
```

The table it prints lists the [acceptance criteria](../usecases). `not tested` means no test claims that criterion yet.

Chapter 1 is done in the repository, and so is the realm file from chapter 2. The code for chapters 3 onwards is yours to write. Until then, most criteria show `not tested`.
