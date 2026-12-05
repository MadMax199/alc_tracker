from decimal import Decimal
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from openpyxl import Workbook
from rest_framework.test import APIClient

from .models import AlcoholReference, ConsumptionEntry


class ConsumptionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="test-pass-123")
        self.beverage = AlcoholReference.objects.create(
            bls_code="P123456",
            name="Testbier",
            alcohol_g_per_100g=Decimal("5.1"),
        )

    def test_reinalkohol_uses_ethanol_density_0789(self):
        entry = ConsumptionEntry.objects.create(
            user=self.user,
            beverage=self.beverage,
            volume_ml=Decimal("500"),
            abv_percent=Decimal("5"),
        )

        self.assertEqual(entry.pure_alcohol_g, Decimal("19.725"))

    def test_updating_amount_recalculates_stored_pure_alcohol(self):
        entry = ConsumptionEntry.objects.create(
            user=self.user,
            beverage=self.beverage,
            volume_ml=Decimal("500"),
            abv_percent=Decimal("5"),
        )
        entry.volume_ml = Decimal("1000")
        entry.save(update_fields=["volume_ml"])

        entry.refresh_from_db()
        self.assertEqual(entry.pure_alcohol_g, Decimal("39.450"))

    def test_dashboard_requires_login_and_displays_logged_in_user(self):
        response = self.client.get("/")
        self.assertRedirects(response, "/accounts/login/?next=/")

        self.client.force_login(self.user)
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Testbier")

    def test_dashboard_summarizes_drinking_days_and_daily_alcohol(self):
        first_entry = ConsumptionEntry.objects.create(
            user=self.user,
            beverage=self.beverage,
            volume_ml=Decimal("500"),
            abv_percent=Decimal("5"),
        )
        ConsumptionEntry.objects.create(
            user=self.user,
            beverage=self.beverage,
            volume_ml=Decimal("250"),
            abv_percent=Decimal("5"),
            consumed_at=first_entry.consumed_at,
        )

        self.client.force_login(self.user)
        response = self.client.get("/")

        self.assertEqual(response.context["drinking_days"], 1)
        self.assertEqual(
            response.context["average_alcohol_per_drinking_day_g"],
            Decimal("29.588"),
        )
        self.assertEqual(len(response.context["daily_consumption"]), 1)
        self.assertEqual(
            response.context["daily_consumption"][0]["total_alcohol_g"],
            Decimal("29.588"),
        )
        self.assertContains(response, "Erfasste Trinktage: 1")

    def test_dashboard_shows_zero_drinking_days_without_entries(self):
        self.client.force_login(self.user)

        response = self.client.get("/")

        self.assertEqual(response.context["drinking_days"], 0)
        self.assertEqual(
            response.context["average_alcohol_per_drinking_day_g"],
            0,
        )
        self.assertEqual(len(response.context["daily_consumption"]), 0)

    def test_registration_creates_and_logs_in_user(self):
        response = self.client.post(
            "/accounts/signup/",
            {
                "username": "new-user",
                "password1": "a-strong-password-123",
                "password2": "a-strong-password-123",
            },
        )

        self.assertRedirects(response, "/")
        self.assertTrue(User.objects.filter(username="new-user").exists())
        self.assertContains(self.client.get("/"), "Konsum erfassen")


class ConsumptionAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="test-pass-123")
        self.beverage = AlcoholReference.objects.create(
            bls_code="P123456",
            name="Testbier",
            alcohol_g_per_100g=Decimal("5.1"),
        )
        self.client = APIClient()

    def test_api_requires_authentication(self):
        response = self.client.get("/api/v1/consumptions/")
        self.assertEqual(response.status_code, 401)

    def test_token_endpoint_authenticates_registered_user(self):
        response = self.client.post(
            "/api-token-auth/",
            {"username": "alice", "password": "test-pass-123"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["token"])

    def test_create_and_list_entries_are_scoped_to_authenticated_user(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/v1/consumptions/",
            {
                "beverage": self.beverage.pk,
                "volume_ml": "500",
                "abv_percent": "5",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["pure_alcohol_g"], "19.725")

        other_user = User.objects.create_user(username="bob", password="test-pass-456")
        other_entry = ConsumptionEntry.objects.create(
            user=other_user,
            beverage=self.beverage,
            volume_ml=Decimal("330"),
            abv_percent=Decimal("4.5"),
        )
        response = self.client.get("/api/v1/consumptions/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

        response = self.client.get(f"/api/v1/consumptions/{other_entry.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_api_rejects_alcohol_percentage_above_100(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/v1/consumptions/",
            {
                "beverage": self.beverage.pk,
                "volume_ml": "500",
                "abv_percent": "100.01",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("abv_percent", response.data)


class BLSImportTests(TestCase):
    def test_import_uses_p_code_and_strictly_greater_than_point_five(self):
        with TemporaryDirectory() as directory:
            workbook_path = Path(directory) / "bls.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            headers = [None] * 27
            headers[0] = "BLS Code"
            headers[1] = "Lebensmittelbezeichnung"
            headers[24] = "ALC Alkohol (Ethanol) [g/100g]"
            headers[25] = "ALC Datenherkunft"
            headers[26] = "ALC Referenz"
            sheet.append(headers)

            def row(code, name, alcohol, origin="Analyse", reference="Testquelle"):
                values = [None] * 27
                values[0] = code
                values[1] = name
                values[24] = alcohol
                values[25] = origin
                values[26] = reference
                sheet.append(values)

            row("P100001", "Bier", 5.0)
            row("P100002", "Grenzwert", 0.5)
            row("P100003", "Unter Nachweisgrenze", "<LOD")
            row("X100001", "Nicht-Getränk", 5.0)
            workbook.save(workbook_path)

            output = StringIO()
            call_command("import_bls", str(workbook_path), stdout=output)

        self.assertEqual(AlcoholReference.objects.count(), 1)
        self.assertEqual(AlcoholReference.objects.get().bls_code, "P100001")
        self.assertIn("1 with missing or non-numeric alcohol values", output.getvalue())
