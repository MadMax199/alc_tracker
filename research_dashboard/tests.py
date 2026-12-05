from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from research_dashboard.models import DailyResearchMetric
from tracker.models import AlcoholReference, ConsumptionEntry, ResearchConsent


class ResearchDashboardTests(TestCase):
    databases = {"default", "dashboard"}

    def setUp(self):
        self.beverage = AlcoholReference.objects.create(
            bls_code="P123456",
            name="Testbier",
            alcohol_g_per_100g=Decimal("5.1"),
        )
        self.participant = User.objects.create_user(
            username="participant",
            password="test-pass-123",
            first_name="Ada",
            last_name="Beispiel",
        )
        ResearchConsent.objects.create(user=self.participant, is_active=True)
        self.researcher = User.objects.create_user(
            username="researcher",
            password="test-pass-456",
        )
        group, _ = Group.objects.get_or_create(name="researchers")
        self.researcher.groups.add(group)

    def test_only_researchers_can_open_named_dashboard(self):
        self.client.force_login(self.participant)

        response = self.client.get(reverse("tracker:research-dashboard"))

        self.assertEqual(response.status_code, 403)

    def test_dashboard_contains_consented_names_and_multiple_periods(self):
        consumed_at = timezone.now()
        ConsumptionEntry.objects.create(
            user=self.participant,
            beverage=self.beverage,
            volume_ml=Decimal("500"),
            abv_percent=Decimal("5"),
            consumed_at=consumed_at,
        )

        self.client.force_login(self.researcher)
        response = self.client.get(reverse("tracker:research-dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ada Beispiel")
        self.assertContains(response, "/static/tracker/research_dashboard.css")
        self.assertEqual(
            [period["key"] for period in response.context["periods"]],
            ["day", "week", "month", "year"],
        )
        self.assertEqual(
            response.context["periods"][0]["participants"][0]["total_alcohol_g"],
            Decimal("19.725"),
        )
        self.assertEqual(
            response.context["periods"][0]["participants"][0]["chart_width"],
            100.0,
        )
        self.assertContains(response, "chart-track")
        self.assertEqual(DailyResearchMetric.objects.using("dashboard").count(), 1)

    def test_dashboard_excludes_users_without_research_consent(self):
        ConsumptionEntry.objects.create(
            user=self.participant,
            beverage=self.beverage,
            volume_ml=Decimal("500"),
            abv_percent=Decimal("5"),
        )
        no_consent_user = User.objects.create_user(
            username="no-consent",
            password="test-pass-789",
            first_name="Nicht",
            last_name="Teilnehmend",
        )
        ConsumptionEntry.objects.create(
            user=no_consent_user,
            beverage=self.beverage,
            volume_ml=Decimal("1000"),
            abv_percent=Decimal("5"),
        )

        self.client.force_login(self.researcher)
        response = self.client.get(reverse("tracker:research-dashboard"))

        self.assertContains(response, "Ada Beispiel")
        self.assertNotContains(response, "Nicht Teilnehmend")
        metrics = DailyResearchMetric.objects.using("dashboard")
        self.assertEqual(metrics.count(), 1)
        self.assertEqual(metrics.get().participant_id, self.participant.pk)

    def test_withdrawing_consent_removes_dashboard_copy(self):
        DailyResearchMetric.objects.using("dashboard").create(
            participant_id=self.participant.pk,
            full_name="Ada Beispiel",
            consumption_date=timezone.localdate(),
            entry_count=1,
            pure_alcohol_g=Decimal("19.725"),
        )
        self.client.force_login(self.participant)

        response = self.client.post(
            reverse("tracker:research-consent"),
            {
                "first_name": "",
                "last_name": "",
                "research_opt_in": "",
            },
        )

        self.assertRedirects(response, reverse("tracker:home"))
        self.participant.research_consent.refresh_from_db()
        self.assertFalse(self.participant.research_consent.is_active)
        self.assertEqual(DailyResearchMetric.objects.using("dashboard").count(), 0)

    def test_opt_in_requires_a_full_name(self):
        user_without_consent = User.objects.create_user(
            username="new-participant",
            password="test-pass-321",
        )
        self.client.force_login(user_without_consent)

        response = self.client.post(
            reverse("tracker:research-consent"),
            {
                "first_name": "Ada",
                "last_name": "",
                "research_opt_in": "on",
            },
        )

        self.assertRedirects(response, reverse("tracker:home"))
        user_without_consent.refresh_from_db()
        self.assertFalse(
            ResearchConsent.objects.filter(
                user=user_without_consent,
                is_active=True,
            ).exists()
        )

    def test_dashboard_updates_research_consent(self):
        self.client.force_login(self.participant)

        response = self.client.post(
            reverse("tracker:research-consent"),
            {
                "first_name": "Ada",
                "last_name": "Musterfrau",
                "research_opt_in": "on",
            },
        )

        self.assertRedirects(response, reverse("tracker:home"))
        self.participant.refresh_from_db()
        self.participant.research_consent.refresh_from_db()
        self.assertEqual(self.participant.get_full_name(), "Ada Musterfrau")
        self.assertTrue(self.participant.research_consent.is_active)

