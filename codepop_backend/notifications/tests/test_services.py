from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from common.testing import make_user, make_world
from notifications import services as n


class NotifyContractTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.manager = make_user(self.world.store, "mgr", role="manager")

    def test_notify_accepts_the_contract_arguments(self):
        result = n.notify(
            [self.manager],
            n.LOW_STOCK,
            "Coke runs out in 2 days",
            store=self.world.store,
            ingredients=[self.world.ingredients["coke"]],
        )
        self.assertEqual(result, [])  # stub: no table yet

    def test_machine_alert_kind_only_with_machine_warning(self):
        n.notify([self.manager], n.MACHINE_WARNING, "Service due", alert_kind=n.SERVICE_UPCOMING)
        with self.assertRaises(ValueError):
            n.notify([self.manager], n.LOW_STOCK, "x", alert_kind=n.SERVICE_UPCOMING)
        with self.assertRaises(ValueError):
            n.notify([self.manager], n.MACHINE_WARNING, "x", alert_kind="soon")

    def test_notify_needs_a_known_type_a_message_and_someone_to_read_it(self):
        for args in ([[self.manager], "gossip", "x"], [[self.manager], n.OTHER, ""], [[], n.OTHER, "x"]):
            with self.subTest(args=args), self.assertRaises(ValueError):
                n.notify(*args)

    def test_repeat_checks_report_nothing_sent_yet(self):
        since = timezone.now() - timedelta(days=1)
        self.assertFalse(
            n.recently_notified(self.manager, n.MACHINE_WARNING, since=since, alert_kind=n.SERVICE_OVERDUE)
        )
        self.assertEqual(n.already_reported_ingredients(self.world.store, [1, 2], since=since), set())
