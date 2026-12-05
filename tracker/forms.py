from django import forms

from .models import ConsumptionEntry


class ConsumptionEntryForm(forms.ModelForm):
    class Meta:
        model = ConsumptionEntry
        fields = ["beverage", "volume_ml", "abv_percent", "consumed_at"]
        labels = {
            "beverage": "Getränk",
            "volume_ml": "Menge (ml)",
            "abv_percent": "Alkoholgehalt (Vol.-%)",
            "consumed_at": "Zeitpunkt",
        }
        widgets = {
            "consumed_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["consumed_at"].input_formats = ["%Y-%m-%dT%H:%M"]


class ResearchConsentForm(forms.Form):
    first_name = forms.CharField(label="Vorname", required=False, max_length=150)
    last_name = forms.CharField(label="Nachname", required=False, max_length=150)
    research_opt_in = forms.BooleanField(
        label=(
            "Ich willige ein, dass mein Klarname und tägliche "
            "Alkoholkonsum-Summen Forschenden angezeigt werden."
        ),
        required=False,
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["first_name"].initial = user.first_name
            self.fields["last_name"].initial = user.last_name
            consent = getattr(user, "research_consent", None)
            self.fields["research_opt_in"].initial = bool(
                consent and consent.is_active
            )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("research_opt_in"):
            if not cleaned_data.get("first_name", "").strip():
                self.add_error("first_name", "Für die Teilnahme ist der Vorname erforderlich.")
            if not cleaned_data.get("last_name", "").strip():
                self.add_error("last_name", "Für die Teilnahme ist der Nachname erforderlich.")
        return cleaned_data
