"""What the application needs from whoever checks logins."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Tokens: ...


@dataclass(frozen=True)
class Authenticated: ...


class LoginRejected(Exception):
    """The identity provider or a token check said no."""
