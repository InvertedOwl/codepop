"""The job-queue check that keeps requests from stalling while Redis is down."""

import time
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from chatbot import services as chatbot_services
from chatbot.models import SupportTicket
from chatbot.tests.factories import make_message, make_ticket
from common.testing import make_user, make_world
from notifications import queue
from notifications import services as n

NO_BROKER = {"CELERY_TASK_ALWAYS_EAGER": False, "CELERY_BROKER_URL": "redis://127.0.0.1:1/0"}


class JobQueueReachableTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_inline_jobs_need_no_broker(self):
        self.assertTrue(queue.job_queue_reachable())  # tests run jobs inline

    @override_settings(**NO_BROKER)
    def test_a_down_broker_is_detected_quickly_and_remembered(self):
        started = time.monotonic()
        self.assertFalse(queue.job_queue_reachable())
        self.assertLess(time.monotonic() - started, 2)
        with mock.patch("notifications.queue.socket.create_connection") as connect:
            self.assertFalse(queue.job_queue_reachable())  # cached
        connect.assert_not_called()

    @override_settings(**NO_BROKER)
    def test_push_is_skipped_when_the_broker_is_down(self):
        with mock.patch("notifications.tasks.send_push.delay") as delay:
            self.assertFalse(n._queue_push(["abc"]))
        delay.assert_not_called()

    @override_settings(**NO_BROKER)
    def test_a_chat_reply_is_made_inline_when_the_broker_is_down(self):
        world = make_world()
        ticket = make_ticket(user=make_user(world.store), store=world.store, type=SupportTicket.OTHER)
        sent = make_message(ticket, "Hello")
        with mock.patch("chatbot.tasks.generate_chat_reply.delay") as delay:
            chatbot_services._queue_reply(ticket.id, sent.id, None)
        delay.assert_not_called()
        self.assertTrue(ticket.messages.filter(sender="ai").exists())
