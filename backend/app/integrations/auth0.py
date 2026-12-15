"""Validate Auth0 API access tokens against a configured tenant."""

from dataclasses import dataclass
from hashlib import sha256
import re

import jwt

from app.core.config import Settings
from app.core.security import InvalidCredentials


class IdentityUnavailable(Exception):
    """The provider signing keys could not be retrieved."""


@dataclass(frozen=True)
class VerifiedIdentity:
    issuer: str
    subject: str
    expiry: int
    digest: str


class Auth0Adapter:
    def __init__(self, settings: Settings):
        self.issuer = settings.auth0_issuer
        self.audience = settings.auth0_audience
        self.keys = jwt.PyJWKClient(self.issuer + ".well-known/jwks.json", timeout=5)

    def verify(self, token: str) -> VerifiedIdentity:
        if len(token) > 16384 or not token.isascii():
            raise InvalidCredentials
        try:
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            if header.get("alg") != "RS256" or not isinstance(kid, str) or not 1 <= len(kid) <= 256:
                raise InvalidCredentials
            key = self.keys.get_signing_key(kid)
            claims = jwt.decode(
                token, key.key, algorithms=["RS256"], issuer=self.issuer, audience=self.audience,
                options={"require": ["exp", "iat", "sub", "scope"]},
            )
        except jwt.exceptions.PyJWKClientConnectionError as exc:
            raise IdentityUnavailable from exc
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError, RecursionError) as exc:
            raise InvalidCredentials from exc

        subject = claims["sub"]
        scope = claims["scope"]
        if (
            not isinstance(subject, str) or not re.fullmatch(r"[!-~]{1,255}", subject)
            or subject.endswith("@clients") or claims.get("gty") == "client-credentials"
            or not isinstance(scope, str) or "worker:access" not in scope.split()
            or type(claims["exp"]) is not int or claims["exp"] >= 2**63
        ):
            raise InvalidCredentials
        # Fingerprint only the verified signing input, independent of signature encoding.
        digest = sha256(token.rsplit(".", 1)[0].encode("ascii")).hexdigest()
        return VerifiedIdentity(self.issuer, subject, claims["exp"], digest)
