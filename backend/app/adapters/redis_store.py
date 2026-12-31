"""Pending logins and sessions in Redis. Implements SessionStore."""

import hashlib
import json
from dataclasses import asdict

import redis

from app.application.ports import PendingLogin, Session, Tokens
from app.domain.user import User


def _key(kind: str, secret: str) -> str:
    # Store a hash, so reading Redis does not give away usable session IDs.
    return f"{kind}:{hashlib.sha256(secret.encode()).hexdigest()}"


class RedisSessionStore:
    def __init__(self, url: str, password: str | None) -> None:
        self.redis = redis.Redis.from_url(url, password=password, decode_responses=True)

    def save_login(self, state: str, login: PendingLogin, ttl: int) -> None:
        self.redis.set(_key("login", state), json.dumps(asdict(login)), ex=ttl)

    def take_login(self, state: str) -> PendingLogin | None:
        raw = self.redis.getdel(_key("login", state))
        return PendingLogin(**json.loads(raw)) if raw else None

    def save_session(self, session_id: str, session: Session, ttl: int) -> None:
        data = asdict(session)
        data["user"]["roles"] = sorted(session.user.roles)
        self.redis.set(_key("session", session_id), json.dumps(data), ex=ttl)

    def get_session(self, session_id: str) -> Session | None:
        raw = self.redis.get(_key("session", session_id))
        if not raw:
            return None
        data = json.loads(raw)
        user = data["user"]
        return Session(
            user=User(user["id"], user["username"], frozenset(user["roles"])),
            tokens=Tokens(**data["tokens"]),
            access_expires_at=data["access_expires_at"],
            ends_at=data["ends_at"],
        )

    def delete_session(self, session_id: str) -> None:
        self.redis.delete(_key("session", session_id))
