from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="DailyResearchMetric",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("participant_id", models.PositiveBigIntegerField()),
                ("full_name", models.CharField(max_length=301)),
                ("consumption_date", models.DateField()),
                ("entry_count", models.PositiveIntegerField()),
                (
                    "pure_alcohol_g",
                    models.DecimalField(decimal_places=3, max_digits=13),
                ),
            ],
            options={
                "ordering": ["consumption_date", "full_name"],
                "indexes": [
                    models.Index(
                        fields=["consumption_date", "participant_id"],
                        name="research_da_consump_96fd2a_idx",
                    ),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("participant_id", "consumption_date"),
                        name="unique_participant_daily_metric",
                    ),
                ],
            },
        ),
    ]
