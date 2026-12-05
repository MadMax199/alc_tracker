from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


ETHANOL_DENSITY_G_PER_ML = Decimal("0.789")


class AlcoholReference(models.Model):
    bls_code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=255)
    alcohol_g_per_100g = models.DecimalField(max_digits=9, decimal_places=5)
    data_origin = models.CharField(max_length=100, blank=True)
    source_reference = models.TextField(blank=True)

    class Meta:
        ordering = ["name", "bls_code"]

    def __str__(self):
        return f"{self.name} ({self.bls_code})"


class ResearchConsent(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="research_consent",
    )
    is_active = models.BooleanField(default=False)
    granted_at = models.DateTimeField(null=True, blank=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Research consent for user {self.user_id}: {self.is_active}"


class ConsumptionEntry(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="consumption_entries",
    )
    beverage = models.ForeignKey(
        AlcoholReference,
        on_delete=models.PROTECT,
        related_name="consumption_entries",
    )
    volume_ml = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    abv_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0")),
            MaxValueValidator(Decimal("100")),
        ],
    )
    consumed_at = models.DateTimeField(default=timezone.now, db_index=True)
    pure_alcohol_g = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        editable=False,
    )

    class Meta:
        ordering = ["-consumed_at", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(volume_ml__gt=0),
                name="consumption_volume_positive",
            ),
            models.CheckConstraint(
                condition=Q(abv_percent__gte=0) & Q(abv_percent__lte=100),
                name="consumption_abv_between_0_and_100",
            ),
        ]

    def save(self, *args, **kwargs):
        self.pure_alcohol_g = (
            self.volume_ml * self.abv_percent / Decimal("100") * ETHANOL_DENSITY_G_PER_ML
        ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"pure_alcohol_g"}
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.volume_ml} ml {self.beverage}"
