from rest_framework import serializers
from .models import FiberSurvey


class FiberSurveySerializer(serializers.ModelSerializer):
    class Meta:
        model = FiberSurvey
        fields = "__all__"   # or list fields explicitly