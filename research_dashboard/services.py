from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from tracker.models import ConsumptionEntry

from .models import DailyResearchMetric


def refresh_daily_research_metrics():
    user_model = get_user_model()
    participants = user_model.objects.filter(
        research_consent__is_active=True,
    ).exclude(first_name="").exclude(last_name="")
    names_by_id = {
        participant["id"]: (
            f'{participant["first_name"].strip()} {participant["last_name"].strip()}'
        )
        for participant in participants.values("id", "first_name", "last_name")
    }

    daily_totals = (
        ConsumptionEntry.objects.filter(user_id__in=names_by_id)
        .annotate(
            consumption_date=TruncDate(
                "consumed_at",
                tzinfo=timezone.get_current_timezone(),
            )
        )
        .values("user_id", "consumption_date")
        .annotate(
            entry_count=Count("pk"),
            pure_alcohol_g=Sum("pure_alcohol_g"),
        )
        .order_by()
    )
    snapshot_rows = [
        DailyResearchMetric(
            participant_id=row["user_id"],
            full_name=names_by_id[row["user_id"]],
            consumption_date=row["consumption_date"],
            entry_count=row["entry_count"],
            pure_alcohol_g=row["pure_alcohol_g"],
        )
        for row in daily_totals
    ]

    with transaction.atomic(using="dashboard"):
        DailyResearchMetric.objects.using("dashboard").all().delete()
        DailyResearchMetric.objects.using("dashboard").bulk_create(
            snapshot_rows,
            batch_size=500,
        )

