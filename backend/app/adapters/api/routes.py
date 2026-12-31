"""HTTP in, HTTP out. Decisions belong to the application layer."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.application.auth import LOGIN_TTL, AuthService
from app.application.ports import LoginRejected
from app.domain.user import User

SESSION_COOKIE = "session"
STATE_COOKIE = "login_state"

router = APIRouter()


def auth_service(request: Request) -> AuthService:
    return request.app.state.auth


Auth = Annotated[AuthService, Depends(auth_service)]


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


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "admin role required")
    return user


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


@router.post("/auth/logout")
def logout(auth: Auth, session: Annotated[str | None, Cookie()] = None) -> JSONResponse:
    if session:
        auth.logout(session)
    response = JSONResponse({"status": "logged out"})
    response.delete_cookie(SESSION_COOKIE)
    return response


@router.get("/admin/check")
def admin_check(user: Annotated[User, Depends(require_admin)]) -> dict[str, str]:
    return {"status": "you are an admin", "username": user.username}
