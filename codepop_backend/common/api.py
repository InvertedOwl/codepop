"""Small helpers shared by every module's views."""

import decimal

from rest_framework.renderers import JSONRenderer
from rest_framework.utils.encoders import JSONEncoder


def caller_of(request):
    """The signed-in user, or None for a general (guest) user."""
    user = getattr(request, "user", None)
    return user if user is not None and user.is_authenticated else None


def bearer_token(request):
    """The validated login token for this request (set by CodePopJWTAuthentication)."""
    return getattr(request, "auth", None)


class MoneyAsStringEncoder(JSONEncoder):
    """Decimals (money, quantities) are sent as strings like "3.50", never floats."""

    def default(self, obj):
        if isinstance(obj, decimal.Decimal):
            return str(obj)
        return super().default(obj)


class CodePopJSONRenderer(JSONRenderer):
    encoder_class = MoneyAsStringEncoder


def valid(serializer_class, request, data=None):
    """Validate request data (or `data`) with a serializer; raises a 400 with field errors."""
    serializer = serializer_class(data=request.data if data is None else data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data
