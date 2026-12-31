# Chapter 1: Setup

**You will build:** PostgreSQL, Redis and Keycloak running in Docker, and a FastAPI app with a test and hot reload, all in Docker Compose.

**You need:** Docker with Compose, and [uv](https://docs.astral.sh/uv/). Run every command from the repository root unless a step says otherwise.

## Steps at a glance

| Step | You do | Test it: what you should see |
|---|---|---|
| 1.1 | Keep secrets out of Git | `.env` does not show in `git status` |
| 1.2 | Give Keycloak its own database | Checked in *Break it* |
| 1.3 | A small API with a test | `1 passed` |
| 1.4 | A development image | Checked in 1.5 |
| 1.5 | Start the services | All four `healthy`; `/health` answers |

[The big picture](00-overview.md) shows where this chapter fits.

## The pieces

```mermaid
flowchart LR
  B["Browser"] --> A["FastAPI :8001"]
  B --> K["Keycloak :8081"]
  A --> K
  A --> R["Redis :6379"]
  A --> P["PostgreSQL :5432"]
  K --> P
```

| Piece | Its job | What it never does |
|---|---|---|
| Keycloak | Checks who you are (authentication) | Decide which note you may read |
| FastAPI | Decides what you may do (authorisation) | See your password |
| Redis | Holds login sessions and tokens | Hold notes |
| PostgreSQL | Holds notes, and Keycloak's own data | Hold sessions |

The ports are 8001 and 8081, not the usual 8000 and 8080, so this project can run beside others.

## 1.1 Keep secrets out of Git

**File: `.gitignore`**

```gitignore
.env
.venv/
__pycache__/
.pytest_cache/
node_modules/
.next/
```

**File: `.env.example`**

```bash
POSTGRES_PASSWORD=change-me-postgres
KEYCLOAK_DB_PASSWORD=change-me-keycloak-db
REDIS_PASSWORD=change-me-redis
KEYCLOAK_ADMIN_PASSWORD=change-me-admin
```

Copy it, then open `.env` and change each value. Use letters, digits and hyphens only.

```bash
cp .env.example .env
```

`.env.example` is committed and shows which settings exist. `.env` holds the real values and is never committed (NFR-007).

## 1.2 Give Keycloak its own database

One PostgreSQL server holds two databases, with a separate user for each. Keycloak's user cannot read your notes. This script runs once, when the database is first created.

**File: `infra/postgres/init.sql`**

```sql
\getenv kcpw KEYCLOAK_DB_PASSWORD
CREATE ROLE keycloak LOGIN PASSWORD :'kcpw';
CREATE DATABASE keycloak OWNER keycloak;
REVOKE CONNECT ON DATABASE notes FROM PUBLIC;
```

`\getenv` reads the password from the container's environment, so it is not written in the file.

## 1.3 A small API with a test

```bash
mkdir -p backend/app backend/tests
cd backend
uv init --bare --name backend --python 3.14
uv add "fastapi[standard]"
uv add --dev pytest
touch app/__init__.py
cd ..
```

**File: `backend/app/main.py`**

```python
from fastapi import FastAPI

app = FastAPI(title="Simple Notes")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

**File: `backend/tests/test_health.py`**

```python
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_reports_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

Add this to the end of `backend/pyproject.toml`, so pytest can import `app`:

```toml
[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
```

Run the test on your machine:

```bash
cd backend && uv run pytest && cd ..
```

**Lint and format.** Ruff finds likely mistakes and keeps the code in one style. Its settings are in `backend/pyproject.toml`.

```bash
cd backend
uv add --dev ruff
uv run ruff check .    # finds problems; add --fix to repair the safe ones
uv run ruff format .   # formats the code
cd ..
```

In VS Code, install the recommended Ruff extension and it does both each time you save. Ruff may wrap a long line differently from the way a chapter shows it. That changes the layout only.

## 1.4 A development image

**File: `backend/Dockerfile`**

```dockerfile
# Development image: hot reload and test tools. Not for production.
FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH=/opt/venv/bin:$PATH

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked

COPY app ./app
COPY tests ./tests
RUN useradd --create-home dev && chown -R dev /app
USER dev

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--reload", "--reload-dir", "app"]
```

**File: `backend/.dockerignore`**

```gitignore
.venv/
__pycache__/
.pytest_cache/
```

The virtual environment is at `/opt/venv`, away from your code, so the folders mounted from your machine cannot hide it. `--reload` restarts the server when a file in `app` changes.

## 1.5 The services

**File: `compose.yaml`**

```yaml
name: simple-notes

services:
  api:
    build: ./backend
    volumes:
      - ./backend/app:/app/app:ro
      - ./backend/tests:/app/tests:ro
    ports:
      - "127.0.0.1:8001:8001"
    depends_on:
      db:
        condition: service_healthy
      redis:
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
    command: ["start-dev"]
    environment:
      KC_BOOTSTRAP_ADMIN_USERNAME: admin
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KEYCLOAK_ADMIN_PASSWORD:?set it in .env}
      KC_DB: postgres
      KC_DB_URL_HOST: db
      KC_DB_URL_DATABASE: keycloak
      KC_DB_USERNAME: keycloak
      KC_DB_PASSWORD: ${KEYCLOAK_DB_PASSWORD}
      KC_HEALTH_ENABLED: "true"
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

Three things to notice:

- Every port starts with `127.0.0.1`, so nothing is reachable from your network.
- `start-dev` runs Keycloak over plain HTTP with relaxed checks. It is for learning on your own machine, never for a server.
- Keycloak's image has no `curl`, so the health check speaks HTTP through bash. Health is served on port 9000, inside the container only.

The `api` service mounts `app` and `tests` read-only, which is what makes hot reload work. After you add a dependency with `uv add`, rebuild with `docker compose up -d --build`.

Start everything and wait until it is healthy:

```bash
docker compose up -d --build --wait
docker compose ps
```

All four services should say `healthy`.

## Checkpoint

```bash
curl http://localhost:8001/health
docker compose exec api pytest
```

You should see `{"status":"ok"}` and one passing test. Then open <http://localhost:8081> and log in as `admin` with your `KEYCLOAK_ADMIN_PASSWORD`.

To see hot reload, run `docker compose logs -f api`, change `"ok"` in `backend/app/main.py` and save. The log shows a reload, and `curl` shows the new value. Change it back. Press Ctrl+C to stop following the log.

## Break it

```bash
docker compose exec redis env -u REDISCLI_AUTH redis-cli ping
```

Redis answers `NOAUTH Authentication required.` Without `--requirepass`, any program that reached the port could read every session.

```bash
docker compose exec -e PGPASSWORD="$(grep ^KEYCLOAK_DB_PASSWORD .env | cut -d= -f2)" db psql -h 127.0.0.1 -U keycloak -d notes -c 'select 1'
```

PostgreSQL answers `permission denied for database "notes"`. Keycloak's database user cannot reach your notes.

## Troubleshooting

| Problem | Fix |
|---|---|
| `port is already allocated` | Another program has that port. Stop it, or change the left-hand port in `compose.yaml`. |
| You changed a database password and nothing connects | The script in 1.2 runs only once. `docker compose down -v` deletes the data, then start again. |

Next: [chapter 2](02-keycloak-basics.md)
