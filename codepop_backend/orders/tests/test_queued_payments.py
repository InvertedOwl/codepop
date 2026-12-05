"""LLD ProcessQueuedPayments, and RefundPayment's retries and processor confirmation (refund webhook)."""

import json
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from common.models import AuditLog
from common.providers.payments import FakePaymentProvider
from common.sync import node_reconnected
from common.testing import make_store, make_user, make_world
from orders import config, services, tasks
from orders.models import Payment, Refund
from orders.tests.factories import make_working_machine
from users import roles
from users.models import StaffAssignment


@override_settings(STORE_TAX_RATE=0.10, PAYMENT_PROVIDER="fake")
class ProcessQueuedPaymentsTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        make_working_machine(self.store)  # paying needs a store that can make drinks
        self.alice = make_user(self.store, "alice")
        self.now = timezone.now()
        cache.clear()
        FakePaymentProvider.refunds = {}
        self.addCleanup(self.reset_provider)

    @staticmethod
    def reset_provider():
        FakePaymentProvider.outage = False
        FakePaymentProvider.refund_outcome = "succeeded"
        FakePaymentProvider.refunds = {}

    def order(self):
        drink = self.world.drinks["dirty_coke"]
        return services.create_order(
            self.alice, store_id=self.store.id, items=[(drink.id, 1)], start_method="start_button"
        )

    def queued_payment(self, order):
        FakePaymentProvider.outage = True
        payment = services.start_card_payment(self.alice, order.id)["payment"]
        FakePaymentProvider.outage = False
        self.assertEqual(payment.payment_status, Payment.QUEUED)
        return payment

    def paid(self, order):
        payment = services.start_card_payment(self.alice, order.id)["payment"]
        services.simulate_fake_payment(payment.processor_payment_id, "succeed")
        payment.refresh_from_db()
        return payment

    def cancel_with_refund_outcome(self, order, outcome):
        """Cancel a paid order while the processor answers refunds with `outcome`; returns the Refund."""
        self.paid(order)
        FakePaymentProvider.refund_outcome = outcome
        services.update_order(self.alice, order.id, status="canceled")
        FakePaymentProvider.refund_outcome = "succeeded"
        return Refund.objects.get(payment__order_id=order.id)

    def run_job(self, now=None):
        with mock.patch.object(services.notifications, "notify") as notify:
            result = services.process_queued_payments(self.store.id, now=now or self.now)
        return result, notify

    # Step 1: queued payments

    def test_queued_payment_gets_an_intent_and_the_user_is_told(self):
        order = self.order()
        payment = self.queued_payment(order)
        with mock.patch.object(services.events, "order_updated") as updated:
            result, _ = self.run_job()
        payment.refresh_from_db()
        self.assertEqual(result["paymentsStarted"], 1)
        self.assertEqual(payment.payment_status, Payment.PENDING)
        self.assertTrue(payment.processor_payment_id)
        self.assertEqual(payment.created_at, self.now)
        self.assertIn("finish paying", updated.call_args.args[1])

    def test_queued_payment_stays_queued_while_the_processor_is_still_down(self):
        payment = self.queued_payment(self.order())
        FakePaymentProvider.outage = True
        result, _ = self.run_job()
        payment.refresh_from_db()
        self.assertEqual((result["paymentsStarted"], payment.payment_status), (0, Payment.QUEUED))

    def test_queued_payment_of_a_canceled_order_fails_without_charging(self):
        order = self.order()
        payment = self.queued_payment(order)
        services.update_order(self.alice, order.id, status="canceled")
        result, _ = self.run_job()
        payment.refresh_from_db()
        self.assertEqual((result["paymentsStarted"], payment.payment_status), (0, Payment.FAILED))
        self.assertIsNone(payment.processor_payment_id)

    def test_only_this_store_is_processed(self):
        payment = self.queued_payment(self.order())
        services.process_queued_payments(make_store("Other").id, now=self.now)
        payment.refresh_from_db()
        self.assertEqual(payment.payment_status, Payment.QUEUED)

    # Step 2: pending payments whose webhook may have been missed

    def test_old_pending_payment_is_confirmed(self):
        order = self.order()
        payment = services.start_card_payment(self.alice, order.id)["payment"]
        FakePaymentProvider.simulate_customer_action(payment.processor_payment_id, "succeed")  # webhook never came
        result, _ = self.run_job(now=self.now + config.PENDING_PAYMENT_CHECK_AFTER + timedelta(seconds=1))
        payment.refresh_from_db()
        self.assertEqual((result["paymentsConfirmed"], payment.payment_status), (1, Payment.SUCCESSFUL))

    def test_recent_pending_payment_is_left_alone(self):
        payment = services.start_card_payment(self.alice, self.order().id)["payment"]
        FakePaymentProvider.simulate_customer_action(payment.processor_payment_id, "succeed")
        result, _ = self.run_job(now=payment.created_at + timedelta(minutes=1))
        payment.refresh_from_db()
        self.assertEqual((result["paymentsConfirmed"], payment.payment_status), (0, Payment.PENDING))

    def test_pending_payment_still_processing_is_not_counted(self):
        payment = services.start_card_payment(self.alice, self.order().id)["payment"]
        FakePaymentProvider.simulate_customer_action(payment.processor_payment_id, "processing")
        result, _ = self.run_job(now=self.now + timedelta(hours=1))
        payment.refresh_from_db()
        self.assertEqual((result["paymentsConfirmed"], payment.payment_status), (0, Payment.PENDING))

    # Step 3: approved refunds

    def test_refund_that_hit_an_outage_is_completed_on_retry(self):
        order = self.order()
        self.paid(order)
        FakePaymentProvider.outage = True
        services.update_order(self.alice, order.id, status="canceled")
        FakePaymentProvider.outage = False
        refund = Refund.objects.get(payment__order_id=order.id)
        self.assertEqual(refund.status, Refund.APPROVED)
        result, _ = self.run_job()
        refund.refresh_from_db()
        self.assertEqual((result["refundsCompleted"], refund.status), (1, Refund.COMPLETED))

    def test_rejected_refund_is_retried_with_a_new_key(self):
        refund = self.cancel_with_refund_outcome(self.order(), "failed")
        rejected_id = refund.processor_refund_id
        self.assertEqual(refund.status, Refund.APPROVED)
        result, _ = self.run_job()
        refund.refresh_from_db()
        self.assertEqual((result["refundsCompleted"], refund.status), (1, Refund.COMPLETED))
        self.assertNotEqual(refund.processor_refund_id, rejected_id)

    def test_pending_refund_is_checked_not_sent_again(self):
        refund = self.cancel_with_refund_outcome(self.order(), "pending")
        with mock.patch.object(FakePaymentProvider, "create_refund") as create:
            self.run_job()
        create.assert_not_called()
        refund.refresh_from_db()
        self.assertEqual(refund.status, Refund.APPROVED)

        FakePaymentProvider.refunds[refund.processor_refund_id] = "succeeded"
        result, _ = self.run_job(now=self.now + timedelta(hours=3))
        refund.refresh_from_db()
        self.assertEqual((result["refundsCompleted"], refund.status), (1, Refund.COMPLETED))

    def test_retries_wait_longer_each_time(self):
        refund = self.cancel_with_refund_outcome(self.order(), "pending")
        with mock.patch.object(
            FakePaymentProvider, "retrieve_refund", wraps=FakePaymentProvider().retrieve_refund
        ) as r:
            self.run_job(now=self.now)  # try 1, then wait 5 minutes
            self.run_job(now=self.now + timedelta(minutes=4))  # still waiting
            self.assertEqual(r.call_count, 1)
            self.run_job(now=self.now + timedelta(minutes=5))  # try 2, then wait 10 minutes
            self.run_job(now=self.now + timedelta(minutes=14))  # still waiting
            self.assertEqual(r.call_count, 2)
            self.run_job(now=self.now + timedelta(minutes=15))  # try 3
            self.assertEqual(r.call_count, 3)
        refund.refresh_from_db()
        self.assertEqual(refund.status, Refund.APPROVED)

    def test_refund_failing_for_a_day_alerts_managers_once(self):
        manager = make_user(self.store, "boss", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.store).save()
        refund = self.cancel_with_refund_outcome(self.order(), "failed")
        FakePaymentProvider.refund_outcome = "failed"
        later = refund.created_at + config.REFUND_FAILING_ALERT_AFTER

        result, notify = self.run_job(now=later - timedelta(minutes=1))
        self.assertEqual(result["refundsFailing"], [])
        notify.assert_not_called()

        cache.clear()
        result, notify = self.run_job(now=later)
        self.assertEqual(result["refundsFailing"], [refund.id])
        recipients, _, message = notify.call_args.args
        self.assertEqual(list(recipients), [manager])
        self.assertIn("by hand", message)
        self.assertEqual(AuditLog.objects.filter(action="refund_failing", entity_id=refund.id).count(), 1)

        cache.clear()
        result, notify = self.run_job(now=later + timedelta(hours=1))
        self.assertEqual(result["refundsFailing"], [refund.id])  # still reported by the job...
        notify.assert_not_called()  # ...but the managers are told only once
        self.assertEqual(AuditLog.objects.filter(action="refund_failing", entity_id=refund.id).count(), 1)

    def test_one_broken_refund_does_not_stop_the_others(self):
        first = self.cancel_with_refund_outcome(self.order(), "failed")
        second = self.cancel_with_refund_outcome(self.order(), "failed")
        real_send = services._send_refund

        def send(payment, refund):
            if refund.id == first.id:
                raise RuntimeError("boom")
            return real_send(payment, refund)

        with mock.patch.object(services, "_send_refund", side_effect=send):
            result, _ = self.run_job()
        second.refresh_from_db()
        self.assertEqual((result["refundsCompleted"], second.status), (1, Refund.COMPLETED))

    # Scheduling

    def test_runs_every_five_minutes_and_on_reconnect(self):
        self.assertEqual(tasks.PERIODIC_TASKS["orders.process_queued_payments"]["schedule"], 5 * 60)
        with mock.patch.object(tasks.process_queued_payments, "delay") as delay:
            node_reconnected.send(sender=None)
        delay.assert_called_once_with()


@override_settings(STORE_TAX_RATE=0.10, PAYMENT_PROVIDER="fake")
class RefundWebhookTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.store = self.world.store
        make_working_machine(self.store)  # paying needs a store that can make drinks
        self.alice = make_user(self.store, "alice")
        FakePaymentProvider.refunds = {}
        self.addCleanup(setattr, FakePaymentProvider, "refund_outcome", "succeeded")
        drink = self.world.drinks["dirty_coke"]
        order = services.create_order(
            self.alice, store_id=self.store.id, items=[(drink.id, 1)], start_method="start_button"
        )
        payment = services.start_card_payment(self.alice, order.id)["payment"]
        services.simulate_fake_payment(payment.processor_payment_id, "succeed")
        FakePaymentProvider.refund_outcome = "pending"
        services.update_order(self.alice, order.id, status="canceled")
        self.refund = Refund.objects.get()

    def webhook(self, refund_id):
        body = {"type": "refund.updated", "intent_id": "", "refund_id": refund_id}
        return APIClient().post("/api/v1/payments/webhook/", json.dumps(body), content_type="application/json")

    def test_webhook_completes_a_refund_the_processor_finished(self):
        FakePaymentProvider.refunds[self.refund.processor_refund_id] = "succeeded"
        res = self.webhook(self.refund.processor_refund_id)
        self.assertEqual(res.status_code, 200)
        self.refund.refresh_from_db()
        self.assertEqual(self.refund.status, Refund.COMPLETED)
        self.assertIsNotNone(self.refund.completed_at)

    def test_webhook_status_is_never_trusted(self):
        res = self.webhook(self.refund.processor_refund_id)  # the processor still says pending
        self.assertEqual(res.status_code, 200)
        self.refund.refresh_from_db()
        self.assertEqual(self.refund.status, Refund.APPROVED)

    def test_rejected_refund_stays_approved_for_retry(self):
        FakePaymentProvider.refunds[self.refund.processor_refund_id] = "failed"
        self.webhook(self.refund.processor_refund_id)
        self.refund.refresh_from_db()
        self.assertEqual(self.refund.status, Refund.APPROVED)

    def test_unknown_refund_is_acknowledged(self):
        self.assertEqual(self.webhook("re_not_ours").status_code, 200)

    def test_completed_refund_is_returned_unchanged(self):
        FakePaymentProvider.refunds[self.refund.processor_refund_id] = "succeeded"
        services.confirm_processor_refund(self.refund.processor_refund_id)
        completed_at = Refund.objects.get().completed_at
        services.confirm_processor_refund(self.refund.processor_refund_id)
        self.assertEqual(Refund.objects.get().completed_at, completed_at)
