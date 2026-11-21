from datetime import timedelta

from django.test import TestCase
from rest_framework.test import APIClient

from catalog.services import store_today
from common.testing import make_store
from maintenance.models import Machine
from maintenance.tests.factories import maintenance_csv, make_machine, make_staff, make_visit
from users import roles

MACHINES = "/api/v1/machines/"
VISITS = "/api/v1/maintenance/visits/"
IMPORTS = "/api/v1/maintenance/imports/"


class MachineApiTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.repair = make_staff(self.store)
        self.manager = make_staff(self.store, username="boss", role=roles.MANAGER)
        self.machine = make_machine(self.store)
        self.client = APIClient()
        self.client.force_authenticate(self.repair)

    def test_sign_in_is_required(self):
        self.assertEqual(APIClient().get(MACHINES).status_code, 401)

    def test_list_machines(self):
        make_machine(self.store, status=Machine.ERROR)
        res = self.client.get(MACHINES)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data["machines"]), 2)
        self.assertEqual(res.json()["machines"][0]["storeId"], str(self.store.id))

        res = self.client.get(MACHINES, {"statuses": "error,warning", "storeId": str(self.store.id)})
        self.assertEqual([m["status"] for m in res.data["machines"]], [Machine.ERROR])

    def test_managers_can_view_but_not_change(self):
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.get(MACHINES).status_code, 200)
        res = self.client.post(f"{MACHINES}{self.machine.id}/status/", {"status": "warning"})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.json()["error"]["code"], "not_permitted")

    def test_add_machine(self):
        body = {
            "storeId": str(self.store.id),
            "machineType": "ice_machine",
            "operationalSince": "2025-03-01",
            "maxWarningDuration": "30 00:00:00",
        }
        res = self.client.post(MACHINES, body)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["machine"]["machineType"], "ice_machine")
        self.assertEqual(res.data["visit"]["assignedToUserId"], self.repair.id)
        self.assertEqual(Machine.objects.get(id=res.data["machine"]["id"]).max_warning_duration.days, 30)

        res = self.client.post(MACHINES, body)  # the same machine again
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["error"]["code"], "machine_exists")

    def test_set_status(self):
        url = f"{MACHINES}{self.machine.id}/status/"
        res = self.client.post(url, {"status": "warning"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "warning")

        res = self.client.post(url, {"status": "broken"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"]["code"], "status_invalid")

    def test_retire_machine(self):
        url = f"{MACHINES}{self.machine.id}/retire/"
        self.assertEqual(self.client.post(url, {"reason": "old"}).json()["error"]["code"], "reason_invalid")
        res = self.client.post(url, {"reason": "Replaced with a newer model"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertFalse(res.data["machine"]["isActive"])
        self.assertEqual(res.data["canceledVisitIds"], [])


class MaintenanceScheduleApiTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.repair = make_staff(self.store)
        self.machine = make_machine(self.store)
        self.today = store_today(self.store)
        self.client = APIClient()
        self.client.force_authenticate(self.repair)

    def test_schedule_move_list_and_cancel_a_visit(self):
        body = {"machineId": str(self.machine.id), "scheduledDate": self.today.isoformat(), "notes": "Check the valve"}
        res = self.client.post(VISITS, body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        visit_id = res.data["id"]
        self.assertEqual(res.data["assignedToUserId"], self.repair.id)

        moved = (self.today + timedelta(days=4)).isoformat()
        res = self.client.post(VISITS, {**body, "scheduledDate": moved, "visitId": str(visit_id)}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.json()["scheduledDate"], moved)

        res = self.client.get(VISITS, {"storeId": str(self.store.id), "startDate": self.today.isoformat()})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual([v["id"] for v in res.data["visits"]], [visit_id])
        self.assertEqual(res.data["visits"][0]["machine"]["id"], self.machine.id)

        make_visit(self.machine)  # so the first one is not the machine's only open visit
        res = self.client.post(f"{VISITS}{visit_id}/cancel/", {"reason": "Not needed after all"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIsNotNone(res.data["canceledAt"])

        res = self.client.post(f"{VISITS}{visit_id}/cancel/", {"reason": "Not needed after all"}, format="json")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["error"]["code"], "visit_closed")

    def test_date_in_the_past(self):
        yesterday = (self.today - timedelta(days=1)).isoformat()
        res = self.client.post(VISITS, {"machineId": str(self.machine.id), "scheduledDate": yesterday}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"]["code"], "date_in_past")

    def test_import_as_a_file_or_as_text(self):
        when = f"{self.today - timedelta(days=1)} 09:00"
        rows = [(self.store.address, "ice_machine", "2025-01-15", when, "warning")]
        res = self.client.post(IMPORTS, {"file": maintenance_csv(rows)}, format="multipart")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["status"], res.data["machinesCreated"]), ("succeeded", 1))

        content = maintenance_csv(rows).read().decode()
        res = self.client.post(IMPORTS, {"fileName": "machines.csv", "content": content}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["rowsWritten"], res.data["rowsSkipped"]), (0, 1))

        res = self.client.post(IMPORTS, {"fileName": "machines.csv", "content": "wrong,header\n"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"]["code"], "header_wrong")

    def test_import_row_errors_come_back_in_the_import(self):
        rows = [(self.store.address, "toaster", "2025-01-15", "2025-02-01 09:00", "warning")]
        res = self.client.post(IMPORTS, {"file": maintenance_csv(rows)}, format="multipart")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["status"], "failed")
        self.assertEqual(res.data["errors"][0]["line"], 2)
        self.assertEqual(res.data["errors"][0]["field"], "machine_type")
