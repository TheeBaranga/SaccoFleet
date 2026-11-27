"""Add an isolated, realistic classroom fleet without replacing existing data."""
import calendar
import os
from datetime import date, datetime, time, timedelta
from getpass import getpass
from pathlib import Path
from random import Random

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from accounts.models import User
from fleet.models import Assignment, Driver, Expense, OperationSession, Route, ServiceRecord, Vehicle
from fleet.operational_reporting import NAIROBI


EMAIL = "manager.mwangaza@example.test"
ROUTES = (
    ("CBD – Rongai", "Nairobi CBD", "Ongata Rongai", 23),
    ("CBD – Ngong", "Nairobi CBD", "Ngong Town", 28),
    ("CBD – Kikuyu", "Nairobi CBD", "Kikuyu Town", 24),
    ("CBD – Thika", "Nairobi CBD", "Thika Town", 45),
)
DRIVERS = ("Brian Mutua", "Grace Wambui", "Kevin Otieno", "Faith Akinyi",
           "Dennis Kiptoo", "Mercy Njeri", "Allan Musyoka", "Ruth Chebet")


class Command(BaseCommand):
    help = "Add a fictional fleet with two months of records to a separate classroom SQLite database."

    def add_arguments(self, parser):
        parser.add_argument("--demo-db", type=Path, required=True)
        parser.add_argument("--end-date", type=date.fromisoformat, default=timezone.localdate(timezone=NAIROBI))

    def handle(self, *args, **options):
        target = options["demo_db"].resolve()
        if (connection.vendor != "sqlite" or target != Path(connection.settings_dict["NAME"]).resolve()
                or not target.is_file() or target == (settings.BASE_DIR / "db.sqlite3").resolve()):
            raise CommandError("Use a separate, migrated SQLite database matching --demo-db and DATABASE_URL.")
        end = options["end_date"]
        if end > timezone.localdate(timezone=NAIROBI):
            raise CommandError("The end date cannot be in the future.")
        month_index = end.year * 12 + end.month - 3
        year, month = divmod(month_index, 12)
        start = date(year, month + 1, min(end.day, calendar.monthrange(year, month + 1)[1]))
        if User.objects.filter(email__iexact=EMAIL).exists():
            raise CommandError("The showcase account already exists. Existing records were left unchanged.")
        password = os.getenv("SACCOFLEET_DEMO_PASSWORD") or getpass("New showcase password: ")
        try:
            validate_password(password, User(email=EMAIL))
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        with transaction.atomic():
            manager = create_showcase(password, start, end)
        fleet = manager.sacco
        self.stdout.write(self.style.SUCCESS(
            f"Created {EMAIL}: {start} through {end}; {fleet.vehicles.count()} vehicles, "
            f"{fleet.drivers.count()} drivers, {fleet.routes.count()} routes, "
            f"{fleet.operation_sessions.count()} daily sessions, "
            f"{Expense.objects.filter(vehicle__fleet=fleet).count()} expenses."
        ))


def save_valid(record):
    record.full_clean()
    record.save()
    return record


def create_showcase(password, start, end):
    rng = Random(3090)
    manager = User.objects.create_user(EMAIL, password, first_name="Mwangaza", last_name="Manager",
                                       sacco_name="Mwangaza Link SACCO (Fictional)")
    fleet = manager.sacco
    routes = [save_valid(Route(fleet=fleet, name=name, start_point=origin, end_point=destination))
              for name, origin, destination, _ in ROUTES]
    for index, name in enumerate(DRIVERS):
        route = routes[index % len(routes)]
        driver = save_valid(Driver(fleet=fleet, name=name, phone=f"07XX XXX {index + 1:03}",
                                   licence_reference=f"FICTIONAL-DL-{index + 1:03}"))
        driver.routes.add(route)
        vehicle = save_valid(Vehicle(
            fleet=fleet, registration=f"KDX{241 + index}{'ABCDEFGH'[index]}",
            make="Toyota" if index < 6 else "Isuzu", model="Hiace" if index < 6 else "NQR",
            capacity=14 if index < 6 else 33, status=Vehicle.Status.ACTIVE,
            route=route.name,
        ))
        assignment = save_valid(Assignment(fleet=fleet, vehicle=vehicle, driver=driver,
                                           start=datetime.combine(start, time(5), NAIROBI)))
        service_days = {start + timedelta(days=12 + index), start + timedelta(days=43 + index)}
        reading = 115000 + index * 12400
        day = start
        while day <= end:
            if day in service_days:
                cost = 8500 + index * 350
                expense = save_valid(Expense(vehicle=vehicle, category=Expense.Category.REPAIRS,
                                             amount=cost, date=day, note="Fictional scheduled service"))
                save_valid(ServiceRecord(expense=expense, service_type="Oil, filters and safety inspection",
                                          notes="Fictional record: oil and filters replaced; brakes, tyres and lights checked.",
                                          next_service=day + timedelta(days=30)))
                vehicle.last_service, vehicle.next_service = day, day + timedelta(days=30)
            elif not (day.weekday() == 6 and index % 2 == 0) and not (day == end and index >= 6):
                trips = rng.randint(3, 5) if day.weekday() < 5 else rng.randint(2, 4)
                distance = ROUTES[index % 4][3] * 2 * trips + rng.randint(2, 9)
                collections = trips * vehicle.capacity * rng.choice((110, 120, 130, 140))
                save_valid(OperationSession(
                    fleet=fleet, assignment=assignment, route=route,
                    start=datetime.combine(day, time(6), NAIROBI),
                    end=datetime.combine(day, time(19), NAIROBI), trip_count=trips,
                    opening_km=reading, closing_km=reading + distance, reported_collections=collections,
                    notes="Fictional daily return for class demonstration; collections are staff-reported.",
                    created_by=manager, updated_by=manager,
                ))
                reading += distance
                save_valid(Expense(vehicle=vehicle, category=Expense.Category.FUEL,
                                    amount=round(distance / (8 if index < 6 else 5) * 170 / 50) * 50,
                                    date=day, note="Fictional diesel receipt"))
                if day.day == 1:
                    save_valid(Expense(vehicle=vehicle, category=Expense.Category.OTHER, amount=1200,
                                        date=day, note="Fictional monthly parking charge"))
            day += timedelta(days=1)
        if index >= 6:
            vehicle.status = Vehicle.Status.IDLE if index == 6 else Vehicle.Status.MAINTENANCE
        vehicle.save(update_fields=["last_service", "next_service", "status"])
    return manager
