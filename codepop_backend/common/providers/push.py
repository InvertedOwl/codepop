"""Push notification adapter (LLD: Firebase Cloud Messaging). Owned by Dev F after Phase 0.

    get_push_provider() -> FakePushProvider | FcmPushProvider     (settings.PUSH_PROVIDER)
    provider.send(device_tokens, title, body, data=None) -> PushResult

Called only from the Celery worker, so a slow push never delays a request (LLD System performance).
"""

from dataclasses import dataclass, field

from django.conf import settings


@dataclass
class PushResult:
    sent: int = 0
    invalid_tokens: list = field(default_factory=list)  # tokens FCM rejected; remove those pushDevice rows


class PushProvider:
    name = "base"

    def send(self, device_tokens, title: str, body: str, data: dict | None = None) -> PushResult:
        raise NotImplementedError


class FakePushProvider(PushProvider):
    """Offline stand-in: records each push in `outbox` instead of sending it."""

    name = "fake"
    outbox: list = []

    def send(self, device_tokens, title, body, data=None):
        tokens = list(device_tokens)
        for token in tokens:
            self.outbox.append({"token": token, "title": title, "body": body, "data": data or {}})
        return PushResult(sent=len(tokens))


class FcmPushProvider(PushProvider):
    name = "fcm"

    def send(self, device_tokens, title, body, data=None):
        # TODO(Sprint 2, Dev F): firebase-admin messaging, credentials from FCM_CREDENTIALS_FILE.
        raise NotImplementedError("FCM push is not set up yet. Use PUSH_PROVIDER=fake.")


def get_push_provider() -> PushProvider:
    providers = {"fake": FakePushProvider, "fcm": FcmPushProvider}
    if settings.PUSH_PROVIDER not in providers:
        raise ValueError(f"Unknown PUSH_PROVIDER {settings.PUSH_PROVIDER!r}.")
    return providers[settings.PUSH_PROVIDER]()
