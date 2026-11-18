"""auditLog via common.events.audit (LLD auditLog: append-only, no personal data)."""

import uuid

from django.db import DatabaseError, transaction
from django.test import TestCase

from common import events
from common.models import AuditLog, SyncOutbox
from common.testing import make_user, make_world


class AuditTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.admin = make_user(self.world.store, "boss")

    def test_audit_records_who_what_and_where(self):
        row = events.audit(self.admin, "edit_user", self.admin, {"role": "manager"})
        self.assertEqual(
            (row.user, row.action, row.entity_type, row.entity_id),
            (self.admin, "edit_user", "userTable", self.admin.pk),
        )
        self.assertEqual(row.details, {"role": "manager"})
        self.assertTrue(SyncOutbox.objects.filter(entity_id=row.pk, operation="create").exists())  # store-local, synced

    def test_store_comes_from_the_target(self):
        from orders.services import create_order

        order = create_order(
            self.admin,
            store_id=self.world.store.id,
            items=[(self.world.drinks["dirty_coke"].id, 1)],
            start_method="start_button",
        )
        self.assertEqual(events.audit(None, "cancel_order", order).store, self.world.store)

    def test_personal_values_are_never_stored(self):
        details = {"email": "new@example.com", "changes": [{"name": "Alice B"}], "role": "admin"}
        row = events.audit(self.admin, "edit_user", self.admin, details)
        self.assertNotIn("new@example.com", str(row.details))
        self.assertNotIn("Alice B", str(row.details))
        self.assertEqual(row.details["email"], events.REDACTED)
        self.assertEqual(row.details["role"], "admin")

    def test_a_bare_id_needs_its_entity_type(self):
        some_id = uuid.uuid4()
        self.assertEqual(events.audit(None, "x", some_id, entity_type="payment").entity_type, "payment")
        self.assertEqual(events.audit(None, "x", some_id).entity_type, "unspecified")

    def test_the_table_is_append_only(self):
        row = events.audit(self.admin, "edit_user", self.admin)
        with self.assertRaises(DatabaseError), transaction.atomic():
            AuditLog.objects.filter(pk=row.pk).update(action="tampered")
        with self.assertRaises(DatabaseError), transaction.atomic():
            AuditLog.objects.filter(pk=row.pk).delete()
        with self.assertRaises(PermissionError):
            row.delete()
        self.assertEqual(AuditLog.objects.get(pk=row.pk).action, "edit_user")
