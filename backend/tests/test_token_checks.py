"""The token checks, using a key made here instead of Keycloak's."""

import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.adapters.keycloak import KeycloakProvider
from app.application.ports import LoginRejected
from app.config import Settings

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class Keys:
    def get_signing_key_from_jwt(self, token: str):
        return SimpleNamespace(key=KEY.public_key())


def token(key=KEY, **changes) -> str:
    claims = {
        "sub": "id-alice",
        "iss": "http://localhost:8081/realms/simple-notes",
        "aud": "notes-backend",
        "typ": "Bearer",
        "exp": time.time() + 60,
    } | changes
    return jwt.encode(claims, key, algorithm="RS256")


provider = KeycloakProvider(Settings(), signing_keys=Keys())


def test_a_good_token_is_accepted() -> None:
    assert provider.verify_bearer(token()).id == "id-alice"


@pytest.mark.parametrize(
    "bad",
    [
        token(key=OTHER_KEY),
        token(iss="http://evil.test/realms/simple-notes"),
        token(aud="another-app"),
        token(exp=time.time() - 60),
        token(typ="ID"),
    ],
    ids=["wrong signature", "wrong issuer", "wrong audience", "expired", "not an access token"],
)
@pytest.mark.acceptance("AC-001-09")
def test_a_bad_token_is_refused(bad: str) -> None:
    with pytest.raises(LoginRejected):
        provider.verify_bearer(bad)
