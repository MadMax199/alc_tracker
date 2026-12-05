from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils import timezone
from django.urls import reverse_lazy
from django.views.generic import FormView
from django.views.decorators.http import require_POST

from research_dashboard.models import DailyResearchMetric
from research_dashboard.services import refresh_daily_research_metrics

from .forms import ConsumptionEntryForm, ResearchConsentForm
from .models import ConsumptionEntry, ResearchConsent


class SignUpView(FormView):
    template_name = "registration/signup.html"
    form_class = UserCreationForm
    success_url = reverse_lazy("tracker:home")

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        return super().form_valid(form)


@login_required
def home(request):
    if request.method == "POST":
        form = ConsumptionEntryForm(request.POST)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.user = request.user
            entry.save()
            messages.success(request, "Konsum wurde gespeichert.")
            return redirect("tracker:home")
    else:
        form = ConsumptionEntryForm()

    entries = (
        ConsumptionEntry.objects.filter(user=request.user)
        .select_related("beverage")
        .order_by("-consumed_at", "-pk")
    )
    total_alcohol_g = entries.aggregate(total=Sum("pure_alcohol_g"))["total"] or 0
    daily_consumption = (
        entries.annotate(
            consumption_date=TruncDate(
                "consumed_at",
                tzinfo=timezone.get_current_timezone(),
            )
        )
        .values("consumption_date")
        .annotate(total_alcohol_g=Sum("pure_alcohol_g"), entry_count=Count("pk"))
        .order_by("-consumption_date")
    )
    drinking_days = daily_consumption.count()
    average_alcohol_per_drinking_day_g = (
        total_alcohol_g / drinking_days if drinking_days else 0
    )
    consent = getattr(request.user, "research_consent", None)
    is_researcher = request.user.is_superuser or request.user.groups.filter(
        name="researchers"
    ).exists()
    return render(
        request,
        "tracker/home.html",
        {
            "form": form,
            "entries": entries[:30],
            "total_alcohol_g": total_alcohol_g,
            "drinking_days": drinking_days,
            "average_alcohol_per_drinking_day_g": average_alcohol_per_drinking_day_g,
            "daily_consumption": daily_consumption[:7],
            "research_consent_form": ResearchConsentForm(user=request.user),
            "research_consent_active": bool(consent and consent.is_active),
            "is_researcher": is_researcher,
        },
    )


@login_required
@require_POST
def update_research_consent(request):
    form = ResearchConsentForm(request.POST, user=request.user)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("tracker:home")

    consent, _ = ResearchConsent.objects.get_or_create(user=request.user)
    if form.cleaned_data["research_opt_in"]:
        request.user.first_name = form.cleaned_data["first_name"].strip()
        request.user.last_name = form.cleaned_data["last_name"].strip()
        request.user.save(update_fields=["first_name", "last_name"])
        consent.is_active = True
        consent.granted_at = timezone.now()
        consent.withdrawn_at = None
        messages.success(
            request,
            "Deine Einwilligung für die Forschungsdatenbank wurde gespeichert.",
        )
    else:
        consent.is_active = False
        consent.withdrawn_at = timezone.now()
        DailyResearchMetric.objects.using("dashboard").filter(
            participant_id=request.user.pk
        ).delete()
        messages.success(
            request,
            "Deine Einwilligung wurde widerrufen und der Dashboard-Datensatz gelöscht.",
        )
    consent.save()
    return redirect("tracker:home")


def _period_bounds(today):
    week_start = today - timedelta(days=today.weekday())
    if today.month == 12:
        next_month = date(today.year + 1, 1, 1)
    else:
        next_month = date(today.year, today.month + 1, 1)

    return [
        ("day", "Heute", today, today + timedelta(days=1)),
        ("week", "Diese Woche", week_start, week_start + timedelta(days=7)),
        ("month", "Dieser Monat", date(today.year, today.month, 1), next_month),
        ("year", "Dieses Jahr", date(today.year, 1, 1), date(today.year + 1, 1, 1)),
    ]


def _median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / Decimal("2")


def _chart_position(value, maximum):
    if not maximum:
        return 0
    return round(float(value * Decimal("100") / maximum), 1)


@login_required
def research_dashboard(request):
    if not (
        request.user.is_superuser
        or request.user.groups.filter(name="researchers").exists()
    ):
        return HttpResponseForbidden("Zugriff nur für Forschende.")

    refresh_daily_research_metrics()
    today = timezone.localdate()
    periods = []
    for key, label, start, end in _period_bounds(today):
        participants = list(
            DailyResearchMetric.objects.using("dashboard")
            .filter(consumption_date__gte=start, consumption_date__lt=end)
            .values("participant_id", "full_name")
            .annotate(
                total_alcohol_g=Sum("pure_alcohol_g"),
                entry_count=Sum("entry_count"),
                drinking_days=Count("pk"),
            )
            .order_by("full_name", "participant_id")
        )
        for participant in participants:
            participant["average_alcohol_per_drinking_day_g"] = (
                participant["total_alcohol_g"] / participant["drinking_days"]
            )

        per_user_averages = [
            participant["average_alcohol_per_drinking_day_g"]
            for participant in participants
        ]
        chart_maximum = max(per_user_averages, default=Decimal("0"))
        for participant in participants:
            participant["chart_width"] = _chart_position(
                participant["average_alcohol_per_drinking_day_g"],
                chart_maximum,
            )
        cohort_average = (
            sum(per_user_averages, Decimal("0")) / len(per_user_averages)
            if per_user_averages
            else None
        )
        cohort_median = _median(per_user_averages) if per_user_averages else None
        periods.append(
            {
                "key": key,
                "label": label,
                "range_label": (
                    f"{start:%d.%m.%Y} – {(end - timedelta(days=1)):%d.%m.%Y}"
                ),
                "participants": participants,
                "participant_count": len(participants),
                "cohort_average_per_drinking_day_g": cohort_average,
                "cohort_average_chart_position": _chart_position(
                    cohort_average or Decimal("0"),
                    chart_maximum,
                ),
                "cohort_median_per_drinking_day_g": cohort_median,
                "cohort_median_chart_position": _chart_position(
                    cohort_median or Decimal("0"),
                    chart_maximum,
                ),
            }
        )

    return render(
        request,
        "tracker/research_dashboard.html",
        {"periods": periods},
    )
