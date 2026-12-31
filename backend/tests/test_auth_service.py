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


@pytest.mark.acceptance("AC-001-01")
def test_login_creates_a_session(world) -> None:
    auth, *_ = world

    assert auth.current_user(log_in(auth)).username == "alice"


@pytest.mark.acceptance("AC-001-02")
def test_a_login_from_another_browser_is_refused(world) -> None:
    auth, *_ = world
    state, _ = auth.start_login()

    with pytest.raises(LoginRejected):
        auth.finish_login("good-code", state, "someone-else")


@pytest.mark.acceptance("AC-001-03")
def test_a_state_works_only_once(world) -> None:
    auth, *_ = world
    state, _ = auth.start_login()
    auth.finish_login("good-code", state, state)

    with pytest.raises(LoginRejected):
        auth.finish_login("good-code", state, state)


@pytest.mark.acceptance("AC-001-04")
def test_refresh_picks_up_new_roles(world) -> None:
    auth, provider, _, clock = world
    session_id = log_in(auth)
    provider.user = BOB
    clock.now += 301

    assert auth.current_user(session_id).is_admin


@pytest.mark.acceptance("AC-001-05")
def test_a_refused_refresh_ends_the_session(world) -> None:
    auth, provider, store, clock = world
    session_id = log_in(auth)
    provider.refuse_refresh = True
    clock.now += 301

    assert auth.current_user(session_id) is None
    assert session_id not in store.sessions


@pytest.mark.acceptance("AC-001-06")
def test_a_session_has_a_hard_limit(world) -> None:
    auth, _, _, clock = world
    session_id = log_in(auth)
    clock.now += MAX_TTL

    assert auth.current_user(session_id) is None


@pytest.mark.acceptance("AC-001-07")
def test_logout_ends_both_sessions(world) -> None:
    auth, provider, store, _ = world
    session_id = log_in(auth)

    auth.logout(session_id)

    assert store.sessions == {}
    assert provider.logged_out == ["refresh"]
