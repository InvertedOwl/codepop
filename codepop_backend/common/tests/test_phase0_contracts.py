"""Phase 0 contracts in `common`: scheduling, sync, providers, seeding, the Celery app."""

from django.core import mail
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings

from common.providers.ai import FAKE_REPLY, get_ai_provider
from common.providers.email import send_email
from common.providers.push import FakePushProvider, get_push_provider
from common.scheduling import collect_periodic_tasks, merge_schedules
from common.seeding import collect_seed_steps
from common.sync import FanOutResult, delete_synced, known_store_fan_out, node_reconnected
from common.testing import make_world
from users.models import FavoriteDrink, User


class SchedulingTests(SimpleTestCase):
    def test_apps_declare_no_jobs_yet(self):
        self.assertEqual(collect_periodic_tasks(), {})

    def test_merge_accepts_an_app_s_own_jobs(self):
        entry = {"task": "orders.tasks.process_queued_payments", "schedule": 300}
        self.assertEqual(
            merge_schedules({"orders": {"orders.process_queued_payments": entry}}),
            {"orders.process_queued_payments": entry},
        )

    def test_merge_rejects_mistakes(self):
        bad = [
            {"orders": {"payments": {"task": "orders.tasks.x", "schedule": 1}}},  # key without app prefix
            {"orders": {"orders.x": {"task": "orders.tasks.x"}}},  # no schedule
            {"orders": {"orders.x": {"task": "catalog.tasks.x", "schedule": 1}}},  # another app's task
        ]
        for case in bad:
            with self.subTest(case=case), self.assertRaises(ImproperlyConfigured):
                merge_schedules(case)

    def test_celery_app_installs_the_collected_schedule(self):
        from codepop_backend.celery import app, install_periodic_tasks

        install_periodic_tasks(app)
        self.assertEqual(app.conf.beat_schedule, {})


class SeedStepTests(SimpleTestCase):
    def test_steps_run_in_reserved_order(self):
        steps = [(order, app, step.__name__) for order, app, step in collect_seed_steps()]
        self.assertEqual(
            steps, [(10, "users", "seed_locations"), (20, "catalog", "seed_catalog"), (30, "users", "seed_accounts")]
        )


class SyncContractTests(TestCase):
    def test_delete_synced_deletes_the_row(self):
        world = make_world()
        user = User.objects.create_user(
            "bob", "Sup3r-Secret-pass!", name="Bob", email="bob@example.com", home_store=world.store
        )
        fav = FavoriteDrink(user=user, drink=world.drinks["dirty_coke"])
        fav.save()
        delete_synced(fav)
        self.assertFalse(FavoriteDrink.objects.filter(user=user).exists())

    def test_fan_out_asks_this_node_for_now(self):
        world = make_world()
        result = known_store_fan_out(None, lambda store_id: [store_id])
        self.assertEqual(result, FanOutResult(items=[world.store.id], unreachable_store_ids=[]))

    def test_reconnect_signal_can_be_received(self):
        seen = []

        def receiver(sender, **kwargs):
            seen.append(sender)

        node_reconnected.connect(receiver)
        try:
            node_reconnected.send(sender="test")
        finally:
            node_reconnected.disconnect(receiver)
        self.assertEqual(seen, ["test"])


class ProviderTests(SimpleTestCase):
    def test_fake_push_records_instead_of_sending(self):
        FakePushProvider.outbox.clear()
        result = get_push_provider().send(["token-1", "token-2"], "Order ready", "Cooler 3")
        self.assertEqual(result.sent, 2)
        self.assertEqual([p["token"] for p in FakePushProvider.outbox], ["token-1", "token-2"])

    def test_fake_ai_gives_a_fixed_reply(self):
        self.assertEqual(get_ai_provider().reply([{"sender": "user", "message": "My drink was flat"}]), FAKE_REPLY)

    @override_settings(PUSH_PROVIDER="pigeon", AI_PROVIDER="oracle")
    def test_unknown_providers_fail_loudly(self):
        with self.assertRaises(ValueError):
            get_push_provider()
        with self.assertRaises(ValueError):
            get_ai_provider()

    def test_email_goes_through_django_s_backend(self):
        send_email("alice@example.com", "Confirm your email", "Click the link")
        self.assertEqual(mail.outbox[-1].to, ["alice@example.com"])
