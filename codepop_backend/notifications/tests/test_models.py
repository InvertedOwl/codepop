"""Database rules for notification, notificationIngredient and pushDevice."""

from django.db import IntegrityError, transaction
from django.test import TestCase

from common.testing import make_user, make_world
from notifications.models import NotificationIngredient
from notifications.tests.factories import make_device, make_notification, make_order


class NotificationModelTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.alice = make_user(self.world.store)

    def test_a_user_notification_saves_unread(self):
        notification = make_notification(self.alice)
        self.assertFalse(notification.is_read)

    def test_a_guest_notification_needs_an_order(self):
        order = make_order(None, self.world.store, self.world.drinks["dirty_coke"])
        make_notification(None, order=order, type="order_update")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_notification(None)

    def test_bad_type_or_alert_kind_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_notification(self.alice, type="gossip")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_notification(self.alice, type="machine_warning", alert_kind="soon")

    def test_alert_kind_only_on_machine_warnings(self):
        make_notification(self.alice, type="machine_warning", alert_kind="service_overdue")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_notification(self.alice, type="low_stock", alert_kind="service_overdue")

    def test_each_ingredient_is_listed_once(self):
        notification = make_notification(self.alice, type="low_stock")
        coke = self.world.ingredients["coke"]
        NotificationIngredient(notification=notification, ingredient=coke).save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            NotificationIngredient(notification=notification, ingredient=coke).save()

    def test_ingredients_are_deleted_with_their_notification(self):
        notification = make_notification(self.alice, type="low_stock")
        NotificationIngredient(notification=notification, ingredient=self.world.ingredients["coke"]).save()
        notification.delete()
        self.assertFalse(NotificationIngredient.objects.exists())


class PushDeviceModelTests(TestCase):
    def setUp(self):
        self.alice = make_user(make_world().store)

    def test_a_token_belongs_to_one_device(self):
        make_device(self.alice, "abc")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_device(self.alice, "abc", "ios")

    def test_bad_platform_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_device(self.alice, "abc", "windows")
