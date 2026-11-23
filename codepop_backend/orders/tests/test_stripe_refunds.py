"""The Stripe adapter's refund calls, with Stripe objects built locally (no network, no API keys)."""

from unittest import mock

import stripe
from django.test import SimpleTestCase, override_settings

from common.providers.payments import StripePaymentProvider


def make_refund(status="succeeded"):
    return stripe.Refund.construct_from(
        {"id": "re_test_1", "object": "refund", "status": status, "payment_intent": "pi_test_123"}, "sk_test_dummy"
    )


@override_settings(STRIPE_SECRET_KEY="sk_test_dummy", STRIPE_WEBHOOK_SECRET="whsec_dummy")
class StripeRefundTests(SimpleTestCase):
    def setUp(self):
        self.provider = StripePaymentProvider()

    def test_parse_webhook_reads_refund_and_intent_ids(self):
        event = stripe.Event.construct_from(
            {"id": "evt_1", "object": "event", "type": "refund.updated", "data": {"object": make_refund()}},
            "sk_test_dummy",
        )
        with mock.patch.object(stripe.Webhook, "construct_event", return_value=event):
            result = self.provider.parse_webhook(b"{}", "t=1,v1=fake")
        self.assertEqual(result, {"type": "refund.updated", "intent_id": "pi_test_123", "refund_id": "re_test_1"})

    def test_retrieve_refund_reads_status(self):
        with mock.patch.object(self.provider.client.v1.refunds, "retrieve", return_value=make_refund("pending")):
            info = self.provider.retrieve_refund("re_test_1")
        self.assertEqual((info.id, info.status), ("re_test_1", "pending"))
