"""Sprint 2 week 2 sync engine: routing, sending, receiving, held changes, relays, fan-out
(LLD Conventions, syncOutbox / syncPeerState, Store-to-store sync, Offline stores)."""

import base64
import io
import json
import threading
import time
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from django.conf import settings
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone

from catalog.models import Drink, Shipment
from common import sync_engine
from common.clock import clock
from common.models import SyncHeldChange, SyncOutbox, SyncPeerState
from common.outbox import CREATE, DELETE, UPDATE, canonical_bytes, payload_for, record_changes
from common.sync import (
    FanOutResult,
    fan_out_query,
    is_tombstoned,
    known_store_fan_out,
    known_store_ids,
    node_reconnected,
)
from common.sync_config import peers, resolve_node, this_node
from common.sync_transport import PeerBusy, PeerUnreachable, signing_bytes, verify_request
from common.testing import make_store, make_user, make_world
from users import roles
from users.models import FavoriteDrink, Node, Region, StaffAssignment, SupplyHub, User


class OtherNode:
    """A store node elsewhere, with its own key pair, that can sign changes and requests."""

    def __init__(self, name, region=None):
        self.store = make_store(name, region)
        self.node = Node.objects.get(store=self.store)
        self.private_key = Ed25519PrivateKey.generate()
        pem = self.private_key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        Node.objects.filter(id=self.node.id).update(public_key=pem.decode())
        self.id = str(self.node.id)

    def sign(self, data: bytes) -> str:
        return base64.urlsafe_b64encode(self.private_key.sign(data)).decode()

    def change(self, obj_or_type, entity_id=None, operation=UPDATE, payload=None, version=None):
        """A change made on this node, signed like syncOutbox rows are."""
        if isinstance(obj_or_type, str):
            entity_type = obj_or_type
        else:
            entity_type, entity_id = obj_or_type._meta.db_table, obj_or_type.pk
            if payload is None:
                payload = payload_for(obj_or_type)
        version = version if version is not None else clock.now()
        if payload is not None and operation != DELETE:
            payload = {**payload, "version": version, "origin_node_id": self.id}
        if operation == DELETE:
            payload = {"id": str(entity_id)}
        body = canonical_bytes(entity_type, entity_id, operation, payload, version)
        return {
            "entityType": entity_type,
            "entityId": str(entity_id),
            "operation": operation,
            "payload": payload,
            "version": version,
            "originNodeId": self.id,
            "signature": self.sign(body),
        }

    def headers(self, path, body: bytes, timestamp=None):
        timestamp = str(int(timestamp if timestamp is not None else time.time()))
        return {
            "HTTP_X_CODEPOP_NODE": self.id,
            "HTTP_X_CODEPOP_TIMESTAMP": timestamp,
            "HTTP_X_CODEPOP_SIGNATURE": self.sign(signing_bytes(path, timestamp, body)),
        }


class FakeTransport:
    """Stands in for HTTP: records each request, checks its signature, and can fail on purpose."""

    calls = []
    down = set()  # base urls that don't answer
    busy = set()  # base urls that answer 503 (still applying our last batch)
    answers = {}  # path -> answer

    @classmethod
    def reset(cls):
        cls.calls, cls.down, cls.busy, cls.answers = [], set(), set(), {}

    @classmethod
    def post(cls, base_url, path, body, headers, timeout):
        if threading.current_thread() is threading.main_thread():  # fan-out threads can't see the test's rows
            assert verify_request(path, headers, body) == str(settings.NODE_ID), "request not signed by this node"
        if base_url in cls.down:
            raise PeerUnreachable(f"{base_url} is down")
        if base_url in cls.busy:
            raise PeerBusy(f"{base_url} is busy")
        data = json.loads(body)
        cls.calls.append((base_url, path, data))
        answer = cls.answers.get(path)
        return answer(base_url, data) if callable(answer) else (answer or {"received": len(data.get("changes", []))})

    @classmethod
    def batches_to(cls, url):
        return [data["changes"] for base, path, data in cls.calls if base == url and path == sync_engine.BATCH_PATH]


def fake_post(*args):
    return FakeTransport.post(*args)


class SyncTestCase(TestCase):
    def setUp(self):
        FakeTransport.reset()
        self.world = make_world()
        self.ogden = OtherNode("Ogden")  # same region (C) as this node
        self.boise = OtherNode("Boise", Region.objects.create(name="G"))  # another region
        settings_patch = override_settings(
            NODE_URLS=f"{self.ogden.id}=http://ogden,store:Boise=http://boise",
            SYNC_PEERS=[],
            SYNC_TRANSPORT="common.tests.test_sync_engine.fake_post",
        )
        settings_patch.enable()
        self.addCleanup(settings_patch.disable)

    def clear_outbox(self):
        SyncOutbox.objects.all().delete()


# --------------------------------------------------------------------------------------------------
# Configuration and routing
# --------------------------------------------------------------------------------------------------
class ConfigTests(SyncTestCase):
    def test_peers_come_from_node_urls_by_id_or_name(self):
        self.assertEqual(
            {p.node_id: p.url for p in peers()}, {self.ogden.id: "http://ogden", self.boise.id: "http://boise"}
        )
        self.assertEqual(this_node().region_id, str(self.world.region.id))

    def test_sync_peers_limits_who_gets_changes(self):
        with override_settings(SYNC_PEERS=["store:Ogden"]):
            self.assertEqual([p.node_id for p in peers()], [self.ogden.id])

    def test_names_resolve_to_store_and_hub_nodes(self):
        hub = SupplyHub(name="Hub C", region=self.world.region, address="1 Hub Rd", time_zone="America/Denver")
        hub.latitude, hub.longitude = Decimal("41"), Decimal("-111")
        hub.save()
        hub_node = Node(supply_hub=hub, public_key="test-key")
        hub_node.save()
        self.assertEqual(resolve_node("hub:C"), hub_node)
        self.assertEqual(resolve_node("store:Ogden"), self.ogden.node)
        self.assertIsNone(resolve_node("store:Nowhere"))


class RoutingTests(SyncTestCase):
    def targets_for(self, obj, operation=UPDATE, origin=None):
        found = sync_engine.targets(
            obj._meta.db_table, origin or settings.NODE_ID, payload_for(obj), operation, this_node(), peers()
        )
        return {p.node_id for p in found}

    def test_global_rows_go_to_every_peer(self):
        user = make_user(self.world.store, "alice")
        self.assertEqual(self.targets_for(user), {self.ogden.id, self.boise.id})

    def test_store_local_rows_stay_in_the_region(self):
        inventory = self.world.store.inventory.first()
        self.assertEqual(self.targets_for(inventory), {self.ogden.id})

    def test_a_relayed_change_never_goes_back_to_its_origin(self):
        user = make_user(self.world.store, "alice")
        self.assertEqual(self.targets_for(user, origin=self.ogden.id), {self.boise.id})

    def test_shipments_go_to_both_ends_regions(self):
        hub = SupplyHub(name="Hub G", region=self.boise.store.region, address="1 Hub", time_zone="America/Boise")
        hub.latitude, hub.longitude = Decimal("43"), Decimal("-116")
        hub.save()
        shipment = Shipment(supply_hub=hub, store=self.world.store, scheduled_date=timezone.now().date())
        shipment.save()
        self.assertEqual(self.targets_for(shipment), {self.ogden.id, self.boise.id})
        local = Shipment(
            local_supplier_name="Bob's Syrups", store=self.world.store, scheduled_date=timezone.now().date()
        )
        local.save()
        self.assertEqual(self.targets_for(local), {self.ogden.id})


# --------------------------------------------------------------------------------------------------
# Sending
# --------------------------------------------------------------------------------------------------
class PushTests(SyncTestCase):
    def test_new_changes_are_sent_and_acknowledged(self):
        self.clear_outbox()
        user = make_user(self.world.store, "alice")
        last_sequence = SyncOutbox.objects.order_by("sequence").last().sequence
        result = sync_engine.push_all()
        sent = [c for batch in FakeTransport.batches_to("http://ogden") for c in batch]
        self.assertIn(str(user.id), [c["entityId"] for c in sent])
        state = SyncPeerState.objects.get(peer_node_id=self.ogden.id)
        self.assertEqual(state.last_acked_sequence, last_sequence)
        self.assertIsNotNone(state.last_contact_at)
        self.assertTrue(all(p.error is None for p in result.pushes))

        FakeTransport.calls.clear()
        sync_engine.push_all()
        self.assertEqual(FakeTransport.batches_to("http://ogden"), [])  # nothing new, contact is recent

    def test_each_change_carries_its_origin_signature(self):
        self.clear_outbox()
        make_user(self.world.store, "alice")
        sync_engine.push_all()
        change = FakeTransport.batches_to("http://ogden")[0][0]
        from users import keys

        body = canonical_bytes(
            change["entityType"], change["entityId"], change["operation"], change["payload"], change["version"]
        )
        self.assertTrue(keys.verify(change["originNodeId"], body, change["signature"]))

    def test_rows_a_peer_does_not_need_are_skipped_but_acknowledged(self):
        self.clear_outbox()
        inventory = self.world.store.inventory.first()
        inventory.threshold_level = 9
        inventory.save()
        last_sequence = SyncOutbox.objects.order_by("sequence").last().sequence
        sync_engine.push_all()
        self.assertEqual(FakeTransport.batches_to("http://boise"), [[]])  # only the first heartbeat
        self.assertEqual(SyncPeerState.objects.get(peer_node_id=self.boise.id).last_acked_sequence, last_sequence)

    def test_an_unreachable_peer_keeps_its_backlog(self):
        self.clear_outbox()
        FakeTransport.down = {"http://ogden"}
        user = make_user(self.world.store, "alice")
        result = sync_engine.push_all()
        ogden = next(p for p in result.pushes if p.peer_node_id == self.ogden.id)
        self.assertIn("down", ogden.error)
        self.assertEqual(SyncPeerState.objects.get(peer_node_id=self.ogden.id).last_acked_sequence, 0)
        self.assertTrue(SyncOutbox.objects.filter(entity_id=user.id).exists())  # kept for Ogden

        FakeTransport.down = set()
        sync_engine.push_all()
        sent = [c["entityId"] for batch in FakeTransport.batches_to("http://ogden") for c in batch]
        self.assertIn(str(user.id), sent)
        self.assertFalse(SyncOutbox.objects.filter(entity_id=user.id).exists())  # every peer has it now

    @override_settings(SYNC_BATCH_SIZE=2)
    def test_a_backlog_goes_out_in_batches_oldest_first(self):
        self.clear_outbox()
        for name in ("u1", "u2", "u3", "u4", "u5"):
            make_user(self.world.store, name)
        sync_engine.push_all()
        batches = FakeTransport.batches_to("http://boise")
        self.assertEqual([len(b) for b in batches], [2, 2, 1])
        sequences = [c["sequence"] for b in batches for c in b]
        self.assertEqual(sequences, sorted(sequences))

    def test_the_outbox_is_cleared_once_every_peer_has_acknowledged(self):
        self.clear_outbox()
        make_user(self.world.store, "alice")
        FakeTransport.down = {"http://boise"}
        sync_engine.push_all()
        self.assertTrue(SyncOutbox.objects.exists())  # Boise has not received it
        FakeTransport.down = set()
        sync_engine.push_all()
        self.assertFalse(SyncOutbox.objects.exists())

    def test_with_no_peers_the_outbox_is_simply_cleared(self):
        with override_settings(NODE_URLS=""):
            make_user(self.world.store, "alice")
            result = sync_engine.push_all()
        self.assertGreater(result.deleted, 0)
        self.assertFalse(SyncOutbox.objects.exists())

    def test_rows_from_unfinished_transactions_are_not_sent_yet(self):
        self.clear_outbox()
        user = make_user(self.world.store, "alice")
        with connection.cursor() as cursor:  # pretend another transaction, still running, wrote the row
            cursor.execute(
                """UPDATE "syncOutbox" SET xact_id = ((pg_current_xact_id()::text)::bigint + 1000)::text::xid8
                   WHERE entity_id = %s""",
                [user.id],
            )
        self.assertEqual(sync_engine.pending_rows(0, 100), [])

    def test_reconnecting_after_an_outage_sends_node_reconnected_once(self):
        received = []

        def handler(sender, **kwargs):
            received.append(sender)

        node_reconnected.connect(handler)
        self.addCleanup(node_reconnected.disconnect, handler)
        sync_engine.push_all()  # first contact is not a reconnect
        self.assertEqual(received, [])
        SyncPeerState.objects.update(last_contact_at=timezone.now() - timedelta(minutes=5))
        result = sync_engine.push_all()
        self.assertTrue(result.reconnected)
        self.assertEqual(len(received), 1)
        sync_engine.push_all()
        self.assertEqual(len(received), 1)

    def test_still_offline_is_not_a_reconnect(self):
        SyncPeerState.objects.create(peer_node_id=self.ogden.id, last_contact_at=timezone.now() - timedelta(hours=1))
        FakeTransport.down = {"http://ogden", "http://boise"}
        self.assertFalse(sync_engine.push_all().reconnected)

    def test_bulk_writes_get_outbox_rows_in_one_insert(self):
        self.clear_outbox()
        users = [User(username=f"bulk{i}", home_store=self.world.store) for i in range(3)]
        for user in users:
            user.set_email(f"{user.username}@example.com")
            user.name = user.username
            user.stamp_sync_fields()
        User.objects.bulk_create(users)
        rows = record_changes(users, CREATE)
        self.assertEqual(len(rows), 3)
        self.assertEqual(SyncOutbox.objects.filter(entity_type="userTable", operation=CREATE).count(), 3)

    def test_big_bulk_writes_get_their_outbox_rows_from_the_worker(self):
        from common.models import SyncBulkChange
        from common.outbox import BULK_DEFER_THRESHOLD

        self.clear_outbox()
        users = [User(username=f"bulk{i}", home_store=self.world.store) for i in range(BULK_DEFER_THRESHOLD + 1)]
        for user in users:
            user.set_email(f"{user.username}@example.com")
            user.name = user.username
            user.stamp_sync_fields()
        User.objects.bulk_create(users)
        self.assertEqual(record_changes(users, CREATE), [])  # deferred: one marker row, no outbox rows yet
        self.assertEqual(SyncBulkChange.objects.get().entity_ids[0], str(users[0].id))
        self.assertFalse(SyncOutbox.objects.exists())

        FakeTransport.down = {"http://ogden"}  # keep the rows in the outbox so they can be checked
        result = sync_engine.push_all()
        self.assertEqual(result.expanded, len(users))
        self.assertFalse(SyncBulkChange.objects.exists())
        self.assertEqual(SyncOutbox.objects.filter(entity_type="userTable").count(), len(users))
        sent = {c["entityId"] for batch in FakeTransport.batches_to("http://boise") for c in batch}
        self.assertIn(str(users[-1].id), sent)

    def test_with_no_peers_deferred_bulk_writes_are_dropped(self):
        from common.models import SyncBulkChange

        SyncBulkChange.objects.create(entity_type="userTable", entity_ids=[], operation=CREATE)
        with override_settings(NODE_URLS=""):
            self.assertEqual(sync_engine.push_all().expanded, 0)
        self.assertFalse(SyncBulkChange.objects.exists())


# --------------------------------------------------------------------------------------------------
# Receiving
# --------------------------------------------------------------------------------------------------
class ReceiveTests(SyncTestCase):
    def remote_user(self, username="remote", version=None):
        """A user made on Ogden, as Ogden would send it."""
        user = User(username=username, home_store=self.ogden.store, role=roles.ACCOUNT_USER)
        user.set_email(f"{username}@example.com")
        user.name = "Remote Person"
        user.set_password("x")
        user.id = User._meta.pk.default()
        user.version, user.origin_node_id, user.updated_at = 0, self.ogden.id, timezone.now()
        return self.ogden.change(user, operation=CREATE, version=version)

    def test_a_peers_change_is_applied_with_its_own_sync_fields(self):
        change = self.remote_user()
        self.clear_outbox()
        result = sync_engine.receive_batch(self.ogden.id, [change])
        self.assertEqual(result.counts["applied"], 1)
        user = User.objects.get(id=change["entityId"])
        self.assertEqual((user.version, str(user.origin_node_id)), (change["version"], self.ogden.id))
        self.assertEqual(user.name, "Remote Person")  # decrypted from the ciphertext in the payload
        self.assertEqual(user.username, "remote")
        self.assertFalse(SyncOutbox.objects.exists())  # not echoed back out

    def test_repeated_and_older_changes_do_nothing(self):
        change = self.remote_user()
        sync_engine.receive_batch(self.ogden.id, [change])
        self.assertEqual(sync_engine.receive_batch(self.ogden.id, [change]).counts["skipped"], 1)
        older = dict(change, payload={**change["payload"], "is_frozen": True})
        older = self.ogden.change("userTable", change["entityId"], UPDATE, older["payload"], change["version"] - 10)
        self.assertEqual(sync_engine.receive_batch(self.ogden.id, [older]).counts["skipped"], 1)
        self.assertFalse(User.objects.get(id=change["entityId"]).is_frozen)

    def test_a_newer_update_wins(self):
        change = self.remote_user()
        sync_engine.receive_batch(self.ogden.id, [change])
        newer = self.ogden.change("userTable", change["entityId"], UPDATE, {**change["payload"], "is_frozen": True})
        self.assertEqual(sync_engine.receive_batch(self.ogden.id, [newer]).counts["applied"], 1)
        self.assertTrue(User.objects.get(id=change["entityId"]).is_frozen)

    def test_changes_with_a_bad_signature_or_unknown_table_are_rejected(self):
        change = self.remote_user()
        change["payload"]["role"] = roles.SUPER_ADMIN  # altered after signing
        unknown = self.ogden.change("notATable", User._meta.pk.default(), CREATE, {"id": "x"})
        result = sync_engine.receive_batch(self.ogden.id, [change, unknown])
        self.assertEqual(result.counts["rejected"], 2)
        self.assertFalse(User.objects.filter(id=change["entityId"]).exists())

    def test_a_synced_delete_leaves_a_tombstone_and_blocks_late_updates(self):
        alice = make_user(self.world.store, "alice")
        favorite = FavoriteDrink(user=alice, drink=self.world.drinks["dirty_coke"])
        favorite.save()
        late_update = self.ogden.change(favorite, operation=UPDATE)
        delete = self.ogden.change("favoriteDrink", favorite.id, DELETE)
        self.clear_outbox()
        self.assertEqual(sync_engine.receive_batch(self.ogden.id, [delete]).counts["applied"], 1)
        self.assertFalse(FavoriteDrink.objects.filter(id=favorite.id).exists())
        self.assertTrue(is_tombstoned("favoriteDrink", favorite.id, delete["version"]))
        self.assertFalse(SyncOutbox.objects.exists())
        self.assertEqual(sync_engine.receive_batch(self.ogden.id, [late_update]).counts["skipped"], 1)
        self.assertFalse(FavoriteDrink.objects.filter(id=favorite.id).exists())

    def test_an_older_delete_does_not_remove_a_newer_row(self):
        alice = make_user(self.world.store, "alice")
        old_delete = self.ogden.change("userTable", alice.id, DELETE, version=alice.version - 5)
        self.assertEqual(sync_engine.receive_batch(self.ogden.id, [old_delete]).counts["skipped"], 1)
        self.assertTrue(User.objects.filter(id=alice.id).exists())

    def test_a_child_that_arrives_before_its_parent_is_held_then_applied(self):
        alice = make_user(self.world.store, "alice")
        drink = Drink(name="Remote Fizz", source="menu", size="medium", ice_level="medium", base_price=Decimal("2"))
        drink.id = Drink._meta.pk.default()
        drink.version, drink.origin_node_id, drink.updated_at = 0, self.ogden.id, timezone.now()
        favorite = FavoriteDrink(user=alice, drink_id=drink.id)
        favorite.id = FavoriteDrink.deterministic_id_for(alice.id, drink.id)
        favorite.version, favorite.origin_node_id, favorite.updated_at = 0, self.ogden.id, timezone.now()
        child = self.ogden.change(favorite, operation=CREATE)

        result = sync_engine.receive_batch(self.ogden.id, [child])
        self.assertEqual(result.counts["held"], 1)
        self.assertEqual(SyncHeldChange.objects.count(), 1)

        parent = self.ogden.change(drink, operation=CREATE)
        sync_engine.receive_batch(self.ogden.id, [parent])
        self.assertTrue(FavoriteDrink.objects.filter(id=favorite.id).exists())
        self.assertEqual(SyncHeldChange.objects.count(), 0)

    def test_a_batch_with_parent_and_child_in_any_order_applies_together(self):
        alice = make_user(self.world.store, "alice")
        drink = Drink(name="Remote Fizz", source="menu", size="medium", ice_level="medium", base_price=Decimal("2"))
        drink.id = Drink._meta.pk.default()
        drink.version, drink.origin_node_id, drink.updated_at = 0, self.ogden.id, timezone.now()
        favorite = FavoriteDrink(user=alice, drink_id=drink.id)
        favorite.id = FavoriteDrink.deterministic_id_for(alice.id, drink.id)
        favorite.version, favorite.origin_node_id, favorite.updated_at = 0, self.ogden.id, timezone.now()
        child = self.ogden.change(favorite, operation=CREATE)
        parent = self.ogden.change(drink, operation=CREATE)  # newer version than the child
        result = sync_engine.receive_batch(self.ogden.id, [child, parent])
        self.assertEqual(result.counts["applied"], 2)
        self.assertEqual(SyncHeldChange.objects.count(), 0)

    @override_settings(SYNC_RELAY=True)
    def test_a_relay_passes_global_changes_on_unchanged(self):
        change = self.remote_user()
        self.clear_outbox()
        sync_engine.receive_batch(self.ogden.id, [change])
        relayed = SyncOutbox.objects.get(entity_id=change["entityId"])
        self.assertEqual((str(relayed.origin_node_id), relayed.signature), (self.ogden.id, change["signature"]))
        sync_engine.push_all()
        self.assertEqual(FakeTransport.batches_to("http://ogden"), [[]])  # never back to its origin
        self.assertEqual(FakeTransport.batches_to("http://boise")[0][0]["entityId"], change["entityId"])

    @override_settings(SYNC_RELAY=True)
    def test_a_relay_does_not_pass_on_store_local_changes(self):
        inventory = self.world.store.inventory.first()
        change = self.ogden.change(inventory, operation=UPDATE)
        self.clear_outbox()
        sync_engine.receive_batch(self.ogden.id, [change])
        self.assertFalse(SyncOutbox.objects.exists())


class EndpointTests(SyncTestCase):
    url = "/api/v1/sync/batch/"

    def post(self, body: bytes, headers):
        return self.client.post(self.url, data=body, content_type="application/json", **headers)

    def test_a_signed_batch_is_applied(self):
        alice = make_user(self.world.store, "alice")
        change = self.ogden.change("userTable", alice.id, UPDATE, {**payload_for(alice), "is_frozen": True})
        body = json.dumps({"changes": [change]}).encode()
        response = self.post(body, self.ogden.headers(self.url, body))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["applied"], 1)
        alice.refresh_from_db()
        self.assertTrue(alice.is_frozen)

    def test_unsigned_tampered_or_stale_requests_are_refused(self):
        body = json.dumps({"changes": []}).encode()
        self.assertEqual(self.post(body, {}).status_code, 403)
        headers = self.ogden.headers(self.url, body)
        self.assertEqual(self.post(body + b" ", headers).status_code, 403)
        old = self.ogden.headers(self.url, body, timestamp=time.time() - 3600)
        self.assertEqual(self.post(body, old).status_code, 403)

    def test_a_revoked_node_is_refused(self):
        Node.objects.filter(id=self.ogden.id).update(key_revoked_at=timezone.now())
        body = json.dumps({"changes": []}).encode()
        self.assertEqual(self.post(body, self.ogden.headers(self.url, body)).status_code, 403)

    def test_a_malformed_batch_is_a_400(self):
        body = json.dumps({"changes": "nope"}).encode()
        self.assertEqual(self.post(body, self.ogden.headers(self.url, body)).status_code, 400)


# --------------------------------------------------------------------------------------------------
# Fan-out to known stores
# --------------------------------------------------------------------------------------------------
@fan_out_query
def store_names(store_id, user, *, suffix=""):
    from users.models import Store

    return [Store.objects.get(id=store_id).name + suffix]


class FanOutTests(SyncTestCase):
    def setUp(self):
        super().setUp()
        self.alice = make_user(self.boise.store, "alice")  # home store elsewhere

    def test_known_stores_are_this_store_home_and_assignments(self):
        manager = make_user(self.world.store, "mgr", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.ogden.store).save()
        self.assertEqual(known_store_ids(manager), [self.world.store.id, self.ogden.store.id])
        self.assertEqual(known_store_ids(self.alice), [self.world.store.id, self.boise.store.id])

    def test_logistics_managers_know_every_store_in_their_region(self):
        logistics = make_user(self.world.store, "log", role=roles.LOGISTICS_MANAGER, region=self.world.region)
        self.assertEqual(set(known_store_ids(logistics)), {self.world.store.id, self.ogden.store.id})

    def test_registered_queries_run_at_each_stores_node(self):
        FakeTransport.answers[sync_engine.BATCH_PATH] = None
        from common.sync import QUERY_PATH

        FakeTransport.answers[QUERY_PATH] = lambda url, data: {"items": [f"from {url} for {data['userId']}"]}
        result = known_store_fan_out(self.alice, store_names, suffix="!")
        self.assertEqual(result.items, [self.world.store.name + "!", f"from http://boise for {self.alice.id}"])
        query = next(data for base, path, data in FakeTransport.calls if path == QUERY_PATH)
        self.assertEqual((query["query"], query["params"]), (store_names.fan_out_name, {"suffix": "!"}))

    def test_an_unreachable_store_is_listed(self):
        FakeTransport.down = {"http://boise"}
        result = known_store_fan_out(self.alice, store_names)
        self.assertEqual(
            result, FanOutResult(items=[self.world.store.name], unreachable_store_ids=[self.boise.store.id])
        )

    def test_a_backup_copy_answers_when_the_owner_is_down(self):
        bob = make_user(self.ogden.store, "bob")
        FakeTransport.down = {"http://ogden"}
        result = known_store_fan_out(bob, store_names)
        self.assertEqual(result.items, [self.world.store.name, "Ogden"])  # Ogden is a peer in this region
        self.assertEqual(result.unreachable_store_ids, [])

    def test_a_plain_function_only_runs_here(self):
        result = known_store_fan_out(self.alice, lambda store_id: [str(store_id)])
        self.assertEqual(result.items, [str(self.world.store.id)])
        self.assertEqual(result.unreachable_store_ids, [self.boise.store.id])

    def test_the_query_endpoint_runs_registered_functions_only(self):
        from common.sync import QUERY_PATH

        good = json.dumps(
            {
                "query": store_names.fan_out_name,
                "storeId": str(self.world.store.id),
                "userId": str(self.alice.id),
                "params": {},
            }
        ).encode()
        response = self.client.post(
            QUERY_PATH, data=good, content_type="application/json", **self.ogden.headers(QUERY_PATH, good)
        )
        self.assertEqual(response.json(), {"items": [self.world.store.name]})
        bad = json.dumps({"query": "os.system", "storeId": "x", "params": {}}).encode()
        response = self.client.post(
            QUERY_PATH, data=bad, content_type="application/json", **self.ogden.headers(QUERY_PATH, bad)
        )
        self.assertEqual(response.status_code, 400)


# --------------------------------------------------------------------------------------------------
# Overload protection (found running three nodes in Docker: repeated batches exhausted connections)
# --------------------------------------------------------------------------------------------------
def hold_advisory_lock(testcase, text):
    """Take a session advisory lock on a second database connection, as another process would."""
    import psycopg

    db = settings.DATABASES["default"]
    other = psycopg.connect(
        dbname=connection.settings_dict["NAME"],
        user=db["USER"],
        password=db["PASSWORD"],
        host=db["HOST"] or None,
        port=db["PORT"] or None,
        autocommit=True,
    )
    testcase.addCleanup(other.close)
    other.execute("SELECT pg_advisory_lock(%s)", [sync_engine._lock_key(text)])


class OverloadTests(SyncTestCase):
    def test_a_batch_from_a_peer_already_being_applied_is_refused_not_queued(self):
        hold_advisory_lock(self, f"sync-receive:{self.ogden.id}")
        with self.assertRaises(sync_engine.ReceiverBusy):
            sync_engine.receive_batch(self.ogden.id, [])
        body = json.dumps({"changes": []}).encode()
        response = self.client.post(
            "/api/v1/sync/batch/",
            data=body,
            content_type="application/json",
            **self.ogden.headers("/api/v1/sync/batch/", body),
        )
        self.assertEqual((response.status_code, response.json()["code"]), (503, "busy"))

    def test_only_one_push_runs_at_a_time(self):
        hold_advisory_lock(self, "sync-push")
        result = sync_engine.push_all()
        self.assertTrue(result.skipped)
        self.assertEqual(FakeTransport.calls, [])

    def test_a_busy_peer_is_retried_later_but_counts_as_reachable(self):
        self.clear_outbox()
        make_user(self.world.store, "alice")
        FakeTransport.busy = {"http://ogden"}
        result = sync_engine.push_all()
        ogden = next(p for p in result.pushes if p.peer_node_id == self.ogden.id)
        self.assertTrue(ogden.contacted)
        state = SyncPeerState.objects.get(peer_node_id=self.ogden.id)
        self.assertEqual(state.last_acked_sequence, 0)  # not acknowledged: sent again next run
        self.assertIsNotNone(state.last_contact_at)

    def test_pushes_wait_longer_than_fan_out_reads(self):
        seen = {}

        def capture(base_url, path, body, headers, timeout):
            seen[path] = timeout
            return {"items": []} if path != sync_engine.BATCH_PATH else {}

        with mock.patch("common.tests.test_sync_engine.FakeTransport.post", side_effect=capture):
            sync_engine.push_all()
        self.assertEqual(seen[sync_engine.BATCH_PATH], settings.SYNC_PUSH_TIMEOUT_SECONDS)
        self.assertGreater(settings.SYNC_PUSH_TIMEOUT_SECONDS, settings.SYNC_TIMEOUT_SECONDS)

    def test_becoming_a_node_drops_the_copied_sync_work(self):
        import tempfile

        from django.core.management import call_command

        from common.models import SyncBulkChange

        SyncBulkChange.objects.create(entity_type="supplyForecast", entity_ids=[], operation=CREATE)
        SyncHeldChange.objects.create(change={}, from_node_id=self.ogden.id, error="x")
        with tempfile.TemporaryDirectory() as folder, override_settings(DEBUG=True, NODE_ID_FILE=f"{folder}/node_id"):
            call_command("sync_dev", "become", "store:Ogden", stdout=io.StringIO())
            with open(f"{folder}/node_id") as file:
                self.assertEqual(file.read(), self.ogden.id)
        self.assertFalse(SyncBulkChange.objects.exists())
        self.assertFalse(SyncHeldChange.objects.exists())
        self.assertFalse(SyncOutbox.objects.exists())
