"""Login tokens (LLD AuthenticateUser / EndSession).

A login token is a signed JWT with a random `jti`. Every request checks:
  - the account is not deleted or frozen          (userTable.deletedAt / isFrozen)
  - the token was issued after tokensValidAfter    (revoke all of a user's tokens at once)
  - the token's jti is not in revokedToken         (signed out with EndSession)
  - the current account agreement was accepted     (except on the agreement and sign-out endpoints)
"""

import uuid
from datetime import UTC, datetime

from rest_framework import exceptions
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import AccessToken

from .models import RevokedToken, User

# Endpoints a user may call before accepting the current account agreement.
AGREEMENT_EXEMPT_PATHS = ("/api/v1/auth/agreement/", "/api/v1/auth/logout/")


class AuthFailed(exceptions.AuthenticationFailed):
    def __init__(self, message, code):
        super().__init__(message, code=code)


class AgreementRequired(exceptions.PermissionDenied):
    default_detail = "Please accept the current account agreement to continue."
    default_code = "agreement_required"


def issue_login_token(user: User) -> AccessToken:
    token = AccessToken.for_user(user)
    token["jti"] = str(uuid.uuid4())
    token["iat"] = int(datetime.now(UTC).timestamp())
    token["role"] = user.role
    return token


class CodePopJWTAuthentication(JWTAuthentication):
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
