# Simple Notes

A notes app built to learn Keycloak. Keycloak says **who you are**. The app decides **what you may do**.

The backend is FastAPI in a hexagonal layout, with Redis for sessions and PostgreSQL for data. You build the login and
the notes yourself, by following the codealongs. So far the API has only `/health`.

## Run it

You need Docker and [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env          # then set your own values in .env
docker compose up -d --build --wait
curl http://localhost:8001/health
```

| Service | Address |
|---|---|
| API | <http://localhost:8001> |
| Keycloak | <http://localhost:8081> |

## Check your code

```bash
cd backend
uv run pytest
uv run ruff check .
uv run ruff format .
```

## Where things are

| What | Where |
|---|---|
| Codealongs: start here | [docs/codealongs](docs/codealongs/README.md) |
| The big picture | [00-overview.md](docs/codealongs/00-overview.md) |
| Requirements | [docs/requirements](docs/requirements/README.md) |
| Acceptance criteria | [docs/usecases](docs/usecases) |
| Decisions | [docs/adr](docs/adr/README.md) |
| Open questions | [docs/project/open.md](docs/project/open.md) |
| Postman collection | [contracts](contracts) |
