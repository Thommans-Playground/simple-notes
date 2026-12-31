import pytest
from fastapi.testclient import TestClient

from app.application.auth import AuthService
from app.config import Settings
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
