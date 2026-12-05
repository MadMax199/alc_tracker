from django.contrib import admin

from .models import AlcoholReference, ConsumptionEntry


@admin.register(AlcoholReference)
class AlcoholReferenceAdmin(admin.ModelAdmin):
    list_display = ["bls_code", "name", "alcohol_g_per_100g", "data_origin"]
    search_fields = ["bls_code", "name"]
    list_filter = ["data_origin"]


@admin.register(ConsumptionEntry)
class ConsumptionEntryAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "beverage",
        "volume_ml",
        "abv_percent",
        "pure_alcohol_g",
        "consumed_at",
    ]
    list_filter = ["consumed_at"]
    search_fields = ["user__username", "beverage__name", "beverage__bls_code"]
