from rest_framework import generics
from .models import FiberSurvey
from .serializers import FiberSurveySerializer


class FiberSurveyListCreateAPIView(generics.ListCreateAPIView):
    queryset = FiberSurvey.objects.all().order_by("-date")
    serializer_class = FiberSurveySerializer


class FiberSurveyRetrieveUpdateAPIView(generics.RetrieveUpdateAPIView):
    queryset = FiberSurvey.objects.all()
    serializer_class = FiberSurveySerializer