from django.db import models


class DailyResearchMetric(models.Model):
    participant_id = models.PositiveBigIntegerField()
    full_name = models.CharField(max_length=301)
    consumption_date = models.DateField()
    entry_count = models.PositiveIntegerField()
    pure_alcohol_g = models.DecimalField(max_digits=13, decimal_places=3)

    class Meta:
        ordering = ["consumption_date", "full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["participant_id", "consumption_date"],
                name="unique_participant_daily_metric",
            ),
        ]
        indexes = [
            models.Index(fields=["consumption_date", "participant_id"]),
        ]

