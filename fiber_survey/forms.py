from django import forms
from .models import FiberSurvey

class FiberSurveyForm(forms.ModelForm):
    class Meta:
        model = FiberSurvey
        fields = "__all__"
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
        }
