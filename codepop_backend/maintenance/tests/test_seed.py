import io

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from maintenance import services
from maintenance.models import MACHINE_STATUSES, Machine
from users.models import Store


class MachineSeedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed", verbosity=0, stdout=io.StringIO())

    def test_logan_main_has_every_status(self):
        logan = Store.objects.get(name="CodePop Logan Main")
        statuses = set(Machine.objects.filter(store=logan).values_list("status", flat=True))
        self.assertEqual(statuses, set(MACHINE_STATUSES))

    def test_every_store_can_fill_orders(self):
        for store in Store.objects.all():
            self.assertTrue(services.store_can_fill_orders(store.id), store.name)

    def test_there_is_an_overdue_machine(self):
        self.assertTrue(Machine.objects.filter(service_due_by__lt=timezone.now()).exists())

    def test_every_machine_with_a_due_date_has_an_open_visit(self):
        for machine in Machine.objects.filter(service_due_by__isnull=False):
            self.assertTrue(machine.visits.filter(completed_at__isnull=True, canceled_at__isnull=True).exists())

    def test_seeding_twice_adds_nothing(self):
        count = Machine.objects.count()
        call_command("seed", verbosity=0, stdout=io.StringIO())
        self.assertEqual(Machine.objects.count(), count)
