"""Test data for the notifications app (common/testing.py is frozen)."""

from common.testing import make_user
from notifications.models import Notification, PushDevice
from orders import services as orders_services
from users import roles
from users.models import StaffAssignment


def make_staff(store, username="manny", role=roles.MANAGER):
    user = make_user(store, username, role=role)
    StaffAssignment(user=user, store=store).save()
    return user


def make_order(user, store, drink):
    return orders_services.create_order(user, store_id=store.id, items=[(drink.id, 1)], start_method="start_button")


def make_notification(user=None, *, type="other", message="Hello", **extra):
    notification = Notification(user=user, type=type, message=message, **extra)
    notification.save()
    return notification


def make_device(user, token="token-1", platform="android"):
    device = PushDevice(user=user, device_token=token, platform=platform)
    device.save()
    return device
