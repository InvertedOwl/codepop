"""Email adapter. Django's EMAIL_BACKEND is the provider: console in development, locmem in tests,
SMTP on a real server. Services call `send_email`, never `django.core.mail` directly.

Owned by Accounts (Dev B) after Phase 0 (SendConfirmationEmail).
"""

from django.conf import settings
from django.core.mail import send_mail

from common.errors import ProviderUnavailable


def send_email(to: str, subject: str, body: str) -> None:
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [to], fail_silently=False)
    except OSError as exc:  # SMTP down or unreachable
        raise ProviderUnavailable("We couldn't send the email. Please try again later.", code="email_failed") from exc
