"""Populate the database with a realistic demo dataset.

    python manage.py seed_demo            # add demo data (idempotent)
    python manage.py seed_demo --password secret
"""
import random
from datetime import time, timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile
from plants.models import Plant, Shift, Shop
from production.models import DowntimeEvent, ProductionLine, ProductionLog, ProductionOrder, Station, VehicleModel

USERS = [
    # username, first, last, role, staff, superuser
    ("admin", "Ada", "Admin", Profile.Role.PLANT_MANAGER, True, True),
    ("pmanager", "Priya", "Manager", Profile.Role.PLANT_MANAGER, True, False),
    ("engineer", "Elias", "Engineer", Profile.Role.ENGINEER, False, False),
    ("supervisor", "Sam", "Supervisor", Profile.Role.SUPERVISOR, False, False),
    ("operator", "Omar", "Operator", Profile.Role.OPERATOR, False, False),
]

ASSEMBLY_STATIONS = [
    "Body marriage", "Wiring harness", "Dashboard install", "Glass install",
    "Seats install", "Wheel & tire", "Fluids fill", "End-of-line test",
]


class Command(BaseCommand):
    help = "Seed demo plants, lines, orders, shift output and users."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="automaker123", help="Password for all demo users")
        parser.add_argument("--days", type=int, default=7, help="Days of shift output history to generate")

    @transaction.atomic
    def handle(self, *args, **opts):
        random.seed(42)
        users = self._users(opts["password"])

        models = [
            VehicleModel.objects.get_or_create(code=code, defaults=dict(name=name, platform=plat, model_year=yr, takt_time_seconds=takt))[0]
            for code, name, plat, yr, takt in [
                ("SDN-24", "Aurora Sedan", "C-Platform", 2024, 60),
                ("SUV-24", "Summit SUV", "D-Platform", 2024, 72),
                ("TRK-25", "Ridge Pickup", "T-Platform", 2025, 90),
                ("EV-25", "Volt Hatch EV", "E-Platform", 2025, 75),
            ]
        ]

        plants_spec = [
            ("DET-01", "Detroit Assembly", "Detroit", "USA", 900, ["SDN-24", "SUV-24"]),
            ("PUN-01", "Pune Assembly", "Pune", "India", 600, ["SDN-24", "EV-25"]),
            ("MTY-01", "Monterrey Truck", "Monterrey", "Mexico", 450, ["TRK-25"]),
        ]
        by_code = {m.code: m for m in models}
        all_lines = []
        for code, name, city, country, cap, model_codes in plants_spec:
            plant, _ = Plant.objects.get_or_create(
                code=code, defaults=dict(name=name, city=city, country=country, daily_capacity=cap, manager=users["pmanager"])
            )
            shifts = [
                Shift.objects.get_or_create(plant=plant, name=n, defaults=dict(start_time=s, end_time=e))[0]
                for n, s, e in [("A-Shift", time(6), time(14)), ("B-Shift", time(14), time(22)), ("C-Shift", time(22), time(6))]
            ]
            for shop_type in [Shop.ShopType.STAMPING, Shop.ShopType.BODY, Shop.ShopType.PAINT, Shop.ShopType.ASSEMBLY]:
                shop, _ = Shop.objects.get_or_create(
                    plant=plant, name=shop_type.label, defaults=dict(shop_type=shop_type, supervisor=users["supervisor"])
                )
                for n in (1, 2) if shop_type == Shop.ShopType.ASSEMBLY else (1,):
                    line_code = f"{code[:3]}-{shop_type.value[:3].upper()}{n}"
                    line, created = ProductionLine.objects.get_or_create(
                        code=line_code,
                        defaults=dict(
                            shop=shop, name=f"{shop_type.label} Line {n}",
                            status=random.choice(["running"] * 4 + ["idle", "maintenance", "down"]),
                            target_rate_per_hour=random.choice([40, 45, 50, 55, 60]),
                        ),
                    )
                    if created:
                        line.vehicle_models.set([by_code[c] for c in model_codes])
                        names = ASSEMBLY_STATIONS if shop_type == Shop.ShopType.ASSEMBLY else [
                            f"{shop_type.label} op {i}" for i in range(1, 5)
                        ]
                        for i, sname in enumerate(names, start=1):
                            Station.objects.create(
                                line=line, sequence=i * 10, name=sname,
                                cycle_time_seconds=random.randint(45, 80), is_automated=random.random() < 0.4,
                            )
                    all_lines.append((line, shifts, model_codes))

        self._orders_logs_downtime(all_lines, by_code, users, opts["days"])
        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready: {Plant.objects.count()} plants, {ProductionLine.objects.count()} lines, "
            f"{ProductionOrder.objects.count()} orders, {ProductionLog.objects.count()} shift logs."
        ))
        self.stdout.write("Demo logins (password: %s): %s" % (opts["password"], ", ".join(u[0] for u in USERS)))

    def _users(self, password):
        users = {}
        for username, first, last, role, staff, su in USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults=dict(first_name=first, last_name=last, email=f"{username}@example.com", is_staff=staff, is_superuser=su),
            )
            if created:
                user.set_password(password)
                user.save()
            profile = user.profile
            profile.role = role
            profile.employee_id = profile.employee_id or f"EMP{user.pk:04d}"
            profile.save()
            users[username] = user
        return users

    def _orders_logs_downtime(self, all_lines, by_code, users, days):
        if ProductionOrder.objects.exists():
            return  # keep re-runs idempotent
        today = timezone.localdate()
        seq = 1
        for line, shifts, model_codes in all_lines:
            if line.shop.shop_type != Shop.ShopType.ASSEMBLY:
                continue
            for offset, status in [(-10, "completed"), (-3, "in_progress"), (2, "released"), (8, "planned")]:
                qty = random.choice([800, 1200, 1500])
                done = qty if status == "completed" else (random.randint(qty // 4, qty * 3 // 4) if status == "in_progress" else 0)
                order = ProductionOrder.objects.create(
                    order_number=f"PO-{today:%Y}-{seq:05d}", vehicle_model=by_code[random.choice(model_codes)], line=line,
                    quantity_planned=qty, quantity_completed=done, status=status,
                    priority=random.choice([1, 2, 2, 3, 4]),
                    planned_start=today + timedelta(days=offset), planned_end=today + timedelta(days=offset + 6),
                    created_by=users["pmanager"],
                )
                seq += 1
                if status == "in_progress":
                    current = order
            for d in range(days):
                date = today - timedelta(days=d)
                for shift in shifts[:2]:
                    produced = int(line.target_rate_per_hour * 8 * random.uniform(0.78, 1.02))
                    ProductionLog.objects.create(
                        line=line, shift=shift, order=current, date=date, planned_minutes=480,
                        units_produced=produced, units_scrapped=random.randint(0, produced // 50),
                        units_reworked=random.randint(0, produced // 25), recorded_by=users["operator"],
                    )
        lines = [l for l, _, _ in all_lines]
        reasons = [c for c, _ in DowntimeEvent.Reason.choices]
        now = timezone.now()
        for _ in range(25):
            line = random.choice(lines)
            start = now - timedelta(days=random.randint(0, days - 1), minutes=random.randint(30, 900))
            DowntimeEvent.objects.create(
                line=line, station=line.stations.order_by("?").first(), reason=random.choice(reasons),
                started_at=start, ended_at=start + timedelta(minutes=random.randint(5, 90)),
                description="Auto-generated demo event", reported_by=users["supervisor"],
            )
        for line in [l for l in lines if l.status == ProductionLine.Status.DOWN]:
            DowntimeEvent.objects.create(
                line=line, reason=DowntimeEvent.Reason.BREAKDOWN, started_at=now - timedelta(minutes=random.randint(10, 120)),
                description="Line stopped - awaiting maintenance", reported_by=users["supervisor"],
            )
