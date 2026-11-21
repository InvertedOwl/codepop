"""The users app's seed steps."""

import io

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase

from users import keys
from users.models import Node


class SeedNodeKeyTests(TestCase):
    """Seeding writes this node's real public key (LLD: the node creates its own key pair during setup)."""

    def seed(self):
        call_command("seed", verbosity=0, stdout=io.StringIO())

    def test_this_node_gets_its_real_public_key(self):
        self.seed()
        node = Node.objects.get(id=settings.NODE_ID)
        self.assertEqual(node.public_key, keys.public_key_pem())
        self.assertTrue(keys.verify(node.id, b"batch", keys.sign(b"batch")))

    def test_an_existing_placeholder_is_replaced_and_a_real_key_is_kept(self):
        self.seed()
        node = Node.objects.get(id=settings.NODE_ID)
        node.public_key = "dev-placeholder-key"
        node.save()
        self.seed()
        node.refresh_from_db()
        self.assertEqual(node.public_key, keys.public_key_pem())
        other = Node.objects.exclude(id=settings.NODE_ID).first()
        self.assertEqual(other.public_key, "dev-placeholder-key")  # only this node's key is known here
