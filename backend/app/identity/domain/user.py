from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    """The person making a request. Built only from a verified token."""

    id: str
    username: str
    roles: frozenset[str] = frozenset()

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles
