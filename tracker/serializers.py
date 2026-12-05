from rest_framework import serializers

from .models import AlcoholReference, ConsumptionEntry


class AlcoholReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = AlcoholReference
        fields = [
            "id",
            "bls_code",
            "name",
            "alcohol_g_per_100g",
            "data_origin",
            "source_reference",
        ]


class ConsumptionEntrySerializer(serializers.ModelSerializer):
    beverage_name = serializers.CharField(source="beverage.name", read_only=True)

    class Meta:
        model = ConsumptionEntry
        fields = [
            "id",
            "beverage",
            "beverage_name",
            "volume_ml",
            "abv_percent",
            "pure_alcohol_g",
            "consumed_at",
        ]
        read_only_fields = ["id", "beverage_name", "pure_alcohol_g"]
