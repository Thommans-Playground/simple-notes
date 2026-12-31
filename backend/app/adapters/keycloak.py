"""Keycloak, spoken to over OpenID Connect. Implements IdentityProvider."""

import time
from urllib.parse import urlencode

import httpx
import jwt

from app.application.ports import Authenticated, LoginRejected, Tokens
from app.config import Settings
from app.domain.user import User


class KeycloakProvider:
    def __init__(self, settings: Settings, signing_keys=None, http: httpx.Client | None = None) -> None:
        self.settings = settings
        # The browser uses the public address; this container uses the internal one.
        self.issuer = f"{settings.keycloak_public_url}/realms/{settings.realm}"
        self.public = f"{self.issuer}/protocol/openid-connect"
        self.internal = f"{settings.keycloak_internal_url}/realms/{settings.realm}/protocol/openid-connect"
        self.keys = signing_keys or jwt.PyJWKClient(f"{self.internal}/certs")
        self.http = http or httpx.Client(timeout=10)

    def authorization_url(self, state: str, nonce: str, challenge: str) -> str:
        query = urlencode({
            "client_id": self.settings.client_id,
            "redirect_uri": self.settings.redirect_uri,
            "response_type": "code",
            "scope": "openid",
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        })
        return f"{self.public}/auth?{query}"

    def exchange_code(self, code: str, verifier: str, nonce: str) -> Authenticated:
        body = self._token_request({
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.settings.redirect_uri,
            "code_verifier": verifier,
        })
        identity = self._decode(body.get("id_token", ""), audience=self.settings.client_id)
        if identity.get("nonce") != nonce:
            raise LoginRejected("the ID token was not issued for this login")
        return self._authenticated(body)

    def refresh(self, refresh_token: str) -> Authenticated:
        return self._authenticated(
            self._token_request({"grant_type": "refresh_token", "refresh_token": refresh_token})
        )

    def logout(self, refresh_token: str) -> None:
        self.http.post(f"{self.internal}/logout", data=self._client({"refresh_token": refresh_token}))

    def verify_bearer(self, access_token: str) -> User:
        """For callers such as Postman. The token must be meant for this API."""
        claims = self._decode(access_token, audience=self.settings.client_id)
        if claims.get("typ") != "Bearer":
            raise LoginRejected("this is not an access token")
        return self._user(claims)

    def _client(self, data: dict) -> dict:
        return data | {"client_id": self.settings.client_id, "client_secret": self.settings.client_secret}

    def _token_request(self, data: dict) -> dict:
        response = self.http.post(f"{self.internal}/token", data=self._client(data))
        if response.status_code != 200:
            raise LoginRejected(response.json().get("error", "token request failed"))
        return response.json()

    def _decode(self, token: str, audience: str | None) -> dict:
        """Check signature, issuer, expiry and, when given, audience."""
        try:
            key = self.keys.get_signing_key_from_jwt(token).key
            return jwt.decode(
                token,
                key,
                algorithms=["RS256"],  # fixed here: never taken from the token
                issuer=self.issuer,
                audience=audience,
                options={"require": ["exp", "iss", "sub"], "verify_aud": audience is not None},
            )
        except jwt.PyJWTError as error:
            raise LoginRejected(f"invalid token: {error}") from error

    def _authenticated(self, body: dict) -> Authenticated:
        # Keycloak does not list the client in this token's audience; check `azp` instead.
        claims = self._decode(body["access_token"], audience=None)
        if claims.get("azp") != self.settings.client_id:
            raise LoginRejected("the token was issued to another client")
        return Authenticated(
            user=self._user(claims),
            tokens=Tokens(body["access_token"], body["refresh_token"]),
            access_expires_at=time.time() + body["expires_in"] - 10,
        )

    def _user(self, claims: dict) -> User:
        return User(
            id=claims["sub"],
            username=claims.get("preferred_username", ""),
            roles=frozenset(claims.get("realm_access", {}).get("roles", [])),
        )
