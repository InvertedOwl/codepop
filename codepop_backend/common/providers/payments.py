"""Payment processor adapter (LLD Payment service; Stripe in production).

    get_payment_provider() -> FakePaymentProvider | StripePaymentProvider

Chosen by settings.PAYMENT_PROVIDER ("fake" or "stripe"). Amounts are integer
cents. Every create call takes an idempotency key so a retried request can never
charge or refund twice (LLD: the Payment/Refund id is the idempotency key).
"""

import secrets
from dataclasses import dataclass, field

from django.conf import settings
from django.db import transaction

from common.errors import InvalidInput, ProviderUnavailable


@dataclass
class IntentInfo:
    id: str
    status: str  # Stripe vocabulary: requires_payment_method | processing | succeeded | canceled
    amount_cents: int
    currency: str
    metadata: dict = field(default_factory=dict)
    client_secret: str | None = None


@dataclass
class RefundInfo:
    id: str
    status: str  # succeeded | pending | failed


class PaymentProvider:
    name = "base"

    def create_intent(self, *, amount_cents, currency, metadata, idempotency_key) -> IntentInfo:
        raise NotImplementedError

    def retrieve_intent(self, intent_id) -> IntentInfo:
        raise NotImplementedError

    def create_refund(self, *, intent_id, amount_cents, idempotency_key) -> RefundInfo:
        raise NotImplementedError

    def retrieve_refund(self, refund_id) -> RefundInfo:
        raise NotImplementedError

    def parse_webhook(self, payload: bytes, signature: str) -> dict:
        """Verify a webhook and return {"type": ..., "intent_id": ...}.

        Refund events also carry "refund_id"; their `intent_id` is the refunded PaymentIntent.
        """
        raise NotImplementedError


class FakePaymentProvider(PaymentProvider):
    """Offline stand-in for Stripe. State lives in the devFakePaymentIntent table.

    The app (or a test) decides the outcome with `simulate_customer_action()`,
    the way a customer would succeed or fail on Stripe's checkout sheet.
    `outage = True` makes every call behave like Stripe is unreachable. `refund_outcome` is the status
    new refunds get ("succeeded", or "pending"/"failed" to test retries); `refunds` maps refund id to
    status, and a test may change it to play the processor finishing a pending refund.
    """

    name = "fake"
    outage = False
    refund_outcome = "succeeded"
    refunds = {}

    def _check_outage(self):
        if self.outage:
            raise ProviderUnavailable("The payment service can't be reached right now.")

    def create_intent(self, *, amount_cents, currency, metadata, idempotency_key):
        from common.models import FakePaymentIntent

        self._check_outage()
        intent, _ = FakePaymentIntent.objects.get_or_create(
            idempotency_key=idempotency_key,
            defaults={
                "id": "fake_pi_" + secrets.token_hex(12),
                "amount_cents": amount_cents,
                "currency": currency,
                "metadata": metadata,
            },
        )
        return self._info(intent)

    def retrieve_intent(self, intent_id):
        from common.models import FakePaymentIntent

        self._check_outage()
        try:
            return self._info(FakePaymentIntent.objects.get(id=intent_id))
        except FakePaymentIntent.DoesNotExist as exc:
            raise InvalidInput("Unknown payment.", code="payment_not_found") from exc

    def create_refund(self, *, intent_id, amount_cents, idempotency_key):
        from common.models import FakePaymentIntent

        self._check_outage()
        refund_id = "fake_re_" + str(idempotency_key).replace("-", "").replace(":", "_")
        if refund_id in self.refunds:  # same idempotency key, same answer (as Stripe)
            return RefundInfo(id=refund_id, status=self.refunds[refund_id])
        status = self.refund_outcome
        with transaction.atomic():
            intent = FakePaymentIntent.objects.select_for_update().get(id=intent_id)
            if intent.refunded_cents + amount_cents > intent.amount_cents:
                status = "failed"
            elif status != "failed":
                intent.refunded_cents += amount_cents
                intent.save(update_fields=["refunded_cents"])
        self.refunds[refund_id] = status
        return RefundInfo(id=refund_id, status=status)

    def retrieve_refund(self, refund_id):
        self._check_outage()
        if refund_id not in self.refunds:
            raise InvalidInput("Unknown refund.", code="refund_not_found")
        return RefundInfo(id=refund_id, status=self.refunds[refund_id])

    def parse_webhook(self, payload, signature):
        import json

        body = json.loads(payload or b"{}")
        event = {"type": body.get("type", ""), "intent_id": body.get("intent_id", "")}
        if body.get("refund_id"):
            event["refund_id"] = body["refund_id"]
        return event

    @staticmethod
    def simulate_customer_action(intent_id, outcome: str) -> IntentInfo:
        """Dev/test only: what Stripe's checkout sheet does when the customer pays.

        outcome: "succeed" | "decline" | "processing"
        """
        from common.models import FakePaymentIntent

        status = {"succeed": "succeeded", "decline": "requires_payment_method", "processing": "processing"}[outcome]
        intent = FakePaymentIntent.objects.get(id=intent_id)
        if intent.status != "succeeded":  # a succeeded payment can't be undone
            intent.status = status
            intent.save(update_fields=["status"])
        return FakePaymentProvider._info(intent)

    @staticmethod
    def _info(intent):
        return IntentInfo(
            id=intent.id,
            status=intent.status,
            amount_cents=intent.amount_cents,
            currency=intent.currency,
            metadata=intent.metadata,
            client_secret=f"{intent.id}_secret_fake",
        )


class StripePaymentProvider(PaymentProvider):
    """Real Stripe adapter. Use TEST-mode keys only (sk_test_...)."""

    name = "stripe"

    def __init__(self):
        import stripe

        if not settings.STRIPE_SECRET_KEY:
            raise ProviderUnavailable("Stripe is selected but STRIPE_SECRET_KEY is not set.")
        self.stripe = stripe
        self.client = stripe.StripeClient(settings.STRIPE_SECRET_KEY)

    def _call(self, fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (self.stripe.APIConnectionError, self.stripe.RateLimitError) as exc:
            raise ProviderUnavailable("The payment service can't be reached right now.") from exc

    @staticmethod
    def _info(pi):
        return IntentInfo(
            id=pi.id,
            status=pi.status,
            amount_cents=pi.amount,
            currency=pi.currency,
            metadata=pi.metadata.to_dict() if pi.metadata else {},
            client_secret=getattr(pi, "client_secret", None),
        )

    def create_intent(self, *, amount_cents, currency, metadata, idempotency_key):
        pi = self._call(
            self.client.v1.payment_intents.create,
            params={
                "amount": amount_cents,
                "currency": currency,
                "metadata": metadata,
                "automatic_payment_methods": {"enabled": True},
            },
            options={"idempotency_key": str(idempotency_key)},
        )
        return self._info(pi)

    def retrieve_intent(self, intent_id):
        return self._info(self._call(self.client.v1.payment_intents.retrieve, intent_id))

    def create_refund(self, *, intent_id, amount_cents, idempotency_key):
        refund = self._call(
            self.client.v1.refunds.create,
            params={"payment_intent": intent_id, "amount": amount_cents},
            options={"idempotency_key": str(idempotency_key)},
        )
        return RefundInfo(id=refund.id, status=refund.status)

    def retrieve_refund(self, refund_id):
        refund = self._call(self.client.v1.refunds.retrieve, refund_id)
        return RefundInfo(id=refund.id, status=refund.status)

    def parse_webhook(self, payload, signature):
        try:
            event = self.stripe.Webhook.construct_event(payload, signature, settings.STRIPE_WEBHOOK_SECRET)
        except (ValueError, self.stripe.SignatureVerificationError) as exc:
            raise InvalidInput("Webhook signature invalid.", code="webhook_signature_invalid") from exc
        obj = event["data"]["object"]
        if getattr(obj, "object", "") == "refund":
            return {"type": event["type"], "intent_id": getattr(obj, "payment_intent", "") or "", "refund_id": obj.id}
        return {"type": event["type"], "intent_id": getattr(obj, "id", "")}


_fake = FakePaymentProvider()


def get_payment_provider() -> PaymentProvider:
    if settings.PAYMENT_PROVIDER == "stripe":
        return StripePaymentProvider()
    if settings.PAYMENT_PROVIDER == "fake":
        return _fake
    raise ValueError(f"Unknown PAYMENT_PROVIDER {settings.PAYMENT_PROVIDER!r}")
