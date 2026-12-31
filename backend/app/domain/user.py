from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: str
    username: str
    roles: frozenset[str] = frozenset()

    @property
    def is_admin(self) -> bool:
        return "admin" in self.roles
