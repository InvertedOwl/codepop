"""Tells drf-spectacular (API docs at /api/docs/) how login tokens are sent."""

from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class CodePopJWTScheme(SimpleJWTScheme):
    target_class = "users.authentication.CodePopJWTAuthentication"
    name = "jwtAuth"
