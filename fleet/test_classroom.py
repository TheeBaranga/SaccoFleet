from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from .management.commands.seed_classroom import seed_sacco
from .models import Expense, ServiceRecord


class ClassroomSeedTests(TestCase):
    def test_seeded_service_appears_in_maintenance_with_matching_schedule(self):
        today = timezone.localdate()
        seed_sacco("Rehearsal SACCO", "rehearsal", today, 1)
        manager = User.objects.get(email="manager.rehearsal@example.test")
        service = ServiceRecord.objects.select_related("expense__vehicle").get()
        vehicle = service.expense.vehicle
        self.assertEqual(vehicle.last_service, service.expense.date)
        self.assertEqual(vehicle.next_service, service.next_service)
        self.assertEqual(vehicle.next_service, today + timedelta(days=30))
        self.assertEqual(Expense.objects.count(), 1)
        self.client.force_login(manager)
        response = self.client.get(reverse("maintenance"))
        self.assertContains(response, vehicle.registration)
        self.assertNotContains(response, "No services scheduled")
