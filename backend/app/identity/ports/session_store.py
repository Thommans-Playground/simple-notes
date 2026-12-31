"""What the application needs from wherever sessions are kept."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PendingLogin: ...


@dataclass(frozen=True)
class Session: ...
