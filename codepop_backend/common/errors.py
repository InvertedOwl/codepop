"""One error shape for the whole API.

Services raise ServiceError subclasses with a stable `code`; views never build
error responses by hand. Every error response looks like:

    {"error": {"code": "store_closed", "message": "That store is closed now.", "details": {...}}}

The `message` is written for the person using the app (Requirements: clear,
informative error messages). The `code` is for the app's logic.
"""

from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ServiceError(Exception):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid_request"

    def __init__(self, message, code=None, details=None):
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.details = details or {}


class InvalidInput(ServiceError):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid_input"


class NotFound(ServiceError):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "not_found"


class NotPermitted(ServiceError):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "not_permitted"


class Conflict(ServiceError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"


class ProviderUnavailable(ServiceError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "provider_unavailable"


def _body(code, message, details=None):
    return {"error": {"code": code, "message": message, "details": details or {}}}


def api_exception_handler(exc, context):
    if isinstance(exc, ServiceError):
        return Response(_body(exc.code, exc.message, exc.details), status=exc.status_code)

    response = exception_handler(exc, context)
    if response is None:
        return None  # unexpected error: Django returns a 500 and logs it

    if isinstance(exc, ValidationError):
        response.data = _body("invalid_input", "Some fields are missing or invalid.", response.data)
    elif isinstance(exc, APIException):
        codes = exc.get_codes()
        code = codes if isinstance(codes, str) else "error"
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        response.data = _body(code, detail)
    return response
