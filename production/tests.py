import secrets
from datetime import date, time, timedelta

from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Profile
from plants.models import Plant, Shift, Shop

from .models import DowntimeEvent, ProductionLine, ProductionLog, ProductionOrder, VehicleModel


class BaseData(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.plant = Plant.objects.create(name="Test", code="TST", city="X", country="Y", daily_capacity=100)
        cls.shop = Shop.objects.create(plant=cls.plant, name="GA", shop_type=Shop.ShopType.ASSEMBLY)
        cls.shift = Shift.objects.create(plant=cls.plant, name="A", start_time=time(6), end_time=time(14))
        cls.vm = VehicleModel.objects.create(name="Car", code="C1", model_year=2024, takt_time_seconds=60)
        cls.line = ProductionLine.objects.create(shop=cls.shop, name="L1", code="TST-L1", target_rate_per_hour=60)
        cls.line.vehicle_models.add(cls.vm)

    def make_user(self, role):
        user = User.objects.create_user(f"u_{role.replace(' ', '')}")
        user.profile.role = role
        user.profile.save()
        return user


class RoleGroupTests(BaseData):
    def test_groups_created_by_post_migrate(self):
        self.assertEqual(
            set(Group.objects.values_list("name", flat=True)),
            {"Operator", "Supervisor", "Engineer", "Plant Manager"},
        )

    def test_profile_role_syncs_group(self):
        user = self.make_user(Profile.Role.SUPERVISOR)
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["Supervisor"])
        user.profile.role = Profile.Role.ENGINEER
        user.profile.save()
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["Engineer"])

    def test_operator_permissions(self):
        op = self.make_user(Profile.Role.OPERATOR)
        self.assertTrue(op.has_perm("production.add_productionlog"))
        self.assertFalse(op.has_perm("production.change_line_status"))
        self.assertFalse(op.has_perm("plants.add_plant"))


class ModelRuleTests(BaseData):
    def test_log_metrics(self):
        log = ProductionLog(line=self.line, shift=self.shift, planned_minutes=480,
                            units_produced=400, units_scrapped=10, units_reworked=10)
        self.assertEqual(log.good_units, 390)
        self.assertEqual(log.first_pass_yield, 95.0)
        self.assertEqual(log.attainment, round(100 * 390 / 480, 1))

    def test_scrap_cannot_exceed_produced(self):
        log = ProductionLog(line=self.line, shift=self.shift, units_produced=5, units_scrapped=6)
        with self.assertRaises(ValidationError):
            log.full_clean()

    def test_order_rejects_unsupported_model(self):
        other = VehicleModel.objects.create(name="Truck", code="T1", model_year=2024, takt_time_seconds=90)
        order = ProductionOrder(order_number="PO1", vehicle_model=other, line=self.line, quantity_planned=10,
                                planned_start=date.today(), planned_end=date.today())
        with self.assertRaises(ValidationError):
            order.full_clean()

    def test_downtime_duration(self):
        start = timezone.now() - timedelta(minutes=30)
        event = DowntimeEvent(line=self.line, reason="breakdown", started_at=start, ended_at=start + timedelta(minutes=12))
        self.assertEqual(event.duration_minutes, 12)
        self.assertFalse(event.is_open)


class ViewAccessTests(BaseData):
    def test_anonymous_redirected_to_login(self):
        resp = self.client.get(reverse("production:line-list"))
        self.assertRedirects(resp, f"{reverse('login')}?next={reverse('production:line-list')}")

    def test_operator_can_view_but_not_create_plant(self):
        self.client.force_login(self.make_user(Profile.Role.OPERATOR))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("production:line-detail", args=[self.line.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("plants:plant-create")).status_code, 403)

    def test_operator_records_output(self):
        user = self.make_user(Profile.Role.OPERATOR)
        self.client.force_login(user)
        resp = self.client.post(reverse("production:log-create"), {
            "line": self.line.pk, "shift": self.shift.pk, "date": date.today().isoformat(),
            "planned_minutes": 480, "units_produced": 420, "units_scrapped": 3, "units_reworked": 5,
        })
        self.assertRedirects(resp, reverse("production:log-list"))
        self.assertEqual(ProductionLog.objects.get().recorded_by, user)

    def test_supervisor_changes_line_status(self):
        self.client.force_login(self.make_user(Profile.Role.SUPERVISOR))
        self.client.post(reverse("production:line-status", args=[self.line.pk]), {"status": "down"})
        self.line.refresh_from_db()
        self.assertEqual(self.line.status, "down")

    def test_operator_cannot_change_line_status(self):
        self.client.force_login(self.make_user(Profile.Role.OPERATOR))
        resp = self.client.post(reverse("production:line-status", args=[self.line.pk]), {"status": "down"})
        self.assertEqual(resp.status_code, 403)

    def test_all_list_pages_render_for_manager(self):
        self.client.force_login(self.make_user(Profile.Role.PLANT_MANAGER))
        for name in ["plants:plant-list", "production:line-list", "production:order-list", "production:log-list",
                     "production:downtime-list", "production:vehiclemodel-list", "accounts:user-list",
                     "production:order-create", "production:downtime-create"]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_signup_creates_operator(self):
        # Generated at runtime so no credential-like literal lives in the repo.
        new_password = secrets.token_urlsafe(16)
        resp = self.client.post(reverse("accounts:signup"), {
            "username": "newbie", "first_name": "N", "last_name": "B", "email": "n@example.com",
            "password1": new_password, "password2": new_password,
        })
        self.assertRedirects(resp, reverse("dashboard"))
        self.assertEqual(User.objects.get(username="newbie").profile.role, Profile.Role.OPERATOR)


class DowntimeFilterTests(BaseData):
    def test_unchecked_open_only_shows_all(self):
        from .filters import DowntimeEventFilter

        DowntimeEvent.objects.create(line=self.line, reason="breakdown")
        DowntimeEvent.objects.create(line=self.line, reason="material", ended_at=timezone.now() + timedelta(minutes=5))
        self.assertEqual(DowntimeEventFilter({}, queryset=DowntimeEvent.objects.all()).qs.count(), 2)
        self.assertEqual(DowntimeEventFilter({"open_only": "on"}, queryset=DowntimeEvent.objects.all()).qs.count(), 1)
