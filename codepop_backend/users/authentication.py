"""Login tokens (LLD AuthenticateUser / EndSession).

A login token is a JWT with a random `jti`, signed by the node that issued it. Every request checks:
  - the signature, with the public key of the node named in `kid` (not revoked)
  - the account is not deleted or frozen          (userTable.deletedAt / isFrozen)
  - the token was issued after tokensValidAfter    (revoke all of a user's tokens at once)
  - the token's jti is not in revokedToken         (signed out with EndSession)
  - the current account agreement was accepted     (except on the agreement and sign-out endpoints)
"""

import uuid
from datetime import UTC, datetime

import jwt
from django.conf import settings
from rest_framework import exceptions
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.settings import api_settings

from . import keys
from .models import RevokedToken, User

# LLD node table: a login token is signed with the issuing node's private key, and its `kid` is that node's id,
# so any node can check it with the node's publicKey. SIMPLE_JWT's ALGORITHM and SIGNING_KEY are not used.
TOKEN_ALGORITHM = "EdDSA"
REQUIRED_CLAIMS = ["exp", "iat", "jti", "user_id"]

# Endpoints a user may call before accepting the current account agreement.
AGREEMENT_EXEMPT_PATHS = ("/api/v1/auth/agreement/", "/api/v1/auth/logout/")


class AuthFailed(exceptions.AuthenticationFailed):
    def __init__(self, message, code):
        super().__init__(message, code=code)


class AgreementRequired(exceptions.PermissionDenied):
    default_detail = "Please accept the current account agreement to continue."
    default_code = "agreement_required"


def issue_login_token(user: User) -> str:
    """A login token for `user`, signed by this node (kid = settings.NODE_ID)."""
    issued_at = int(datetime.now(UTC).timestamp())
    claims = {
        "token_type": "access",
        "user_id": str(user.id),
        "jti": uuid.uuid4().hex,
        "iat": issued_at,
        "exp": issued_at + int(api_settings.ACCESS_TOKEN_LIFETIME.total_seconds()),
        "role": user.role,
    }
    return jwt.encode(claims, keys.private_key(), algorithm=TOKEN_ALGORITHM, headers={"kid": str(settings.NODE_ID)})


def read_login_token(raw_token) -> dict:
    """The claims of a login token whose signature matches the public key of the node named in its `kid`.
    Unknown, revoked, or replaced keys, other algorithms, and expired tokens are all refused."""
    invalid = AuthFailed("Please sign in again.", "token_invalid")
    try:
        header = jwt.get_unverified_header(raw_token)
    except jwt.InvalidTokenError as exc:
        raise invalid from exc
    if header.get("alg") != TOKEN_ALGORITHM or not header.get("kid"):
        raise invalid
    public_key = keys.public_key_for(header["kid"])
    if public_key is None:
        raise invalid
    try:
        claims = jwt.decode(raw_token, public_key, algorithms=[TOKEN_ALGORITHM], options={"require": REQUIRED_CLAIMS})
    except jwt.InvalidTokenError as exc:
        raise invalid from exc
    if claims.get("token_type") != "access":
        raise invalid
    return claims


class CodePopJWTAuthentication(JWTAuthentication):
    def get_validated_token(self, raw_token):
        return read_login_token(raw_token)

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None  # no token: the request is a general (guest) user
        user, token = result
        if user.agreement_required and not request.path.startswith(AGREEMENT_EXEMPT_PATHS):
            raise AgreementRequired()
        return user, token

    def get_user(self, validated_token):
        try:
            user = User.objects.get(id=validated_token["user_id"])
        except (User.DoesNotExist, KeyError, ValueError) as exc:
            raise AuthFailed("Please sign in again.", "token_invalid") from exc

        if user.deleted_at is not None:
            raise AuthFailed("This account has been deleted.", "account_deleted")
        if user.is_frozen:
            raise AuthFailed("This account is frozen. Contact CodePop support.", "account_frozen")

        issued_at = datetime.fromtimestamp(int(validated_token.get("iat", 0)), UTC)
        if issued_at < user.tokens_valid_after.replace(microsecond=0):
            raise AuthFailed("Your session has ended. Please sign in again.", "token_revoked")
        if RevokedToken.objects.filter(token_id=validated_token.get("jti")).exists():
            raise AuthFailed("Your session has ended. Please sign in again.", "token_revoked")
        return user
