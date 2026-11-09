"""Regression tests for the real Stripe adapter (stripe-python 16).

Stripe objects are built locally with construct_from, so these tests need
no network and no API keys.
"""

from unittest import mock

import stripe
from django.test import SimpleTestCase, override_settings

from common.providers.payments import StripePaymentProvider


def make_intent(metadata):
    return stripe.PaymentIntent.construct_from(
        {
            "id": "pi_test_123",
            "object": "payment_intent",
            "status": "requires_payment_method",
            "amount": 350,
            "currency": "usd",
            "metadata": metadata,
            "client_secret": "pi_test_123_secret",
        },
        "sk_test_dummy",
    )


@override_settings(STRIPE_SECRET_KEY="sk_test_dummy", STRIPE_WEBHOOK_SECRET="whsec_dummy")
class StripeProviderTests(SimpleTestCase):
    def setUp(self):
        self.provider = StripePaymentProvider()

    def test_info_reads_metadata_from_stripe_object(self):
        info = self.provider._info(make_intent({"orderId": "order-1"}))
        self.assertEqual(info.id, "pi_test_123")
        self.assertEqual(info.amount_cents, 350)
        self.assertEqual(info.metadata, {"orderId": "order-1"})

    def test_info_handles_missing_metadata(self):
        info = self.provider._info(make_intent(None))
        self.assertEqual(info.metadata, {})

    def test_parse_webhook_reads_intent_id(self):
        event = stripe.Event.construct_from(
            {
                "id": "evt_test_1",
                "object": "event",
                "type": "payment_intent.succeeded",
                "data": {"object": {"id": "pi_test_123", "object": "payment_intent"}},
            },
            "sk_test_dummy",
        )
        with mock.patch.object(stripe.Webhook, "construct_event", return_value=event):
            result = self.provider.parse_webhook(b"{}", "t=1,v1=fake")
        self.assertEqual(result, {"type": "payment_intent.succeeded", "intent_id": "pi_test_123"})
